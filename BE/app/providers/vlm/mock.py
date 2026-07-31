"""CI·로컬 기본 구현. 외부 VLM API를 호출하지 않는다.

정량 지표에서 결정적으로 소견을 만들어내며, evidence.reference는 항상 실제
입력 key를 가리키므로 검증 파이프라인을 그대로 통과한다.
scripted_responses로 schema 위반·금지 표현 시나리오를 재현할 수 있다.
"""

from __future__ import annotations

import json

from app.providers.vlm.base import (
    InterpretationRequest,
    ProviderHealth,
    VlmError,
    VLMResponse,
    VlmUsage,
)


class MockVLMProvider:
    provider_name = "mock"

    def __init__(
        self,
        *,
        model: str = "mock-vlm",
        scripted_responses: list[dict | Exception] | None = None,
    ):
        self.model = model
        # 순서대로 소비한다. 비면 정량 지표 기반 응답을 생성한다.
        self.scripted_responses = list(scripted_responses or [])
        self.call_count = 0

    def interpret(self, request: InterpretationRequest) -> VLMResponse:
        self.call_count += 1

        for frame in request.key_frames:
            if not frame.masked:
                raise VlmError(
                    "VLM_PROVIDER_ERROR",
                    f"Key frame {frame.frame_id} was not masked; refusing to send.",
                    retryable=False,
                )

        if self.scripted_responses:
            scripted = self.scripted_responses.pop(0)
            if isinstance(scripted, Exception):
                raise scripted
            payload = scripted
        else:
            payload = self._build_payload(request)

        raw_text = json.dumps(payload, ensure_ascii=False)
        return VLMResponse(
            payload=payload,
            raw_text=raw_text,
            provider=self.provider_name,
            model=self.model,
            prompt_version=request.prompt_version or "mock",
            usage=VlmUsage(input_tokens=100, output_tokens=50, estimated_cost_usd=0.0),
            latency_ms=1,
            attempts=self.call_count,
        )

    def _build_payload(self, request: InterpretationRequest) -> dict:
        metrics = request.lv_metrics or {}
        sectors = metrics.get("sectors") or []
        hypokinetic = [s for s in sectors if s.get("hypokinetic_candidate")]
        ef_proxy = metrics.get("ef_proxy")

        findings = []
        evidence = []

        for sector in hypokinetic:
            name = sector.get("name", "unknown")
            findings.append(
                {
                    "region": name,
                    "observation": "수축기 반경 변화가 다른 분절 대비 낮습니다.",
                    "severity": "ABNORMAL",
                }
            )
            evidence.append(
                {
                    "claim": f"{name} 분절의 fractional shortening 저하",
                    "source": "METRIC",
                    "reference": f"sectors.{name}.fractional_shortening",
                }
            )

        if not findings:
            findings.append(
                {
                    "region": "global",
                    "observation": "분절별 수축기 운동이 대체로 유지됩니다.",
                    "severity": "NORMAL",
                }
            )

        if ef_proxy is not None:
            evidence.append(
                {
                    "claim": f"EF-proxy {ef_proxy}%",
                    "source": "METRIC",
                    "reference": "ef_proxy",
                }
            )

        if request.key_frames:
            evidence.append(
                {
                    "claim": "ES frame에서 심내막 경계 이동 폭 확인",
                    "source": "KEY_FRAME",
                    "reference": request.key_frames[-1].frame_id,
                }
            )

        if len(hypokinetic) >= 2:
            risk_level, confidence = "HIGH", "MEDIUM"
        elif hypokinetic:
            risk_level, confidence = "INTERMEDIATE", "MEDIUM"
        else:
            risk_level, confidence = "LOW", "HIGH"

        return {
            "risk_level": risk_level,
            "confidence": confidence,
            "summary": "정량 지표 기반 mock 해석 결과입니다.",
            "findings": findings,
            "evidence": evidence,
            "limitations": [
                "단일 A4C 평면 기반이며 전체 심근을 평가하지 않습니다.",
                "EF-proxy는 면적 기반 근사값입니다.",
            ],
            "insufficient_evidence": False,
        }

    def health(self) -> ProviderHealth:
        return ProviderHealth(healthy=True, detail="mock provider", provider=self.provider_name)
