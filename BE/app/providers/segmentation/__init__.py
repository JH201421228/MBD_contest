"""SegmentationProvider 팩토리."""

from functools import lru_cache

from app.core import config
from app.providers.segmentation.base import (
    BatchMaskResult,
    NpuError,
    ProviderHealth,
    SegmentationProvider,
)
from app.providers.segmentation.mock import MockSegmentationProvider
from app.providers.segmentation.npu_http import NpuHttpProvider

__all__ = [
    "SegmentationProvider",
    "BatchMaskResult",
    "ProviderHealth",
    "NpuError",
    "MockSegmentationProvider",
    "NpuHttpProvider",
    "get_segmentation_provider",
]


@lru_cache(maxsize=1)
def get_segmentation_provider() -> SegmentationProvider:
    if config.SEGMENTATION_PROVIDER == "npu_http":
        if not config.NPU_ENDPOINT:
            raise RuntimeError("SEGMENTATION_PROVIDER=npu_http requires NPU_ENDPOINT.")
        return NpuHttpProvider(
            endpoint=config.NPU_ENDPOINT,
            api_token=config.NPU_API_TOKEN,
            remote_model_id=config.NPU_REMOTE_MODEL_ID,
            endpoint_alias=config.NPU_ENDPOINT_ALIAS,
            batch_size=config.NPU_BATCH_SIZE,
            timeout_seconds=config.NPU_TIMEOUT_SECONDS,
            max_retries=config.NPU_MAX_RETRIES,
            retry_backoff_seconds=config.NPU_RETRY_BACKOFF_SECONDS,
            ca_bundle=config.NPU_CA_BUNDLE,
        )

    return MockSegmentationProvider(
        endpoint_alias=config.NPU_ENDPOINT_ALIAS,
        batch_size=config.NPU_BATCH_SIZE,
    )
