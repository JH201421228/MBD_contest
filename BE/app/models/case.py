import uuid

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.enums import CaseStatus, UploadStatus, ViewType
from app.db.base import Base


def new_uuid() -> str:
    return str(uuid.uuid4())


class Case(Base):
    """분석 Case. 원본 영상 1개와 파이프라인 실행 결과를 묶는 단위."""

    __tablename__ = "cases"

    id = Column(String(36), primary_key=True, default=new_uuid)
    owner_uid = Column(
        String(128),
        ForeignKey("users.uid"),
        nullable=False,
        comment="소유자 Firebase UID",
    )
    title = Column(String(200), nullable=False)
    view_type = Column(
        String(20),
        nullable=False,
        default=ViewType.A4C.value,
        server_default=ViewType.A4C.value,
    )
    status = Column(
        String(40),
        nullable=False,
        default=CaseStatus.DRAFT.value,
        server_default=CaseStatus.DRAFT.value,
    )
    notes = Column(Text, nullable=True)
    current_revision = Column(Integer, nullable=False, default=1, server_default="1")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    deleted_at = Column(DateTime, nullable=True, comment="soft delete")

    owner = relationship("User", back_populates="cases")
    videos = relationship(
        "Video",
        back_populates="case",
        cascade="all, delete-orphan",
        order_by="Video.created_at",
    )
    jobs = relationship("Job", back_populates="case", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_cases_owner_created", "owner_uid", "created_at"),
        Index("idx_cases_status", "status"),
    )

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    def __repr__(self):
        return f"<Case(id={self.id}, title={self.title}, status={self.status})>"


class Video(Base):
    """업로드된 원본 영상. object_key는 Firebase Storage 경로."""

    __tablename__ = "videos"

    id = Column(String(36), primary_key=True, default=new_uuid)
    case_id = Column(String(36), ForeignKey("cases.id"), nullable=False, index=True)
    object_key = Column(String(1024), nullable=False)
    preview_object_key = Column(String(1024), nullable=True)
    original_filename = Column(String(255), nullable=False)
    content_type = Column(String(100), nullable=False)
    size_bytes = Column(BigInteger, nullable=False)
    checksum_sha256 = Column(String(64), nullable=True)
    upload_status = Column(
        String(30),
        nullable=False,
        default=UploadStatus.UPLOADED.value,
        server_default=UploadStatus.UPLOADED.value,
    )
    codec = Column(String(50), nullable=True)
    container_format = Column(String(50), nullable=True)
    duration_ms = Column(BigInteger, nullable=True)
    fps = Column(Numeric(8, 3), nullable=True)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    frame_count = Column(Integer, nullable=True)
    video_metadata = Column("metadata_json", JSON, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    case = relationship("Case", back_populates="videos")

    def __repr__(self):
        return f"<Video(id={self.id}, case_id={self.case_id}, status={self.upload_status})>"


class Job(Base):
    """비동기 작업 추적. Celery task와 1:1로 대응한다."""

    __tablename__ = "jobs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    case_id = Column(String(36), ForeignKey("cases.id"), nullable=False)
    job_type = Column(String(40), nullable=False)
    resource_id = Column(String(36), nullable=True, comment="대상 리소스 ID")
    celery_task_id = Column(String(255), nullable=True)
    status = Column(String(30), nullable=False, default="QUEUED", server_default="QUEUED")
    progress = Column(Integer, nullable=False, default=0, server_default="0")
    step = Column(String(80), nullable=True)
    attempt = Column(Integer, nullable=False, default=1, server_default="1")
    parameters_json = Column(JSON, nullable=True)
    detail_json = Column(JSON, nullable=True, comment="진행 상세 (batch 진행률 등)")
    error_code = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, nullable=False, default=0, server_default="0")
    queued_at = Column(DateTime, server_default=func.now())
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    case = relationship("Case", back_populates="jobs")

    __table_args__ = (Index("idx_jobs_case_status", "case_id", "status"),)

    def __repr__(self):
        return f"<Job(id={self.id}, type={self.job_type}, status={self.status})>"
