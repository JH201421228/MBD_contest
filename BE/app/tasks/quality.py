"""품질 검사 task."""

from __future__ import annotations

import os
import tempfile

from app.core.enums import CaseStatus, JobStep
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.case import Case, Video
from app.models.pipeline import QualityCheck
from app.pipeline.quality import compute_quality
from app.services import job as job_service
from app.services import storage
from app.services.frames import FrameLoadError, load_frames
from app.services.video import probe
from app.tasks.guard import fail_job_on_error
from app.worker import celery_app

logger = get_logger(__name__)


@celery_app.task(name="app.tasks.quality.run_quality_check", bind=True)
@fail_job_on_error
def run_quality_check(self, quality_check_id: str, job_id: str) -> dict:
    db = SessionLocal()
    try:
        job = job_service.get_job(db, job_id)
        qc = db.query(QualityCheck).filter(QualityCheck.id == quality_check_id).first()
        if qc is None:
            job_service.mark_failed(db, job, "NOT_FOUND", "Quality check not found.")
            return {"status": "failed"}

        video = db.query(Video).filter(Video.id == qc.video_id).first()
        case = db.query(Case).filter(Case.id == qc.case_id).first()

        job_service.mark_running(db, job, step=JobStep.DECODE.value, progress=10)
        qc.status = "RUNNING"
        case.status = CaseStatus.QUALITY_CHECKING.value
        db.commit()

        with tempfile.TemporaryDirectory(prefix="echomi-qc-") as workdir:
            local_path = os.path.join(workdir, "input")
            try:
                storage.download_to_file(video.object_key, local_path)
                meta = probe(local_path)
                sequence = load_frames(local_path, meta)
            except (FrameLoadError, Exception) as exc:  # noqa: BLE001
                logger.exception("Quality check decode failed for %s", quality_check_id)
                qc.status = "FAILED"
                qc.decision = "FAIL"
                qc.warnings_json = [
                    {"code": "DECODE_FAILED", "severity": "FATAL", "message": str(exc)[:300]}
                ]
                case.status = CaseStatus.QUALITY_FAILED.value
                db.commit()
                job_service.mark_failed(db, job, "QUALITY_CHECK_FAILED", str(exc))
                return {"status": "failed", "reason": "decode_failed"}

            job_service.update_progress(db, job, 60, step=JobStep.EXTRACT_METADATA.value)
            result = compute_quality(sequence, meta)

        qc.status = "SUCCEEDED"
        qc.decision = result.decision
        qc.overall_score = result.overall_score
        qc.metrics_json = result.metrics
        qc.warnings_json = result.warnings
        db.commit()

        case.status = (
            CaseStatus.QUALITY_PASSED.value
            if result.passed
            else CaseStatus.QUALITY_FAILED.value
        )
        db.commit()

        job_service.mark_succeeded(db, job)

        return {
            "status": "succeeded",
            "decision": result.decision,
            "overall_score": result.overall_score,
        }
    finally:
        db.close()
