"""VLMProvider 계약.

risk 판단과 소견 서술은 외부 VLM API가 생성한다. 애플리케이션 코드는
이 인터페이스에만 의존하며 provider SDK를 직접 참조하지 않는다.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable


class VlmError(Exception):
    def __init__(self, code: str, message: str, *, retryable: bool, http_status: int | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.http_status = http_status


@dataclass
class KeyFrameImage:
    """VLM에 전달하는 key frame 한 장.

    masked는 장비 burn-in 텍스트 마스킹 적용 여부다.
    마스킹되지 않은 이미지는 외부로 전송하지 않는다(11_SECURITY_PRIVACY).
    """

    frame_id: str
    role: str
    png_bytes: bytes
    masked: bool


@dataclass
class InterpretationRequest:
    key_frames: list[KeyFrameImage]
    lv_metrics: dict
    quality_summary: dict
    segmentation_summary: dict
    context: dict
    language: str = "ko-KR"
    prompt_version: str = ""


@dataclass
class VlmUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_usd: float = 0.0


@dataclass
class VLMResponse:
    payload: dict
    raw_text: str
    provider: str
    model: str
    prompt_version: str
    usage: VlmUsage = field(default_factory=VlmUsage)
    latency_ms: int = 0
    attempts: int = 1


@dataclass
class ProviderHealth:
    healthy: bool
    detail: str = ""
    provider: str = ""


@runtime_checkable
class VLMProvider(Protocol):
    provider_name: str
    model: str

    def interpret(self, request: InterpretationRequest) -> VLMResponse:
        ...

    def health(self) -> ProviderHealth:
        ...
