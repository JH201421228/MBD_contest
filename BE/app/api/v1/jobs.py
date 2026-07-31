from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_db_user, get_db
from app.models.user import User
from app.schemas.case import JobResponse
from app.services import case as case_service
from app.services import job as job_service

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: str,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    job = job_service.get_job(db, job_id)

    # job 자체에는 소유자가 없으므로 소속 Case로 권한을 판정한다.
    case_service.get_case_for_user(db, job.case_id, user)

    response = JobResponse.model_validate(job, from_attributes=True)
    if job.error_code:
        response.error = {"code": job.error_code, "message": job.error_message}
    return response
