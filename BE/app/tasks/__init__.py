"""Celery task 모듈.

worker.py가 autodiscover 하도록 하위 모듈을 여기서 import 한다.
"""

from app.tasks import (  # noqa: F401
    interpretation,
    metadata,
    quality,
    report,
    segmentation,
)

__all__ = ["metadata", "quality", "segmentation", "interpretation", "report"]
