"""VLM 해석 task.

INT-004에 따라 schema → reference 대조 → 금지 표현 순으로 검증하고,
실패하면 위반 내용을 담아 1회 repair 요청을 보낸다.
"""

from __future__ import annotations

import json

from app.core.config import VLM_PROMPT_VERSION
from app.core.enums import CaseStatus, JobStep
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.case import Case, Video
from app.models.pipeline import (
    Interpretation,
    KeyFrame,
    QualityCheck,
    Segmentation,
    VlmRequest,
)
from app.pipeline.interpretation import collect_metric_keys, validate
from app.providers.vlm import (
    InterpretationRequest,
    KeyFrameImage,
    VlmError,
    get_vlm_provider,
)
from app.services import job as job_service
from app.services import storage
from app.tasks.guard import fail_job_on_error
from app.worker import celery_app

logger = get_logger(__name__)

MAX_REPAIR_ATTEMPTS = 1


@celery_app.task(name="app.tasks.interpretation.run_interpretation", bind=True)
@fail_job_on_error
def run_interpretation(self, interpretation_id: str, job_id: str) -> dict:
    db = SessionLocal()
    try:
        job = job_service.get_job(db, job_id)
        interp = (
            db.query(Interpretation)
            .filter(Interpretation.id == interpretation_id)
            .first()
        )
        if interp is None:
            job_service.mark_failed(db, job, "NOT_FOUND", "Interpretation not found.")
            return {"status": "failed"}

        case = db.query(Case).filter(Case.id == interp.case_id).first()
        seg = (
            db.query(Segmentation)
            .filter(Segmentation.id == interp.segmentation_id)
            .first()
        )
        video = db.query(Video).filter(Video.id == seg.video_id).first()
        quality = (
            db.query(QualityCheck)
            .filter(QualityCheck.case_id == case.id)
            .order_by(QualityCheck.created_at.desc())
            .first()
        )
        key_frames = (
            db.query(KeyFrame).filter(KeyFrame.segmentation_id == seg.id).all()
        )

        interp.status = "RUNNING"
        case.status = CaseStatus.INTERPRETING.value
        db.commit()
        job_service.mark_running(db, job, step=JobStep.VLM_REQUEST.value, progress=15)

        provider = get_vlm_provider()
        lv_metrics = seg.lv_metrics_json or {}

        # 11_SECURITY_PRIVACY: 마스킹되지 않은 이미지는 전송하지 않는다.
        sendable = [kf for kf in key_frames if kf.masked]
        images = []
        for kf in sendable:
            try:
                png = _download_bytes(kf.overlay_object_key or kf.original_object_key)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Key frame %s could not be loaded: %s", kf.frame_key, exc)
                continue
            images.append(
                KeyFrameImage(
                    frame_id=kf.frame_key, role=kf.role, png_bytes=png, masked=True
                )
            )

        request = InterpretationRequest(
            key_frames=images,
            lv_metrics=_metrics_for_vlm(lv_metrics),
            quality_summary={
                "overall_score": float(quality.overall_score) if quality and quality.overall_score else None,
                "decision": quality.decision if quality else None,
                "warnings": [w.get("code") for w in (quality.warnings_json or [])] if quality else [],
            },
            segmentation_summary={
                "mean_confidence": float(seg.mean_confidence or 0),
                "failed_frame_ratio": float(seg.failed_frame_ratio or 0),
                "temporal_consistency": float(seg.temporal_consistency or 0),
                "fallback_used": bool(seg.fallback_used),
            },
            context={
                "view_type": case.view_type,
                "fps": float(video.fps) if video.fps else None,
                "frame_count": video.frame_count,
                "notes": case.notes or "",
            },
            language=interp.language,
            prompt_version=VLM_PROMPT_VERSION,
        )

        metric_keys = collect_metric_keys(request.lv_metrics)
        frame_ids = {img.frame_id for img in images}

        attempt = 0
        last_error = None

        while attempt <= MAX_REPAIR_ATTEMPTS:
            attempt += 1
            try:
                response = provider.interpret(request)
            except VlmError as exc:
                _record_vlm(db, interp.id, attempt, provider, error=exc)
                last_error = (exc.code, exc.message)
                break

            _record_vlm(db, interp.id, attempt, provider, response=response)

            job_service.update_progress(
                db, job, 65, step=JobStep.VLM_VALIDATION.value
            )

            result = validate(
                response.payload,
                metric_keys=metric_keys,
                key_frame_ids=frame_ids,
                lv_metrics=request.lv_metrics,
            )

            if result.ok:
                _persist_success(db, interp, case, seg, response, result, images)
                job_service.mark_succeeded(db, job)
                return {
                    "status": "succeeded",
                    "risk_level": interp.risk_level,
                    "attempts": attempt,
                }

            last_error = (result.code, result.as_repair_note())
            logger.warning(
                "VLM response rejected (attempt %d): %s", attempt, result.as_repair_note()
            )

            if attempt > MAX_REPAIR_ATTEMPTS:
                break

            # repair 요청: 위반 내용을 컨텍스트에 실어 재요청한다.
            request.context = {
                **request.context,
                "repair_note": (
                    "이전 응답이 다음 이유로 거부되었습니다. 반드시 수정해서 다시 답하세요: "
                    + result.as_repair_note()
                ),
            }

        code, message = last_error or ("VLM_PROVIDER_ERROR", "Unknown failure.")
        interp.status = "FAILED"
        interp.attempt_count = attempt
        interp.error_code = code
        interp.error_message = (message or "")[:2000]
        case.status = CaseStatus.INTERPRETATION_FAILED.value
        db.commit()
        job_service.mark_failed(db, job, code, message)
        return {"status": "failed", "reason": code}
    finally:
        db.close()


def _metrics_for_vlm(lv_metrics: dict) -> dict:
    """전송량을 줄이려고 area curve 원본은 빼고 요약만 보낸다."""
    curve = lv_metrics.get("area_curve") or []
    return {
        "ed_frame_index": lv_metrics.get("ed_frame_index"),
        "es_frame_index": lv_metrics.get("es_frame_index"),
        "cycle_count": lv_metrics.get("cycle_count"),
        "heart_rate_bpm": lv_metrics.get("heart_rate_bpm"),
        "ef_proxy": lv_metrics.get("ef_proxy"),
        "phase_detection_failed": lv_metrics.get("phase_detection_failed"),
        "area_curve": [round(v, 4) for v in curve[:64]],
        "sectors": lv_metrics.get("sectors") or [],
    }


def _download_bytes(object_key: str) -> bytes:
    import tempfile

    with tempfile.NamedTemporaryFile(delete=False) as tmp:
        path = tmp.name
    try:
        storage.download_to_file(object_key, path)
        with open(path, "rb") as fh:
            return fh.read()
    finally:
        import os

        try:
            os.unlink(path)
        except OSError:
            pass


def _persist_success(db, interp, case, seg, response, result, images) -> None:
    payload = response.payload

    prefix = (
        f"{storage.case_prefix(case.owner_uid, case.id)}/interpretation/{interp.id}"
    )
    raw_key = f"{prefix}/response/raw.json"
    storage.upload_bytes(
        raw_key, response.raw_text.encode("utf-8"), "application/json"
    )

    request_key = f"{prefix}/request/payload.json"
    storage.upload_bytes(
        request_key,
        json.dumps(
            {
                "key_frames": [img.frame_id for img in images],
                "prompt_version": response.prompt_version,
            },
            ensure_ascii=False,
        ).encode("utf-8"),
        "application/json",
    )

    interp.status = "SUCCEEDED"
    interp.provider = response.provider
    interp.vlm_model = response.model
    interp.prompt_version = response.prompt_version
    interp.risk_level = payload.get("risk_level")
    interp.confidence = payload.get("confidence")
    interp.insufficient_evidence = bool(payload.get("insufficient_evidence"))
    interp.metric_mismatch = result.metric_mismatch
    interp.summary_text = payload.get("summary")
    interp.findings_json = payload.get("findings")
    interp.evidence_json = payload.get("evidence")
    interp.limitations_json = payload.get("limitations")
    interp.raw_response_key = raw_key
    interp.request_payload_key = request_key
    interp.attempt_count = response.attempts
    interp.latency_ms = response.latency_ms
    interp.input_tokens = response.usage.input_tokens
    interp.output_tokens = response.usage.output_tokens
    interp.estimated_cost_usd = response.usage.estimated_cost_usd
    interp.error_code = None
    interp.error_message = None

    for image in images:
        db.query(KeyFrame).filter(
            KeyFrame.segmentation_id == seg.id,
            KeyFrame.frame_key == image.frame_id,
        ).update({"sent_to_vlm": True})

    case.status = CaseStatus.INTERPRETED.value
    db.commit()


def _record_vlm(db, interpretation_id, attempt, provider, *, response=None, error=None):
    db.add(
        VlmRequest(
            interpretation_id=interpretation_id,
            attempt_no=attempt,
            provider=getattr(provider, "provider_name", "unknown"),
            model=getattr(provider, "model", "unknown"),
            http_status=getattr(error, "http_status", None) if error else 200,
            latency_ms=response.latency_ms if response else None,
            input_tokens=response.usage.input_tokens if response else None,
            output_tokens=response.usage.output_tokens if response else None,
            estimated_cost_usd=response.usage.estimated_cost_usd if response else None,
            error_code=error.code if error else None,
            error_message=(error.message[:2000] if error else None),
        )
    )
    db.commit()
