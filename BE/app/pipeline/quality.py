"""품질 검사 (02_FUNCTIONAL_SPEC QC-001, QC-002).

점수 구성:
    integrity 20 + resolution 10 + frame 10
    + brightness 10 + contrast 10 + blur 10
    + motion 20 + view 10 = 100

PASS: 70 이상이고 fatal 없음 / WARNING: 50~69 / FAIL: 50 미만 또는 fatal
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from app.services.frames import FrameSequence
from app.services.video import VideoMetadata

MIN_FRAMES = 32
MIN_EDGE_PX = 112

ALGORITHM_VERSION = "qc-v1"


@dataclass
class QualityResult:
    decision: str
    overall_score: float
    metrics: dict
    warnings: list[dict] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.decision in {"PASS", "WARNING"}


def _score_range(value: float, low: float, high: float, points: float) -> float:
    """value가 [low, high] 안이면 만점, 벗어날수록 선형 감점."""
    if value >= high:
        return points
    if value <= low:
        return 0.0
    return points * (value - low) / (high - low)


def _brightness_score(frames: np.ndarray) -> tuple[float, float]:
    mean = float(frames.mean())
    # 40~150을 적정 범위로 보고 중앙(95)에서 멀어질수록 감점한다.
    distance = abs(mean - 95.0)
    score = max(0.0, 1.0 - distance / 95.0) * 100
    return round(mean, 2), round(score, 2)


def _contrast_score(frames: np.ndarray) -> tuple[float, float]:
    std = float(frames.std())
    # 표준편차 45 이상이면 충분한 대비로 본다.
    score = min(1.0, std / 45.0) * 100
    return round(std, 2), round(score, 2)


def _blur_score(frames: np.ndarray) -> tuple[float, float]:
    """라플라시안 분산으로 선명도를 본다. 값이 클수록 선명하다."""
    sample = frames[:: max(1, len(frames) // 16)].astype(np.float32)
    laplacian = (
        -4 * sample[:, 1:-1, 1:-1]
        + sample[:, :-2, 1:-1]
        + sample[:, 2:, 1:-1]
        + sample[:, 1:-1, :-2]
        + sample[:, 1:-1, 2:]
    )
    variance = float(laplacian.var())
    score = min(1.0, variance / 300.0) * 100
    return round(variance, 2), round(score, 2)


def _motion_score(frames: np.ndarray) -> tuple[float, float]:
    """연속 프레임 차이의 평균. 정지 영상이면 0에 가깝다."""
    if len(frames) < 2:
        return 0.0, 0.0
    diff = np.abs(frames[1:].astype(np.int16) - frames[:-1].astype(np.int16))
    coverage = float(diff.mean())
    score = min(1.0, coverage / 6.0) * 100
    return round(coverage, 3), round(score, 2)


def _view_score(frames: np.ndarray) -> tuple[float, float]:
    """초음파 sector 형태인지 대략 확인한다.

    부채꼴 영상은 가장자리(특히 상단 모서리)가 검고 중앙이 밝다.
    실제 view 분류 모델이 붙기 전까지 쓰는 근사 지표다.
    """
    mean_frame = frames.mean(axis=0)
    h, w = mean_frame.shape

    corners = np.concatenate(
        [
            mean_frame[: h // 5, : w // 5].ravel(),
            mean_frame[: h // 5, -w // 5 :].ravel(),
        ]
    )
    center = mean_frame[h // 4 : 3 * h // 4, w // 4 : 3 * w // 4]

    corner_mean = float(corners.mean())
    center_mean = float(center.mean())

    if center_mean <= 1e-6:
        return 0.0, 0.0

    contrast_ratio = max(0.0, (center_mean - corner_mean) / center_mean)
    confidence = min(1.0, contrast_ratio / 0.55)
    return round(confidence, 3), round(confidence * 100, 2)


def compute_quality(sequence: FrameSequence, meta: VideoMetadata) -> QualityResult:
    frames = sequence.frames
    warnings: list[dict] = []
    fatal = False

    frame_count = meta.frame_count or sequence.count
    width = meta.width or sequence.source_width
    height = meta.height or sequence.source_height

    # --- fatal 조건 ---
    if frame_count < MIN_FRAMES:
        fatal = True
        warnings.append(
            {
                "code": "TOO_FEW_FRAMES",
                "severity": "FATAL",
                "message": f"프레임이 {frame_count}장으로 최소 {MIN_FRAMES}장에 미달합니다.",
            }
        )

    if width < MIN_EDGE_PX or height < MIN_EDGE_PX:
        fatal = True
        warnings.append(
            {
                "code": "RESOLUTION_TOO_LOW",
                "severity": "FATAL",
                "message": f"해상도 {width}×{height}가 최소 {MIN_EDGE_PX}px에 미달합니다.",
            }
        )

    # --- 항목별 점수 ---
    integrity = 20.0  # 여기까지 왔다면 decode는 성공한 것이다

    resolution_score = _score_range(min(width, height), MIN_EDGE_PX, 480, 10.0)
    frame_score = _score_range(frame_count, MIN_FRAMES, 96, 10.0)

    brightness_mean, brightness_pct = _brightness_score(frames)
    contrast_std, contrast_pct = _contrast_score(frames)
    blur_variance, blur_pct = _blur_score(frames)
    motion_coverage, motion_pct = _motion_score(frames)
    view_confidence, view_pct = _view_score(frames)

    overall = (
        integrity
        + resolution_score
        + frame_score
        + brightness_pct / 100 * 10
        + contrast_pct / 100 * 10
        + blur_pct / 100 * 10
        + motion_pct / 100 * 20
        + view_pct / 100 * 10
    )
    overall = round(min(100.0, max(0.0, overall)), 2)

    # --- 경고 ---
    if brightness_pct < 60:
        warnings.append(
            {
                "code": "BRIGHTNESS_OUT_OF_RANGE",
                "severity": "WARNING",
                "message": f"평균 밝기 {brightness_mean}가 권장 범위를 벗어납니다.",
            }
        )
    if contrast_pct < 60:
        warnings.append(
            {
                "code": "LOW_CONTRAST",
                "severity": "WARNING",
                "message": "대비가 낮아 분할 정확도가 떨어질 수 있습니다.",
            }
        )
    if blur_pct < 50:
        warnings.append(
            {
                "code": "BLURRY",
                "severity": "WARNING",
                "message": "영상이 흐릿합니다.",
            }
        )
    if motion_pct < 40:
        warnings.append(
            {
                "code": "LOW_MOTION_COVERAGE",
                "severity": "WARNING",
                "message": "심장 운동이 충분히 관찰되지 않습니다. 정지 영상일 수 있습니다.",
            }
        )
    if view_pct < 40:
        warnings.append(
            {
                "code": "VIEW_MISMATCH",
                "severity": "WARNING",
                "message": "초음파 sector 형태가 뚜렷하지 않습니다.",
            }
        )

    if fatal or overall < 50:
        decision = "FAIL"
    elif overall < 70:
        decision = "WARNING"
    else:
        decision = "PASS"

    metrics = {
        "frame_count": frame_count,
        "fps": round(sequence.fps, 2),
        "width": width,
        "height": height,
        "brightness_mean": brightness_mean,
        "brightness_score": brightness_pct,
        "contrast_std": contrast_std,
        "contrast_score": contrast_pct,
        "blur_variance": blur_variance,
        "blur_score": blur_pct,
        "motion_coverage": motion_coverage,
        "motion_coverage_score": motion_pct,
        "view_confidence": view_confidence,
        "view_score": view_pct,
        "component_points": {
            "integrity": integrity,
            "resolution": round(resolution_score, 2),
            "frame": round(frame_score, 2),
            "brightness": round(brightness_pct / 100 * 10, 2),
            "contrast": round(contrast_pct / 100 * 10, 2),
            "blur": round(blur_pct / 100 * 10, 2),
            "motion": round(motion_pct / 100 * 20, 2),
            "view": round(view_pct / 100 * 10, 2),
        },
    }

    return QualityResult(
        decision=decision,
        overall_score=overall,
        metrics=metrics,
        warnings=warnings,
    )
