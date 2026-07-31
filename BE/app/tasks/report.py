"""리포트 렌더링 task. VLM을 재호출하지 않는다 (RPT-002)."""

from __future__ import annotations

from datetime import datetime, timezone

from app.core.enums import CaseStatus, JobStep
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.case import Case, Video
from app.models.pipeline import Interpretation, QualityCheck, Report, Segmentation
from app.pipeline.report import pdf_available, render_html, render_pdf
from app.services import job as job_service
from app.services import storage
from app.tasks.guard import fail_job_on_error
from app.worker import celery_app

logger = get_logger(__name__)


@celery_app.task(name="app.tasks.report.render_report", bind=True)
@fail_job_on_error
def render_report(self, report_id: str, job_id: str) -> dict:
    db = SessionLocal()
    try:
        job = job_service.get_job(db, job_id)
        report = db.query(Report).filter(Report.id == report_id).first()
        if report is None:
            job_service.mark_failed(db, job, "NOT_FOUND", "Report not found.")
            return {"status": "failed"}

        case = db.query(Case).filter(Case.id == report.case_id).first()
        interp = (
            db.query(Interpretation)
            .filter(Interpretation.id == report.interpretation_id)
            .first()
        )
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

        report.status = "RUNNING"
        case.status = CaseStatus.REPORTING.value
        db.commit()
        job_service.mark_running(db, job, step=JobStep.RENDER_PDF.value, progress=25)

        snapshot = {
            "report_id": report.id,
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "case": {
                "id": case.id,
                "title": case.title,
                "view_type": case.view_type,
            },
            "video": {
                "original_filename": video.original_filename,
                "width": video.width,
                "height": video.height,
                "fps": float(video.fps) if video.fps else None,
                "frame_count": video.frame_count,
            },
            "quality": {
                "decision": quality.decision if quality else None,
                "overall_score": float(quality.overall_score)
                if quality and quality.overall_score is not None
                else None,
            },
            "segmentation": {
                "mean_confidence": float(seg.mean_confidence or 0),
                "failed_frame_ratio": float(seg.failed_frame_ratio or 0),
                "temporal_consistency": float(seg.temporal_consistency or 0),
                "fallback_used": bool(seg.fallback_used),
            },
            "lv_metrics": seg.lv_metrics_json or {},
            "risk_level": interp.risk_level,
            "confidence": interp.confidence,
            "insufficient_evidence": bool(interp.insufficient_evidence),
            "summary": interp.summary_text,
            "findings": interp.findings_json or [],
            "evidence": interp.evidence_json or [],
            "limitations": interp.limitations_json or [],
            "models": {
                "npu_endpoint_alias": seg.npu_endpoint_alias,
                "npu_remote_model_id": seg.npu_remote_model_id,
                "npu_model_revision": seg.npu_model_revision,
                "provider": interp.provider,
                "vlm_model": interp.vlm_model,
                "prompt_version": interp.prompt_version,
            },
        }

        html = render_html(snapshot)
        prefix = f"{storage.case_prefix(case.owner_uid, case.id)}/reports/{report.id}"

        html_key = f"{prefix}/report.html"
        storage.upload_bytes(html_key, html.encode("utf-8"), "text/html; charset=utf-8")

        object_key = html_key
        actual_format = "HTML"

        if report.format == "PDF":
            if pdf_available():
                try:
                    pdf_bytes = render_pdf(html)
                    pdf_key = f"{prefix}/report.pdf"
                    storage.upload_bytes(pdf_key, pdf_bytes, "application/pdf")
                    object_key = pdf_key
                    actual_format = "PDF"
                except Exception as exc:  # noqa: BLE001
                    logger.warning("PDF rendering failed, falling back to HTML: %s", exc)
            else:
                # weasyprint는 시스템 라이브러리 의존이 커서 기본 설치에 넣지 않았다.
                logger.info("weasyprint is not installed; serving HTML instead of PDF.")

        job_service.update_progress(db, job, 85, step=JobStep.RENDER_PDF.value)

        report.status = "SUCCEEDED"
        report.format = actual_format
        report.object_key = object_key
        report.snapshot_json = snapshot
        report.generated_at = datetime.now(timezone.utc)
        db.commit()

        case.status = CaseStatus.REPORT_READY.value
        db.commit()

        job_service.mark_succeeded(db, job)

        return {"status": "succeeded", "format": actual_format, "object_key": object_key}
    finally:
        db.close()
