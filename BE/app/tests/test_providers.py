"""원격 추론 어댑터 계약 테스트. 실제 NPU·VLM을 호출하지 않는다."""

import numpy as np
import pytest

from app.providers.segmentation.base import NpuError, validate_masks
from app.providers.segmentation.mock import MockSegmentationProvider
from app.providers.vlm.base import InterpretationRequest, KeyFrameImage, VlmError
from app.providers.vlm.mock import MockVLMProvider


def _frames(batch: int = 4, size: int = 64) -> np.ndarray:
    return np.zeros((batch, 3, size, size), dtype=np.float32)


class TestMaskValidation:
    def test_accepts_valid_masks(self):
        masks = np.full((4, 8, 8), 0.5, dtype=np.float32)
        assert validate_masks(masks, 4) is masks

    def test_rejects_batch_mismatch(self):
        with pytest.raises(NpuError) as exc:
            validate_masks(np.zeros((3, 8, 8), dtype=np.float32), 4)
        assert exc.value.code == "NPU_INVALID_RESPONSE"
        assert exc.value.retryable is False

    def test_rejects_wrong_rank(self):
        with pytest.raises(NpuError):
            validate_masks(np.zeros((4, 1, 8, 8), dtype=np.float32), 4)

    def test_rejects_nan(self):
        masks = np.zeros((2, 4, 4), dtype=np.float32)
        masks[0, 0, 0] = np.nan
        with pytest.raises(NpuError) as exc:
            validate_masks(masks, 2)
        assert "NaN" in exc.value.message

    def test_rejects_out_of_range_probabilities(self):
        masks = np.full((2, 4, 4), 1.5, dtype=np.float32)
        with pytest.raises(NpuError) as exc:
            validate_masks(masks, 2)
        assert "probabilities" in exc.value.message


class TestMockSegmentationProvider:
    def test_returns_probability_masks(self):
        provider = MockSegmentationProvider()
        result = provider.infer_batch(_frames(batch=4))

        assert result.masks.shape == (4, 64, 64)
        assert result.masks.min() >= 0.0
        assert result.masks.max() <= 1.0
        assert result.model_id == "mock-lvseg"

    def test_masks_vary_across_frames(self):
        """area curve가 평평하면 ED/ES 검출 테스트가 무의미해진다."""
        provider = MockSegmentationProvider()
        result = provider.infer_batch(_frames(batch=16))
        areas = [(result.masks[i] > 0.5).sum() for i in range(16)]
        assert len(set(areas)) > 1

    def test_failure_plan_triggers_retryable_error(self):
        provider = MockSegmentationProvider(failure_plan={0: "NPU_TIMEOUT"})
        with pytest.raises(NpuError) as exc:
            provider.infer_batch(_frames())
        assert exc.value.code == "NPU_TIMEOUT"
        assert exc.value.retryable is True

    def test_health_reports_alias(self):
        provider = MockSegmentationProvider(endpoint_alias="lab-npu-01")
        health = provider.health()
        assert health.healthy is True
        assert health.endpoint_alias == "lab-npu-01"


def _request(masked: bool = True) -> InterpretationRequest:
    return InterpretationRequest(
        key_frames=[
            KeyFrameImage(frame_id="kf_ed", role="ED", png_bytes=b"x", masked=masked),
            KeyFrameImage(frame_id="kf_es", role="ES", png_bytes=b"y", masked=masked),
        ],
        lv_metrics={
            "ef_proxy": 42.0,
            "sectors": [
                {"name": "mid_septal", "fractional_shortening": 0.12, "hypokinetic_candidate": True},
                {"name": "mid_lateral", "fractional_shortening": 0.31, "hypokinetic_candidate": False},
            ],
        },
        quality_summary={"overall_score": 84, "decision": "PASS"},
        segmentation_summary={"mean_confidence": 0.92, "failed_frame_ratio": 0.03},
        context={"view_type": "A4C", "fps": 30, "frame_count": 312},
        prompt_version="test-v1",
    )


class TestMockVLMProvider:
    def test_evidence_references_real_metric_keys(self):
        request = _request()
        response = MockVLMProvider().interpret(request)

        payload = response.payload
        assert payload["risk_level"] in {"LOW", "INTERMEDIATE", "HIGH"}
        assert payload["insufficient_evidence"] is False

        metric_refs = {
            item["reference"] for item in payload["evidence"] if item["source"] == "METRIC"
        }
        assert "ef_proxy" in metric_refs
        assert "sectors.mid_septal.fractional_shortening" in metric_refs

        frame_refs = {
            item["reference"] for item in payload["evidence"] if item["source"] == "KEY_FRAME"
        }
        assert frame_refs <= {"kf_ed", "kf_es"}

    def test_refuses_unmasked_key_frames(self):
        """11_SECURITY_PRIVACY: 마스킹되지 않은 이미지는 외부로 보내지 않는다."""
        with pytest.raises(VlmError) as exc:
            MockVLMProvider().interpret(_request(masked=False))
        assert exc.value.retryable is False

    def test_scripted_response_is_returned_verbatim(self):
        scripted = {"risk_level": "HIGH", "confidence": "LOW"}
        provider = MockVLMProvider(scripted_responses=[scripted])
        assert provider.interpret(_request()).payload == scripted

    def test_scripted_exception_is_raised(self):
        provider = MockVLMProvider(
            scripted_responses=[VlmError("VLM_TIMEOUT", "boom", retryable=True)]
        )
        with pytest.raises(VlmError):
            provider.interpret(_request())
