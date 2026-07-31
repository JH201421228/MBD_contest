"""NPU 서버 HTTP 어댑터.

주의: 요청/응답 형식은 07_AI_PIPELINE_SPEC의 "NPU 추론 계약 (기본안)"을 따른다.
실제 NPU 서버 스펙을 확인하면 _encode/_decode와 페이로드 구성만 교체하고,
재시도·검증·기록 로직은 그대로 재사용한다.
"""

from __future__ import annotations

import base64
import io
import random
import time

import httpx
import numpy as np

from app.core.logging import get_logger
from app.providers.segmentation.base import (
    BatchMaskResult,
    NpuError,
    ProviderHealth,
    validate_masks,
)

logger = get_logger(__name__)

_RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}


def _encode_npy(array: np.ndarray) -> str:
    buffer = io.BytesIO()
    np.save(buffer, array, allow_pickle=False)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def _decode_npy(payload: str) -> np.ndarray:
    raw = base64.b64decode(payload)
    return np.load(io.BytesIO(raw), allow_pickle=False)


class NpuHttpProvider:
    def __init__(
        self,
        endpoint: str,
        api_token: str | None,
        remote_model_id: str,
        *,
        endpoint_alias: str = "npu",
        batch_size: int = 16,
        timeout_seconds: int = 30,
        max_retries: int = 3,
        retry_backoff_seconds: int = 2,
        ca_bundle: str | None = None,
    ):
        self.endpoint = endpoint
        self.api_token = api_token
        self.remote_model_id = remote_model_id
        self.endpoint_alias = endpoint_alias
        self.batch_size = batch_size
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        self._verify = ca_bundle if ca_bundle else True

    def _headers(self, batch_id: str) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "X-Request-ID": batch_id}
        if self.api_token:
            headers["Authorization"] = f"Bearer {self.api_token}"
        return headers

    def infer_batch(self, frames: np.ndarray, batch_id: str = "batch") -> BatchMaskResult:
        expected_batch = frames.shape[0]
        payload = {
            "model_id": self.remote_model_id,
            "batch_id": batch_id,
            "input": {
                "dtype": "float32",
                "shape": list(frames.shape),
                "encoding": "base64-npy",
                "data": _encode_npy(frames.astype(np.float32)),
            },
        }

        last_error: NpuError | None = None

        for attempt in range(1, self.max_retries + 1):
            try:
                return self._post_once(payload, expected_batch, batch_id, attempt)
            except NpuError as exc:
                last_error = exc
                if not exc.retryable or attempt == self.max_retries:
                    raise
                delay = self.retry_backoff_seconds * (2 ** (attempt - 1))
                delay += random.uniform(0, delay * 0.1)
                logger.warning(
                    "NPU batch %s attempt %d failed (%s), retrying in %.1fs",
                    batch_id,
                    attempt,
                    exc.code,
                    delay,
                )
                time.sleep(delay)

        raise last_error  # pragma: no cover - 루프에서 반드시 raise/return 한다

    def _post_once(
        self,
        payload: dict,
        expected_batch: int,
        batch_id: str,
        attempt: int,
    ) -> BatchMaskResult:
        started = time.monotonic()
        try:
            with httpx.Client(timeout=self.timeout_seconds, verify=self._verify) as client:
                response = client.post(
                    self.endpoint,
                    json=payload,
                    headers=self._headers(batch_id),
                )
        except httpx.TimeoutException as exc:
            raise NpuError("NPU_TIMEOUT", f"NPU request timed out: {exc}", retryable=True)
        except httpx.HTTPError as exc:
            raise NpuError(
                "NPU_CONNECTION_ERROR",
                f"Failed to reach the NPU server: {exc}",
                retryable=True,
            )

        elapsed_ms = int((time.monotonic() - started) * 1000)

        if response.status_code >= 400:
            retryable = response.status_code in _RETRYABLE_STATUS
            code = "NPU_SERVER_ERROR" if response.status_code >= 500 else "NPU_CONNECTION_ERROR"
            # 응답 본문에 토큰이 반향될 수 있으므로 앞부분만 남긴다.
            raise NpuError(
                code,
                f"NPU server returned {response.status_code}: {response.text[:200]}",
                retryable=retryable,
                http_status=response.status_code,
            )

        try:
            body = response.json()
            masks = _decode_npy(body["output"]["data"])
        except (ValueError, KeyError, TypeError) as exc:
            raise NpuError(
                "NPU_INVALID_RESPONSE",
                f"Could not parse the NPU response: {exc}",
                retryable=False,
                http_status=response.status_code,
            )

        masks = np.squeeze(masks, axis=1) if masks.ndim == 4 and masks.shape[1] == 1 else masks
        validate_masks(masks, expected_batch)

        return BatchMaskResult(
            masks=masks,
            model_id=body.get("model_id", self.remote_model_id),
            model_revision=body.get("model_revision"),
            inference_time_ms=body.get("inference_time_ms", elapsed_ms),
            http_status=response.status_code,
            attempts=attempt,
        )

    def health(self) -> ProviderHealth:
        try:
            with httpx.Client(timeout=5, verify=self._verify) as client:
                response = client.get(
                    self.endpoint.rstrip("/").rsplit("/", 1)[0] + "/health",
                    headers={"Authorization": f"Bearer {self.api_token}"}
                    if self.api_token
                    else {},
                )
            healthy = response.status_code < 400
            return ProviderHealth(
                healthy=healthy,
                detail=f"HTTP {response.status_code}",
                endpoint_alias=self.endpoint_alias,
            )
        except httpx.HTTPError as exc:
            return ProviderHealth(
                healthy=False,
                detail=str(exc),
                endpoint_alias=self.endpoint_alias,
            )
