from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import (
    CaseStatus,
    JobStatus,
    JobType,
    UploadStatus,
    ViewType,
)


class CaseCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    view_type: ViewType = ViewType.A4C
    notes: Optional[str] = Field(default=None, max_length=2000)


class VideoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    original_filename: str
    content_type: str
    size_bytes: int
    upload_status: UploadStatus
    codec: Optional[str] = None
    container_format: Optional[str] = None
    duration_ms: Optional[int] = None
    fps: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    frame_count: Optional[int] = None
    created_at: Optional[datetime] = None


class CaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    owner_uid: str
    title: str
    view_type: ViewType
    status: CaseStatus
    notes: Optional[str] = None
    current_revision: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class CaseDetailResponse(CaseResponse):
    videos: list[VideoResponse] = []


class UploadPathRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=100)
    size_bytes: int = Field(gt=0)


class UploadPathResponse(BaseModel):
    object_key: str
    bucket: Optional[str] = None
    max_size_bytes: int


class UploadCompleteRequest(BaseModel):
    object_key: str = Field(min_length=1, max_length=1024)
    original_filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=100)
    size_bytes: int = Field(gt=0)
    checksum_sha256: Optional[str] = Field(default=None, max_length=64)


class UploadCompleteResponse(BaseModel):
    video_id: str
    job_id: str
    status: UploadStatus


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    type: JobType = Field(validation_alias="job_type")
    status: JobStatus
    progress: int
    step: Optional[str] = None
    attempt: int
    detail: Optional[dict] = Field(default=None, validation_alias="detail_json")
    error: Optional[dict] = None


class DownloadUrlResponse(BaseModel):
    download_url: str
    expires_in: int
