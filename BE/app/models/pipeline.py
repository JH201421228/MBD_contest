"""파이프라인 단계별 결과 모델.

quality_checks → segmentations (+ key_frames, npu_requests)
→ interpretations (+ vlm_requests) → reports
"""

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base
from app.models.case import new_uuid

# SQLite는 INTEGER PRIMARY KEY만 rowid 별칭으로 보고 autoincrement 한다.
# BIGINT로 두면 로컬 개발(SQLite)에서 NOT NULL 제약 위반이 난다.
AutoBigInt = BigInteger().with_variant(Integer, "sqlite")


class QualityCheck(Base):
    __tablename__ = "quality_checks"

    id = Column(String(36), primary_key=True, default=new_uuid)
    case_id = Column(String(36), ForeignKey("cases.id"), nullable=False, index=True)
    video_id = Column(String(36), ForeignKey("videos.id"), nullable=False)
    algorithm_version = Column(String(80), nullable=False, default="qc-v1")
    status = Column(String(30), nullable=False)
    decision = Column(String(20), nullable=True, comment="PASS / WARNING / FAIL")
    overall_score = Column(Numeric(6, 2), nullable=True)
    metrics_json = Column(JSON, nullable=True)
    warnings_json = Column(JSON, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    case = relationship("Case")


class Segmentation(Base):
    __tablename__ = "segmentations"

    id = Column(String(36), primary_key=True, default=new_uuid)
    case_id = Column(String(36), ForeignKey("cases.id"), nullable=False)
    video_id = Column(String(36), ForeignKey("videos.id"), nullable=False)
    revision = Column(Integer, nullable=False, default=1)
    strategy = Column(String(30), nullable=False, default="FULL_MASK")
    status = Column(String(30), nullable=False)
    mean_confidence = Column(Numeric(8, 5), nullable=True)
    failed_frame_ratio = Column(Numeric(8, 5), nullable=True)
    temporal_consistency = Column(Numeric(8, 5), nullable=True)
    fallback_used = Column(Boolean, nullable=False, default=False)

    overlay_preview_key = Column(String(1024), nullable=True)

    # 정량화 결과
    ed_frame_index = Column(Integer, nullable=True)
    es_frame_index = Column(Integer, nullable=True)
    ef_proxy = Column(Numeric(6, 2), nullable=True)
    phase_detection_failed = Column(Boolean, nullable=False, default=False)
    lv_metrics_json = Column(JSON, nullable=True)

    # NPU 실행 정보
    npu_endpoint_alias = Column(String(80), nullable=True)
    npu_remote_model_id = Column(String(120), nullable=True)
    npu_model_revision = Column(String(80), nullable=True)
    npu_total_batches = Column(Integer, nullable=True)
    npu_failed_batches = Column(Integer, nullable=True)
    npu_retried_batches = Column(Integer, nullable=True)
    npu_inference_time_ms = Column(BigInteger, nullable=True)

    error_code = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    case = relationship("Case")
    key_frames = relationship(
        "KeyFrame",
        back_populates="segmentation",
        cascade="all, delete-orphan",
        order_by="KeyFrame.frame_index",
    )

    __table_args__ = (Index("idx_seg_case_revision", "case_id", "revision"),)


class KeyFrame(Base):
    """VLM 입력으로 쓰는 key frame. masked=False면 외부로 전송하지 않는다."""

    __tablename__ = "key_frames"

    id = Column(String(36), primary_key=True, default=new_uuid)
    segmentation_id = Column(String(36), ForeignKey("segmentations.id"), nullable=False)
    frame_key = Column(String(40), nullable=False, comment="kf_ed / kf_es / kf_extra_1")
    role = Column(String(20), nullable=False, comment="ED / ES / EXTRA")
    frame_index = Column(Integer, nullable=False)
    original_object_key = Column(String(1024), nullable=False)
    overlay_object_key = Column(String(1024), nullable=True)
    masked = Column(Boolean, nullable=False, default=False)
    sent_to_vlm = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, server_default=func.now())

    segmentation = relationship("Segmentation", back_populates="key_frames")

    __table_args__ = (
        UniqueConstraint("segmentation_id", "frame_key", name="uk_key_frame"),
    )


class NpuRequest(Base):
    """NPU 추론 시도 단위 기록. batch 부분 실패와 재시도 추적용."""

    __tablename__ = "npu_requests"

    id = Column(AutoBigInt, primary_key=True, autoincrement=True)
    segmentation_id = Column(String(36), ForeignKey("segmentations.id"), nullable=False)
    batch_no = Column(Integer, nullable=False)
    attempt_no = Column(Integer, nullable=False)
    start_frame = Column(Integer, nullable=False)
    end_frame = Column(Integer, nullable=False)
    endpoint = Column(String(1024), nullable=False)
    remote_model_id = Column(String(120), nullable=True)
    model_revision = Column(String(80), nullable=True)
    http_status = Column(Integer, nullable=True)
    latency_ms = Column(BigInteger, nullable=True)
    error_code = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)
    requested_at = Column(DateTime, server_default=func.now())

    __table_args__ = (
        UniqueConstraint(
            "segmentation_id", "batch_no", "attempt_no", name="uk_npu_attempt"
        ),
    )


class Interpretation(Base):
    """외부 VLM API 호출 결과. 자체 분류 모델을 대체한다."""

    __tablename__ = "interpretations"

    id = Column(String(36), primary_key=True, default=new_uuid)
    case_id = Column(String(36), ForeignKey("cases.id"), nullable=False)
    segmentation_id = Column(String(36), ForeignKey("segmentations.id"), nullable=False)
    revision = Column(Integer, nullable=False, default=1)
    status = Column(String(30), nullable=False)

    provider = Column(String(60), nullable=True)
    vlm_model = Column(String(120), nullable=True)
    prompt_version = Column(String(80), nullable=True)
    language = Column(String(20), nullable=False, default="ko-KR")

    risk_level = Column(String(20), nullable=True)
    confidence = Column(String(20), nullable=True)
    insufficient_evidence = Column(Boolean, nullable=False, default=False)
    metric_mismatch = Column(Boolean, nullable=False, default=False)

    summary_text = Column(Text, nullable=True)
    findings_json = Column(JSON, nullable=True)
    evidence_json = Column(JSON, nullable=True)
    limitations_json = Column(JSON, nullable=True)

    request_payload_key = Column(String(1024), nullable=True)
    raw_response_key = Column(String(1024), nullable=True)

    attempt_count = Column(Integer, nullable=False, default=0)
    latency_ms = Column(BigInteger, nullable=True)
    input_tokens = Column(Integer, nullable=True)
    output_tokens = Column(Integer, nullable=True)
    estimated_cost_usd = Column(Numeric(10, 6), nullable=True)

    error_code = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    case = relationship("Case")
    segmentation = relationship("Segmentation")

    __table_args__ = (
        Index("idx_interpretation_case_revision", "case_id", "revision"),
        Index("idx_interpretation_status", "status"),
    )


class VlmRequest(Base):
    __tablename__ = "vlm_requests"

    id = Column(AutoBigInt, primary_key=True, autoincrement=True)
    interpretation_id = Column(
        String(36), ForeignKey("interpretations.id"), nullable=False
    )
    attempt_no = Column(Integer, nullable=False)
    provider = Column(String(60), nullable=False)
    model = Column(String(120), nullable=False)
    endpoint = Column(String(1024), nullable=True)
    http_status = Column(Integer, nullable=True)
    latency_ms = Column(BigInteger, nullable=True)
    input_tokens = Column(Integer, nullable=True)
    output_tokens = Column(Integer, nullable=True)
    estimated_cost_usd = Column(Numeric(10, 6), nullable=True)
    provider_request_id = Column(String(255), nullable=True)
    error_code = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)
    requested_at = Column(DateTime, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("interpretation_id", "attempt_no", name="uk_vlm_attempt"),
    )


class Report(Base):
    """저장된 해석을 렌더링한 리포트. VLM을 재호출하지 않는다."""

    __tablename__ = "reports"

    id = Column(String(36), primary_key=True, default=new_uuid)
    case_id = Column(String(36), ForeignKey("cases.id"), nullable=False, index=True)
    interpretation_id = Column(
        String(36), ForeignKey("interpretations.id"), nullable=False
    )
    format = Column(String(20), nullable=False, default="HTML")
    language = Column(String(20), nullable=False, default="ko-KR")
    status = Column(String(30), nullable=False)
    object_key = Column(String(1024), nullable=True)
    snapshot_json = Column(JSON, nullable=True, comment="생성 시점 불변 스냅샷")
    error_code = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)
    generated_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    case = relationship("Case")
    interpretation = relationship("Interpretation")
