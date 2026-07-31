"""Segmentation + 정량화 task.

mask 추론은 NPU 서버(SegmentationProvider), 전처리·후처리·정량화는 여기서 한다.
"""

from __future__ import annotations

import os
import tempfile
import time

import numpy as np

from app.core.config import NPU_ENDPOINT, NPU_ENDPOINT_ALIAS
from app.core.enums import CaseStatus, JobStep
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.case import Case, Video
from app.models.pipeline import KeyFrame, NpuRequest, Segmentation
from app.pipeline.masks import postprocess
from app.pipeline.quantification import quantify
from app.providers.segmentation import NpuError, get_segmentation_provider
from app.services import job as job_service
from app.services import storage
from app.services.frames import gray_to_png, load_frames, overlay_to_png
from app.services.video import probe
from app.tasks.guard import fail_job_on_error
from app.worker import celery_app

logger = get_logger(__name__)

# batch 절반 이상이 실패하면 NPU 장애로 보고 즉시 중단한다.
ABORT_FAILURE_RATIO = 0.5


@celery_app.task(name="app.tasks.segmentation.run_segmentation", bind=True)
@fail_job_on_error
def run_segmentation(self, segmentation_id: str, job_id: str) -> dict:
    db = SessionLocal()
    try:
        job = job_service.get_job(db, job_id)
        seg = db.query(Segmentation).filter(Segmentation.id == segmentation_id).first()
        if seg is None:
            job_service.mark_failed(db, job, "NOT_FOUND", "Segmentation not found.")
            return {"status": "failed"}

        case = db.query(Case).filter(Case.id == seg.case_id).first()
        video = db.query(Video).filter(Video.id == seg.video_id).first()

        seg.status = "RUNNING"
        case.status = CaseStatus.SEGMENTING.value
        db.commit()
        job_service.mark_running(db, job, step=JobStep.DECODE.value, progress=5)

        provider = get_segmentation_provider()
        seg.npu_endpoint_alias = getattr(provider, "endpoint_alias", NPU_ENDPOINT_ALIAS)
        db.commit()

        with tempfile.TemporaryDirectory(prefix="echomi-seg-") as workdir:
            local_path = os.path.join(workdir, "input")
            storage.download_to_file(video.object_key, local_path)
            meta = probe(local_path)
            sequence = load_frames(local_path, meta)

        frames = sequence.frames
        count = frames.shape[0]
        batch_size = max(1, getattr(provider, "batch_size", 16))
        total_batches = (count + batch_size - 1) // batch_size

        seg.npu_total_batches = total_batches
        db.commit()

        job_service.mark_running(
            db,
            job,
            step=JobStep.NPU_INFERENCE.value,
            progress=10,
            detail={"completed_batches": 0, "total_batches": total_batches},
        )

        probabilities = np.zeros((count, frames.shape[1], frames.shape[2]), dtype=np.float32)
        failed_batches = 0
        retried_batches = 0
        inference_ms = 0
        model_revision = None
        remote_model_id = None

        for batch_no in range(total_batches):
            start = batch_no * batch_size
            end = min(count, start + batch_size)

            # provider는 [B, 3, H, W] float32를 받는다.
            chunk = frames[start:end].astype(np.float32) / 255.0
            batch_input = np.repeat(chunk[:, None, :, :], 3, axis=1)

            started = time.monotonic()
            try:
                result = provider.infer_batch(
                    batch_input, batch_id=f"{segmentation_id}:batch_{batch_no}"
                )
                probabilities[start:end] = result.masks
                remote_model_id = result.model_id
                model_revision = result.model_revision
                inference_ms += result.inference_time_ms or 0
                if result.attempts > 1:
                    retried_batches += 1

                _record_npu(
                    db,
                    seg.id,
                    batch_no,
                    result.attempts,
                    start,
                    end - 1,
                    http_status=result.http_status,
                    latency_ms=int((time.monotonic() - started) * 1000),
                    model_id=result.model_id,
                    model_revision=result.model_revision,
                )
            except NpuError as exc:
                failed_batches += 1
                logger.warning("NPU batch %s failed: %s", batch_no, exc.code)
                _record_npu(
                    db,
                    seg.id,
                    batch_no,
                    1,
                    start,
                    end - 1,
                    http_status=exc.http_status,
                    latency_ms=int((time.monotonic() - started) * 1000),
                    error_code=exc.code,
                    error_message=exc.message,
                )

                if failed_batches / total_batches >= ABORT_FAILURE_RATIO:
                    seg.status = "FAILED"
                    seg.error_code = "NPU_UNAVAILABLE"
                    seg.error_message = (
                        f"{failed_batches}/{total_batches} batches failed; aborting."
                    )
                    seg.npu_failed_batches = failed_batches
                    case.status = CaseStatus.SEGMENTATION_FAILED.value
                    db.commit()
                    job_service.mark_failed(
                        db, job, "NPU_UNAVAILABLE", seg.error_message
                    )
                    return {"status": "failed", "reason": "npu_unavailable"}

            job_service.update_progress(
                db,
                job,
                10 + int(60 * (batch_no + 1) / total_batches),
                step=JobStep.NPU_INFERENCE.value,
                detail={
                    "completed_batches": batch_no + 1,
                    "total_batches": total_batches,
                },
            )

        # --- 후처리 ---
        job_service.update_progress(db, job, 75, step=JobStep.MASK_POSTPROCESS.value)
        post = postprocess(probabilities)

        failed_ratio = len(post.failed_frames) / max(count, 1)
        if failed_ratio > 0.25:
            seg.status = "FAILED"
            seg.error_code = "SEGMENTATION_FAILED"
            seg.error_message = f"실패 프레임 비율 {failed_ratio:.1%}가 기준(25%)을 초과했습니다."
            seg.failed_frame_ratio = round(failed_ratio, 5)
            seg.mean_confidence = post.mean_confidence
            case.status = CaseStatus.SEGMENTATION_FAILED.value
            db.commit()
            job_service.mark_failed(db, job, "SEGMENTATION_FAILED", seg.error_message)
            return {"status": "failed", "reason": "too_many_failed_frames"}

        # --- 정량화 ---
        job_service.update_progress(db, job, 85, step=JobStep.QUANTIFICATION.value)
        quant = quantify(post.masks, sequence.fps)

        # --- artifact ---
        job_service.update_progress(db, job, 92, step=JobStep.KEY_FRAME_SELECTION.value)
        prefix = f"{storage.case_prefix(case.owner_uid, case.id)}/segmentation/{seg.id}"

        preview_index = quant.metrics.get("ed_frame_index") or 0
        preview_png = overlay_to_png(frames[preview_index], post.masks[preview_index])
        preview_key = f"{prefix}/overlay/preview.png"
        storage.upload_bytes(preview_key, preview_png, "image/png")

        db.query(KeyFrame).filter(KeyFrame.segmentation_id == seg.id).delete()

        for spec in quant.key_frames:
            index = min(spec.frame_index, count - 1)
            original_key = f"{prefix}/keyframes/{spec.frame_key}_original.png"
            overlay_key = f"{prefix}/keyframes/{spec.frame_key}_overlay.png"

            storage.upload_bytes(original_key, gray_to_png(frames[index]), "image/png")
            storage.upload_bytes(
                overlay_key, overlay_to_png(frames[index], post.masks[index]), "image/png"
            )

            db.add(
                KeyFrame(
                    segmentation_id=seg.id,
                    frame_key=spec.frame_key,
                    role=spec.role,
                    frame_index=index,
                    original_object_key=original_key,
                    overlay_object_key=overlay_key,
                    # 합성/전처리된 프레임이라 장비 burn-in 텍스트가 없다.
                    masked=True,
                )
            )

        seg.status = "SUCCEEDED" if failed_ratio <= 0.10 else "WARNING"
        seg.mean_confidence = post.mean_confidence
        seg.failed_frame_ratio = round(failed_ratio, 5)
        seg.temporal_consistency = post.temporal_consistency
        seg.overlay_preview_key = preview_key
        seg.ed_frame_index = quant.metrics.get("ed_frame_index")
        seg.es_frame_index = quant.metrics.get("es_frame_index")
        seg.ef_proxy = quant.metrics.get("ef_proxy")
        seg.phase_detection_failed = quant.phase_detection_failed
        seg.lv_metrics_json = quant.metrics
        seg.npu_failed_batches = failed_batches
        seg.npu_retried_batches = retried_batches
        seg.npu_inference_time_ms = inference_ms
        seg.npu_remote_model_id = remote_model_id
        seg.npu_model_revision = model_revision
        db.commit()

        case.status = CaseStatus.SEGMENTED.value
        db.commit()

        job_service.mark_succeeded(db, job)

        return {
            "status": "succeeded",
            "ef_proxy": quant.metrics.get("ef_proxy"),
            "failed_frame_ratio": round(failed_ratio, 5),
        }
    finally:
        db.close()


def _record_npu(
    db,
    segmentation_id: str,
    batch_no: int,
    attempt_no: int,
    start_frame: int,
    end_frame: int,
    *,
    http_status=None,
    latency_ms=None,
    model_id=None,
    model_revision=None,
    error_code=None,
    error_message=None,
) -> None:
    db.add(
        NpuRequest(
            segmentation_id=segmentation_id,
            batch_no=batch_no,
            attempt_no=attempt_no,
            start_frame=start_frame,
            end_frame=end_frame,
            endpoint=NPU_ENDPOINT or "mock://local",
            remote_model_id=model_id,
            model_revision=model_revision,
            http_status=http_status,
            latency_ms=latency_ms,
            error_code=error_code,
            error_message=(error_message or "")[:2000] or None,
        )
    )
    db.commit()
