"""SegmentationProvider 계약.

LV segmentation 추론은 자체 NPU 서버가 수행한다. 애플리케이션 코드는
이 인터페이스에만 의존하며 HTTP 세부사항이나 NPU SDK를 직접 참조하지 않는다.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

import numpy as np


class NpuError(Exception):
    """NPU 호출 실패. code는 04_API_SPEC의 error code와 대응한다."""

    def __init__(self, code: str, message: str, *, retryable: bool, http_status: int | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.http_status = http_status


@dataclass
class BatchMaskResult:
    """frame batch 하나에 대한 추론 결과.

    masks는 [B, H, W] 형태의 0~1 확률맵이다. threshold는 호출자가 적용한다.
    """

    masks: np.ndarray
    model_id: str
    model_revision: str | None = None
    inference_time_ms: int | None = None
    http_status: int | None = None
    attempts: int = 1


@dataclass
class ProviderHealth:
    healthy: bool
    detail: str = ""
    endpoint_alias: str = ""
    extra: dict = field(default_factory=dict)


@runtime_checkable
class SegmentationProvider(Protocol):
    """batch 단위 추론과 health 확인을 제공한다."""

    endpoint_alias: str
    batch_size: int

    def infer_batch(self, frames: np.ndarray) -> BatchMaskResult:
        """frames: [B, 3, H, W] float32. 반환 masks: [B, H, W] 0~1."""
        ...

    def health(self) -> ProviderHealth:
        ...


def validate_masks(masks: np.ndarray, expected_batch: int) -> np.ndarray:
    """NPU 응답 검증. 규약 위반은 재시도해도 나아지지 않으므로 retryable=False."""
    if masks.ndim != 3:
        raise NpuError(
            "NPU_INVALID_RESPONSE",
            f"Expected 3-dimensional masks [B,H,W], got shape {masks.shape}.",
            retryable=False,
        )

    if masks.shape[0] != expected_batch:
        raise NpuError(
            "NPU_INVALID_RESPONSE",
            f"Batch dimension mismatch: sent {expected_batch}, received {masks.shape[0]}.",
            retryable=False,
        )

    if not np.isfinite(masks).all():
        raise NpuError(
            "NPU_INVALID_RESPONSE",
            "Masks contain NaN or Inf.",
            retryable=False,
        )

    if masks.min() < 0.0 or masks.max() > 1.0:
        raise NpuError(
            "NPU_INVALID_RESPONSE",
            f"Masks must be probabilities in [0,1], got [{masks.min()}, {masks.max()}].",
            retryable=False,
        )

    return masks
