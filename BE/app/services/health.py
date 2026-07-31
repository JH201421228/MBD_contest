"""원격 의존성 health 체크.

폴링마다 외부 호출이 나가면 그 자체가 부하·비용이 되므로 결과를 캐시한다.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from app.core.config import NPU_HEALTH_CACHE_SECONDS, VLM_HEALTH_CACHE_SECONDS
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class CachedHealth:
    healthy: bool
    detail: str
    checked_at: float
    label: str = ""


_cache: dict[str, CachedHealth] = {}


def _cached(key: str, ttl: int, probe) -> CachedHealth:
    now = time.monotonic()
    hit = _cache.get(key)
    if hit is not None and now - hit.checked_at < ttl:
        return hit

    try:
        result = probe()
        entry = CachedHealth(
            healthy=result.healthy,
            detail=result.detail,
            checked_at=now,
            label=getattr(result, "endpoint_alias", "") or getattr(result, "provider", ""),
        )
    except Exception as exc:  # 외부 의존성 예외로 health 엔드포인트가 죽으면 안 된다
        logger.warning("Health probe %s failed: %s", key, exc)
        entry = CachedHealth(healthy=False, detail=str(exc), checked_at=now)

    _cache[key] = entry
    return entry


def npu_health() -> CachedHealth:
    from app.providers.segmentation import get_segmentation_provider

    return _cached("npu", NPU_HEALTH_CACHE_SECONDS, lambda: get_segmentation_provider().health())


def vlm_health() -> CachedHealth:
    from app.providers.vlm import get_vlm_provider

    return _cached("vlm", VLM_HEALTH_CACHE_SECONDS, lambda: get_vlm_provider().health())


def reset_cache() -> None:
    _cache.clear()
