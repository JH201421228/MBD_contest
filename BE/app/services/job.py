"""Job 생성·상태 갱신."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from app.core.enums import JobStatus
from app.core.errors import not_found
from app.models.case import Job


def create_job(
    db: Session,
    case_id: str,
    job_type: str,
    resource_id: Optional[str] = None,
    parameters: Optional[dict] = None,
) -> Job:
    job = Job(
        case_id=case_id,
        job_type=job_type,
        resource_id=resource_id,
        status=JobStatus.QUEUED.value,
        parameters_json=parameters,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def get_job(db: Session, job_id: str) -> Job:
    job = db.query(Job).filter(Job.id == job_id).first()
    if job is None:
        raise not_found("Job")
    return job


def attach_celery_task(db: Session, job: Job, task_id: str) -> Job:
    job.celery_task_id = task_id
    db.commit()
    db.refresh(job)
    return job


def mark_running(
    db: Session,
    job: Job,
    step: Optional[str] = None,
    progress: int = 0,
    detail: Optional[dict] = None,
) -> Job:
    job.status = JobStatus.RUNNING.value
    job.step = step
    job.progress = progress
    if detail is not None:
        job.detail_json = detail
    if job.started_at is None:
        job.started_at = func.now()
    db.commit()
    db.refresh(job)
    return job


def update_progress(
    db: Session,
    job: Job,
    progress: int,
    step: Optional[str] = None,
    detail: Optional[dict] = None,
) -> Job:
    job.progress = max(0, min(100, progress))
    if step is not None:
        job.step = step
    if detail is not None:
        job.detail_json = detail
    db.commit()
    db.refresh(job)
    return job


def mark_succeeded(db: Session, job: Job) -> Job:
    job.status = JobStatus.SUCCEEDED.value
    job.progress = 100
    job.completed_at = func.now()
    job.error_code = None
    job.error_message = None
    db.commit()
    db.refresh(job)
    return job


def mark_failed(db: Session, job: Job, error_code: str, error_message: str) -> Job:
    job.status = JobStatus.FAILED.value
    job.completed_at = func.now()
    job.error_code = error_code
    # 사용자 노출 문구와 내부 stack trace를 섞지 않기 위해 길이를 제한한다.
    job.error_message = error_message[:2000]
    db.commit()
    db.refresh(job)
    return job
