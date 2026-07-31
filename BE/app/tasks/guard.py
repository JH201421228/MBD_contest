"""Task 실패를 job에 기록하는 가드.

Celery eager 모드(로컬)에서는 예외가 전파되지 않아 job이 RUNNING에 멈춘 채로
남는다. 워커 모드에서도 예상 못 한 예외로 job이 영영 진행 중으로 보이면
사용자가 무한히 폴링하게 되므로, 반드시 FAILED로 마감한다.
"""

from __future__ import annotations

import functools

from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.services import job as job_service

logger = get_logger(__name__)


def fail_job_on_error(fn):
    """task 본문에서 예외가 나면 job을 FAILED로 마감한다.

    task 시그니처에 job_id 키워드 인자가 있어야 한다.
    """

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:  # noqa: BLE001 - 어떤 예외든 job에 남겨야 한다
            job_id = kwargs.get("job_id")
            logger.exception("Task %s failed (job=%s)", fn.__name__, job_id)

            if job_id:
                db = SessionLocal()
                try:
                    job = job_service.get_job(db, job_id)
                    job_service.mark_failed(
                        db,
                        job,
                        "INTERNAL_ERROR",
                        # 사용자 노출 문구와 내부 stack trace를 섞지 않는다.
                        f"{type(exc).__name__}: {exc}",
                    )
                except Exception:  # noqa: BLE001
                    logger.exception("Could not mark job %s as failed", job_id)
                finally:
                    db.close()

            raise

    return wrapper
