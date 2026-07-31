from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.config import FIREBASE_STORAGE_BUCKET, MAX_UPLOAD_BYTES, SIGNED_URL_EXPIRE_SECONDS
from app.core.deps import get_current_db_user, get_db
from app.core.enums import CaseStatus, JobType, UploadStatus
from app.core.errors import forbidden, not_found
from app.models.case import Video
from app.models.user import User
from app.schemas.case import (
    DownloadUrlResponse,
    UploadCompleteRequest,
    UploadCompleteResponse,
    UploadPathRequest,
    UploadPathResponse,
    VideoResponse,
)
from app.services import case as case_service
from app.services import job as job_service
from app.services import storage

router = APIRouter(tags=["Videos"])


@router.post("/cases/{case_id}/videos/upload-path", response_model=UploadPathResponse)
def create_upload_path(
    case_id: str,
    body: UploadPathRequest,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    """Firebase Storage 업로드 경로를 발급한다.

    실제 업로드는 브라우저가 Firebase Storage SDK의 재개 가능 업로드로 수행한다.
    서버는 경로만 정하고, Storage Rules가 경로 선두 uid로 소유권을 강제한다.
    """
    case = case_service.get_case_for_user(db, case_id, user)

    storage.validate_upload_request(body.filename, body.content_type, body.size_bytes)

    # 경로는 Case 소유자 기준으로 만든다. ADMIN이 대리 업로드해도 소유자 경로에 들어간다.
    object_key = storage.build_original_key(case.owner_uid, case.id, body.filename)

    return UploadPathResponse(
        object_key=object_key,
        bucket=FIREBASE_STORAGE_BUCKET,
        max_size_bytes=MAX_UPLOAD_BYTES,
    )


@router.post(
    "/cases/{case_id}/videos/complete",
    response_model=UploadCompleteResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def complete_upload(
    case_id: str,
    body: UploadCompleteRequest,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    """업로드 완료를 검증하고 metadata job을 큐에 넣는다."""
    case = case_service.get_case_for_user(db, case_id, user)

    storage.validate_upload_request(body.original_filename, body.content_type, body.size_bytes)

    # 클라이언트가 보낸 경로를 그대로 신뢰하지 않는다.
    storage.assert_key_belongs_to(body.object_key, case.owner_uid, case.id)

    storage.verify_uploaded_object(
        object_key=body.object_key,
        expected_size=body.size_bytes,
        expected_content_type=body.content_type,
    )

    video = Video(
        case_id=case.id,
        object_key=body.object_key,
        original_filename=body.original_filename,
        content_type=body.content_type,
        size_bytes=body.size_bytes,
        checksum_sha256=body.checksum_sha256,
        upload_status=UploadStatus.METADATA_PENDING.value,
    )
    db.add(video)
    db.commit()
    db.refresh(video)

    case_service.update_status(db, case, CaseStatus.UPLOADED.value)

    job = job_service.create_job(
        db=db,
        case_id=case.id,
        job_type=JobType.METADATA.value,
        resource_id=video.id,
    )

    from app.tasks.metadata import extract_metadata

    async_result = extract_metadata.delay(video_id=video.id, job_id=job.id)
    job_service.attach_celery_task(db, job, async_result.id)

    return UploadCompleteResponse(
        video_id=video.id,
        job_id=job.id,
        status=UploadStatus.METADATA_PENDING,
    )


@router.get("/videos/{video_id}", response_model=VideoResponse)
def get_video(
    video_id: str,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    video = _get_video_for_user(db, video_id, user)
    return video


@router.post("/videos/{video_id}/download-url", response_model=DownloadUrlResponse)
def create_download_url(
    video_id: str,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    video = _get_video_for_user(db, video_id, user)
    url = storage.generate_signed_url(video.object_key)
    return DownloadUrlResponse(download_url=url, expires_in=SIGNED_URL_EXPIRE_SECONDS)


def _get_video_for_user(db: Session, video_id: str, user: User) -> Video:
    video = db.query(Video).filter(Video.id == video_id).first()
    if video is None:
        raise not_found("Video")

    case = case_service.get_case(db, video.case_id)
    if case is None:
        raise not_found("Case")

    if not user.is_admin and case.owner_uid != user.uid:
        raise forbidden("You do not own this video.")

    return video
