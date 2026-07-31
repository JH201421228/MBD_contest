"""업로드된 영상의 metadata 추출 및 poster 생성.

Cloudtype 컨테이너의 파일시스템은 휘발성이므로 임시 디렉터리에서 작업하고
결과물은 Firebase Storage에 올린다.
"""

from __future__ import annotations

import os
import tempfile

from app.core.enums import JobStep, UploadStatus
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.case import Video
from app.services import job as job_service
from app.services import storage
from app.services.video import (
    MediaProbeError,
    extract_poster,
    poster_content_type,
    probe,
)
from app.worker import celery_app

logger = get_logger(__name__)


@celery_app.task(name="app.tasks.metadata.extract_metadata", bind=True)
def extract_metadata(self, video_id: str, job_id: str) -> dict:
    db = SessionLocal()
    try:
        job = job_service.get_job(db, job_id)
        video = db.query(Video).filter(Video.id == video_id).first()
        if video is None:
            job_service.mark_failed(db, job, "NOT_FOUND", f"Video {video_id} not found.")
            return {"status": "failed", "reason": "video_not_found"}

        job_service.mark_running(db, job, step=JobStep.EXTRACT_METADATA.value, progress=10)

        with tempfile.TemporaryDirectory(prefix="echomi-meta-") as workdir:
            local_path = os.path.join(workdir, os.path.basename(video.object_key))

            try:
                storage.download_to_file(video.object_key, local_path)
            except Exception as exc:
                logger.exception("Failed to download %s", video.object_key)
                job_service.mark_failed(db, job, "STORAGE_DOWNLOAD_FAILED", str(exc))
                video.upload_status = UploadStatus.FAILED.value
                db.commit()
                return {"status": "failed", "reason": "download_failed"}

            job_service.update_progress(db, job, 40, step=JobStep.EXTRACT_METADATA.value)

            try:
                meta = probe(local_path)
            except MediaProbeError as exc:
                logger.warning("Probe failed for video %s: %s", video_id, exc)
                job_service.mark_failed(db, job, "MEDIA_PROBE_FAILED", str(exc))
                video.upload_status = UploadStatus.FAILED.value
                db.commit()
                return {"status": "failed", "reason": "probe_failed"}

            video.codec = meta.codec
            video.container_format = meta.container_format
            video.duration_ms = meta.duration_ms
            video.fps = meta.fps
            video.width = meta.width
            video.height = meta.height
            video.frame_count = meta.frame_count
            video.video_metadata = meta.raw
            db.commit()

            job_service.update_progress(db, job, 70, step=JobStep.GENERATE_PREVIEW.value)

            # poster 실패는 치명적이지 않다. metadata는 이미 확보했으므로 계속 진행한다.
            poster_path = os.path.join(workdir, "poster")
            try:
                extract_poster(local_path, poster_path)
                preview_key = storage.build_preview_key(
                    video.case.owner_uid, video.case_id, video.id
                )
                with open(poster_path, "rb") as fh:
                    storage.upload_bytes(preview_key, fh.read(), poster_content_type())
                video.preview_object_key = preview_key
                db.commit()
            except Exception as exc:
                logger.warning("Poster generation failed for video %s: %s", video_id, exc)

        video.upload_status = UploadStatus.READY.value
        db.commit()

        job_service.mark_succeeded(db, job)

        return {
            "status": "succeeded",
            "video_id": video.id,
            "frame_count": video.frame_count,
            "fps": float(video.fps) if video.fps is not None else None,
        }
    finally:
        db.close()
