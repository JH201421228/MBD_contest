"""CI·로컬 기본 구현. 실제 NPU 서버를 호출하지 않는다.

중앙에 타원형 mask를 생성하여 후처리·정량화 파이프라인을 결정적으로 검증한다.
failure_plan으로 특정 batch의 실패를 재현할 수 있어 AC-007/AC-008 테스트에 쓴다.
"""

from __future__ import annotations

import numpy as np

from app.providers.segmentation.base import BatchMaskResult, NpuError, ProviderHealth


class MockSegmentationProvider:
    def __init__(
        self,
        *,
        endpoint_alias: str = "mock",
        batch_size: int = 16,
        healthy: bool = True,
        failure_plan: dict[int, str] | None = None,
    ):
        self.endpoint_alias = endpoint_alias
        self.batch_size = batch_size
        self._healthy = healthy
        # {batch_index: error_code} — 해당 batch 호출 시 실패시킨다.
        self.failure_plan = failure_plan or {}
        self.call_count = 0

    def infer_batch(self, frames: np.ndarray, batch_id: str = "batch") -> BatchMaskResult:
        index = self.call_count
        self.call_count += 1

        if index in self.failure_plan:
            code = self.failure_plan[index]
            raise NpuError(code, f"Mock failure for batch {index}.", retryable=True)

        batch, _, height, width = frames.shape
        masks = np.zeros((batch, height, width), dtype=np.float32)

        yy, xx = np.mgrid[0:height, 0:width]
        center_y, center_x = height / 2, width / 2

        for i in range(batch):
            # batch 안에서 크기를 흔들어 area curve가 평평하지 않게 만든다.
            phase = (index * batch + i) % 30
            scale = 0.85 + 0.15 * np.cos(2 * np.pi * phase / 30)
            ry, rx = height * 0.28 * scale, width * 0.18 * scale
            ellipse = ((yy - center_y) / ry) ** 2 + ((xx - center_x) / rx) ** 2
            masks[i] = np.clip(1.0 - ellipse, 0.0, 1.0)

        return BatchMaskResult(
            masks=masks,
            model_id="mock-lvseg",
            model_revision="mock-0",
            inference_time_ms=1,
            http_status=200,
            attempts=1,
        )

    def health(self) -> ProviderHealth:
        return ProviderHealth(
            healthy=self._healthy,
            detail="mock provider",
            endpoint_alias=self.endpoint_alias,
        )
