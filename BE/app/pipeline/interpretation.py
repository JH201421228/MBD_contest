"""VLM 요청 구성과 응답 검증 (02_FUNCTIONAL_SPEC INT-001 ~ INT-004)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

RISK_LEVELS = {"LOW", "INTERMEDIATE", "HIGH"}
CONFIDENCES = {"LOW", "MEDIUM", "HIGH"}
SEVERITIES = {"NORMAL", "BORDERLINE", "ABNORMAL"}
SOURCES = {"METRIC", "KEY_FRAME"}

# 11_SECURITY_PRIVACY 금지 표현. prompts/forbidden_phrases.ko.txt와 함께 관리한다.
FORBIDDEN_PATTERNS = [
    r"확진",
    r"진단(?:됨|되었|입니다|합니다|결과)",
    r"확실(?:히|한)\s*(?:심근경색|경색)",
    r"병변\s*위치(?:는|가)?\s*(?:여기|이곳|해당)",
    r"치료(?:를)?\s*(?:권장|권고|시작)",
    r"처방",
]


@dataclass
class ValidationResult:
    ok: bool
    code: str | None = None
    violations: list[str] = field(default_factory=list)
    metric_mismatch: bool = False

    def as_repair_note(self) -> str:
        return "; ".join(self.violations)


def collect_metric_keys(lv_metrics: dict) -> set[str]:
    """evidence.reference로 허용할 지표 key 목록."""
    keys: set[str] = set()

    for key, value in (lv_metrics or {}).items():
        if key in {"area_curve", "area_curve_raw", "sectors"}:
            continue
        keys.add(key)

    for sector in (lv_metrics or {}).get("sectors") or []:
        name = sector.get("name")
        if not name:
            continue
        keys.add(f"sectors.{name}")
        keys.add(f"sectors.{name}.fractional_shortening")

    keys.add("area_curve")
    return keys


def _find_forbidden(text: str) -> list[str]:
    hits = []
    for pattern in FORBIDDEN_PATTERNS:
        if re.search(pattern, text):
            hits.append(pattern)
    return hits


def _all_text(payload: dict) -> str:
    parts = [str(payload.get("summary") or "")]
    for finding in payload.get("findings") or []:
        parts.append(str(finding.get("observation") or ""))
        parts.append(str(finding.get("region") or ""))
    for item in payload.get("evidence") or []:
        parts.append(str(item.get("claim") or ""))
    parts.extend(str(item) for item in payload.get("limitations") or [])
    return "\n".join(parts)


def validate(
    payload: dict,
    *,
    metric_keys: set[str],
    key_frame_ids: set[str],
    lv_metrics: dict | None = None,
) -> ValidationResult:
    violations: list[str] = []

    # 1. schema
    if not isinstance(payload, dict):
        return ValidationResult(False, "VLM_OUTPUT_SCHEMA_INVALID", ["Response is not an object."])

    insufficient = bool(payload.get("insufficient_evidence"))

    if not insufficient:
        risk = payload.get("risk_level")
        if risk not in RISK_LEVELS:
            violations.append(f"risk_level must be one of {sorted(RISK_LEVELS)}, got {risk!r}.")

        confidence = payload.get("confidence")
        if confidence not in CONFIDENCES:
            violations.append(
                f"confidence must be one of {sorted(CONFIDENCES)}, got {confidence!r}."
            )

    if not isinstance(payload.get("summary"), str) or not payload.get("summary").strip():
        violations.append("summary must be a non-empty string.")

    findings = payload.get("findings")
    if not isinstance(findings, list):
        violations.append("findings must be an array.")
    else:
        for i, finding in enumerate(findings):
            if not isinstance(finding, dict):
                violations.append(f"findings[{i}] must be an object.")
                continue
            if not finding.get("region"):
                violations.append(f"findings[{i}].region is required.")
            if not finding.get("observation"):
                violations.append(f"findings[{i}].observation is required.")
            if finding.get("severity") not in SEVERITIES:
                violations.append(
                    f"findings[{i}].severity must be one of {sorted(SEVERITIES)}."
                )

    evidence = payload.get("evidence")
    if not isinstance(evidence, list):
        violations.append("evidence must be an array.")
    elif not insufficient and not evidence:
        violations.append("evidence must not be empty unless insufficient_evidence is true.")

    if violations:
        return ValidationResult(False, "VLM_OUTPUT_SCHEMA_INVALID", violations)

    # 2. evidence reference 대조
    for i, item in enumerate(evidence or []):
        if not isinstance(item, dict):
            violations.append(f"evidence[{i}] must be an object.")
            continue

        source = item.get("source")
        reference = item.get("reference")

        if source not in SOURCES:
            violations.append(f"evidence[{i}].source must be one of {sorted(SOURCES)}.")
            continue
        if not item.get("claim"):
            violations.append(f"evidence[{i}].claim is required.")

        if source == "METRIC" and reference not in metric_keys:
            violations.append(
                f"evidence[{i}].reference '{reference}' is not a metric key that was provided."
            )
        if source == "KEY_FRAME" and reference not in key_frame_ids:
            violations.append(
                f"evidence[{i}].reference '{reference}' is not a key frame id that was provided."
            )

    if violations:
        return ValidationResult(False, "VLM_OUTPUT_SCHEMA_INVALID", violations)

    # 3. 금지 표현
    forbidden = _find_forbidden(_all_text(payload))
    if forbidden:
        return ValidationResult(
            False,
            "VLM_OUTPUT_FORBIDDEN_PHRASE",
            [f"Forbidden expression matched: {p}" for p in forbidden],
        )

    # 4. risk_level과 정량 지표 정합성 (경고만, 차단하지 않음)
    mismatch = False
    if lv_metrics and not insufficient:
        ef_proxy = lv_metrics.get("ef_proxy")
        hypokinetic = [
            s for s in (lv_metrics.get("sectors") or []) if s.get("hypokinetic_candidate")
        ]
        risk = payload.get("risk_level")
        if ef_proxy is not None:
            if risk == "HIGH" and ef_proxy >= 55 and not hypokinetic:
                mismatch = True
            if risk == "LOW" and (ef_proxy < 40 or len(hypokinetic) >= 2):
                mismatch = True

    return ValidationResult(True, None, [], metric_mismatch=mismatch)
