from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import FindingSeverity, RiskLevel, VlmConfidence


class StartResponse(BaseModel):
    """비동기 단계 시작 공통 응답."""

    id: str
    job_id: str
    status: str


class QualityCheckResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    status: str
    decision: Optional[str] = None
    overall_score: Optional[float] = None
    metrics: Optional[dict] = Field(default=None, validation_alias="metrics_json")
    warnings: Optional[list[dict]] = Field(default=None, validation_alias="warnings_json")
    created_at: Optional[datetime] = None


class KeyFrameResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str = Field(validation_alias="frame_key")
    role: str
    frame_index: int
    masked: bool
    sent_to_vlm: bool
    original_url: Optional[str] = None
    overlay_url: Optional[str] = None


class NpuSummary(BaseModel):
    endpoint_alias: Optional[str] = None
    remote_model_id: Optional[str] = None
    model_revision: Optional[str] = None
    total_batches: Optional[int] = None
    failed_batches: Optional[int] = None
    retried_batches: Optional[int] = None
    inference_time_ms: Optional[int] = None


class SegmentationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    status: str
    strategy: str
    mean_confidence: Optional[float] = None
    failed_frame_ratio: Optional[float] = None
    temporal_consistency: Optional[float] = None
    fallback_used: bool = False
    ed_frame_index: Optional[int] = None
    es_frame_index: Optional[int] = None
    ef_proxy: Optional[float] = None
    phase_detection_failed: bool = False
    lv_metrics: Optional[dict] = Field(default=None, validation_alias="lv_metrics_json")
    npu: Optional[NpuSummary] = None
    key_frames: list[KeyFrameResponse] = []
    overlay_preview_url: Optional[str] = None
    error: Optional[dict] = None
    created_at: Optional[datetime] = None


class Finding(BaseModel):
    region: str
    observation: str
    severity: FindingSeverity


class Evidence(BaseModel):
    claim: str
    source: str
    reference: str


class InterpretationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    segmentation_id: str
    status: str
    risk_level: Optional[RiskLevel] = None
    confidence: Optional[VlmConfidence] = None
    insufficient_evidence: bool = False
    metric_mismatch: bool = False
    summary: Optional[str] = Field(default=None, validation_alias="summary_text")
    findings: Optional[list[Any]] = Field(default=None, validation_alias="findings_json")
    evidence: Optional[list[Any]] = Field(default=None, validation_alias="evidence_json")
    limitations: Optional[list[Any]] = Field(
        default=None, validation_alias="limitations_json"
    )
    provider: Optional[str] = None
    vlm_model: Optional[str] = None
    prompt_version: Optional[str] = None
    attempt_count: int = 0
    latency_ms: Optional[int] = None
    usage: Optional[dict] = None
    key_frames: list[KeyFrameResponse] = []
    disclaimer: str = "AI-generated interpretation. Not a diagnosis."
    error: Optional[dict] = None
    created_at: Optional[datetime] = None


class InterpretationRequestBody(BaseModel):
    segmentation_id: Optional[str] = None
    language: str = "ko-KR"


class ReportRequestBody(BaseModel):
    interpretation_id: Optional[str] = None
    format: str = Field(default="HTML", pattern="^(PDF|HTML)$")
    language: str = "ko-KR"


class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    interpretation_id: str
    format: str
    language: str
    status: str
    download_url: Optional[str] = None
    generated_at: Optional[datetime] = None
    error: Optional[dict] = None
    created_at: Optional[datetime] = None


class CasePipelineResponse(BaseModel):
    """History·Results 화면이 한 번에 쓰는 Case 통합 상태."""

    case_id: str
    status: str
    quality: Optional[QualityCheckResponse] = None
    segmentation: Optional[SegmentationResponse] = None
    interpretation: Optional[InterpretationResponse] = None
    report: Optional[ReportResponse] = None
