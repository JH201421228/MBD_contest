# 모든 모델을 여기서 import하여 Alembic이 감지할 수 있도록 함
from app.models.audit import AuditLog
from app.models.case import Case, Job, Video
from app.models.pipeline import (
    Interpretation,
    KeyFrame,
    NpuRequest,
    QualityCheck,
    Report,
    Segmentation,
    VlmRequest,
)
from app.models.user import User

__all__ = [
    "User",
    "Case",
    "Video",
    "Job",
    "AuditLog",
    "QualityCheck",
    "Segmentation",
    "KeyFrame",
    "NpuRequest",
    "Interpretation",
    "VlmRequest",
    "Report",
]
