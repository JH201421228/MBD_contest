"""파이프라인 리소스 조회·직렬화 헬퍼."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.models.case import Video
from app.models.pipeline import (
    Interpretation,
    KeyFrame,
    QualityCheck,
    Report,
    Segmentation,
)
from app.schemas.pipeline import (
    InterpretationResponse,
    KeyFrameResponse,
    NpuSummary,
    QualityCheckResponse,
    ReportResponse,
    SegmentationResponse,
)
from app.services import storage


def latest_quality(db: Session, case_id: str) -> Optional[QualityCheck]:
    return (
        db.query(QualityCheck)
        .filter(QualityCheck.case_id == case_id)
        .order_by(QualityCheck.created_at.desc())
        .first()
    )


def latest_segmentation(db: Session, case_id: str) -> Optional[Segmentation]:
    return (
        db.query(Segmentation)
        .filter(Segmentation.case_id == case_id)
        .order_by(Segmentation.created_at.desc())
        .first()
    )


def latest_interpretation(
    db: Session, case_id: str, *, succeeded_only: bool = False
) -> Optional[Interpretation]:
    query = db.query(Interpretation).filter(Interpretation.case_id == case_id)
    if succeeded_only:
        query = query.filter(Interpretation.status == "SUCCEEDED")
    return query.order_by(Interpretation.created_at.desc()).first()


def latest_report(db: Session, case_id: str) -> Optional[Report]:
    return (
        db.query(Report)
        .filter(Report.case_id == case_id)
        .order_by(Report.created_at.desc())
        .first()
    )


def latest_video(db: Session, case_id: str) -> Optional[Video]:
    return (
        db.query(Video)
        .filter(Video.case_id == case_id)
        .order_by(Video.created_at.desc())
        .first()
    )


def _safe_url(object_key: Optional[str]) -> Optional[str]:
    if not object_key:
        return None
    try:
        return storage.generate_signed_url(object_key)
    except Exception:  # noqa: BLE001 - 아직 생성 전이거나 삭제된 경우
        return None


def serialize_key_frames(key_frames: list[KeyFrame]) -> list[KeyFrameResponse]:
    result = []
    for kf in key_frames:
        item = KeyFrameResponse.model_validate(kf, from_attributes=True)
        item.original_url = _safe_url(kf.original_object_key)
        item.overlay_url = _safe_url(kf.overlay_object_key)
        result.append(item)
    return result


def serialize_quality(qc: Optional[QualityCheck]) -> Optional[QualityCheckResponse]:
    if qc is None:
        return None
    return QualityCheckResponse.model_validate(qc, from_attributes=True)


def serialize_segmentation(
    db: Session, seg: Optional[Segmentation]
) -> Optional[SegmentationResponse]:
    if seg is None:
        return None

    response = SegmentationResponse.model_validate(seg, from_attributes=True)
    response.npu = NpuSummary(
        endpoint_alias=seg.npu_endpoint_alias,
        remote_model_id=seg.npu_remote_model_id,
        model_revision=seg.npu_model_revision,
        total_batches=seg.npu_total_batches,
        failed_batches=seg.npu_failed_batches,
        retried_batches=seg.npu_retried_batches,
        inference_time_ms=seg.npu_inference_time_ms,
    )
    response.overlay_preview_url = _safe_url(seg.overlay_preview_key)

    key_frames = (
        db.query(KeyFrame)
        .filter(KeyFrame.segmentation_id == seg.id)
        .order_by(KeyFrame.frame_index)
        .all()
    )
    response.key_frames = serialize_key_frames(key_frames)

    if seg.error_code:
        response.error = {"code": seg.error_code, "message": seg.error_message}

    return response


def serialize_interpretation(
    db: Session, interp: Optional[Interpretation]
) -> Optional[InterpretationResponse]:
    if interp is None:
        return None

    response = InterpretationResponse.model_validate(interp, from_attributes=True)
    response.usage = {
        "input_tokens": interp.input_tokens,
        "output_tokens": interp.output_tokens,
        "estimated_cost_usd": float(interp.estimated_cost_usd or 0),
    }

    key_frames = (
        db.query(KeyFrame)
        .filter(KeyFrame.segmentation_id == interp.segmentation_id)
        .order_by(KeyFrame.frame_index)
        .all()
    )
    response.key_frames = serialize_key_frames(key_frames)

    if interp.error_code:
        response.error = {"code": interp.error_code, "message": interp.error_message}

    return response


def serialize_report(report: Optional[Report]) -> Optional[ReportResponse]:
    if report is None:
        return None

    response = ReportResponse.model_validate(report, from_attributes=True)
    response.download_url = _safe_url(report.object_key)

    if report.error_code:
        response.error = {"code": report.error_code, "message": report.error_message}

    return response
