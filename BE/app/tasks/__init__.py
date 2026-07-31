"""Celery task 모듈.

worker.py가 autodiscover 하도록 하위 모듈을 여기서 import 한다.
"""

from app.tasks import metadata  # noqa: F401

__all__ = ["metadata"]
