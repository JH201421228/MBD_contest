"""VLMProvider 팩토리."""

from functools import lru_cache

from app.core import config
from app.providers.vlm.anthropic import AnthropicProvider
from app.providers.vlm.base import (
    InterpretationRequest,
    KeyFrameImage,
    ProviderHealth,
    VlmError,
    VLMProvider,
    VLMResponse,
    VlmUsage,
)
from app.providers.vlm.mock import MockVLMProvider

__all__ = [
    "VLMProvider",
    "VLMResponse",
    "VlmUsage",
    "VlmError",
    "InterpretationRequest",
    "KeyFrameImage",
    "ProviderHealth",
    "MockVLMProvider",
    "AnthropicProvider",
    "get_vlm_provider",
]


@lru_cache(maxsize=1)
def get_vlm_provider() -> VLMProvider:
    if config.VLM_PROVIDER == "anthropic":
        if not config.VLM_API_KEY:
            raise RuntimeError("VLM_PROVIDER=anthropic requires VLM_API_KEY.")
        return AnthropicProvider(
            api_key=config.VLM_API_KEY,
            model=config.VLM_MODEL,
            api_base=config.VLM_API_BASE,
            temperature=config.VLM_TEMPERATURE,
            max_output_tokens=config.VLM_MAX_OUTPUT_TOKENS,
            timeout_seconds=config.VLM_TIMEOUT_SECONDS,
            max_retries=config.VLM_MAX_RETRIES,
            retry_backoff_seconds=config.VLM_RETRY_BACKOFF_SECONDS,
        )

    return MockVLMProvider()
