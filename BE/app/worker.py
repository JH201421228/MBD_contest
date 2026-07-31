"""Celery 앱.

Cloudtype 컨테이너는 언제든 재시작될 수 있으므로 acks_late와
task_reject_on_worker_lost를 켜서 진행 중이던 작업이 유실되지 않게 한다.
"""

from celery import Celery

from app.core.config import CELERY_TASK_ALWAYS_EAGER, REDIS_URL

celery_app = Celery("echomi", broker=REDIS_URL, backend=REDIS_URL)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    result_expires=60 * 60 * 24,
    task_track_started=True,
    # Redis 없이 로컬에서 돌릴 때 task를 호출 즉시 인라인 실행한다.
    task_always_eager=CELERY_TASK_ALWAYS_EAGER,
    task_eager_propagates=False,
    task_routes={
        "app.tasks.metadata.*": {"queue": "metadata"},
        "app.tasks.quality.*": {"queue": "quality"},
        "app.tasks.segmentation.*": {"queue": "segmentation"},
        "app.tasks.interpretation.*": {"queue": "vlm"},
        "app.tasks.report.*": {"queue": "report"},
    },
)

celery_app.autodiscover_tasks(["app.tasks"])

# task 모듈을 명시적으로 import 하여 워커 기동 시 등록되도록 한다.
import app.tasks  # noqa: E402,F401
