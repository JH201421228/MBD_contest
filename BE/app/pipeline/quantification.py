"""LV 정량화 (02_FUNCTIONAL_SPEC QNT-001 ~ QNT-006).

area curve → ED/ES → EF-proxy → sector wall motion → key frame 선정
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

SMOOTH_WINDOW = 5
HYPOKINETIC_RATIO = 0.6  # 전체 평균의 60% 미만이면 hypokinetic 후보

SECTOR_NAMES = [
    "basal_septal",
    "mid_septal",
    "apical_septal",
    "basal_lateral",
    "mid_lateral",
    "apical_lateral",
]


@dataclass
class KeyFrameSpec:
    frame_key: str
    role: str
    frame_index: int


@dataclass
class QuantificationResult:
    metrics: dict
    key_frames: list[KeyFrameSpec] = field(default_factory=list)
    phase_detection_failed: bool = False


def _smooth(values: np.ndarray, window: int = SMOOTH_WINDOW) -> np.ndarray:
    if values.size < window:
        return values.astype(np.float32)
    kernel = np.ones(window, dtype=np.float32) / window
    padded = np.pad(values.astype(np.float32), window // 2, mode="edge")
    return np.convolve(padded, kernel, mode="valid")[: values.size]


def _find_extrema(curve: np.ndarray) -> tuple[list[int], list[int]]:
    """극대/극소점을 찾는다. prominence로 노이즈 극점을 걸러낸다."""
    if curve.size < 3:
        return [], []

    span = float(curve.max() - curve.min())
    prominence = span * 0.15
    if prominence <= 0:
        return [], []

    maxima, minima = [], []
    for i in range(1, curve.size - 1):
        if curve[i] >= curve[i - 1] and curve[i] > curve[i + 1]:
            if curve[i] - curve.min() > prominence:
                maxima.append(i)
        if curve[i] <= curve[i - 1] and curve[i] < curve[i + 1]:
            if curve.max() - curve[i] > prominence:
                minima.append(i)

    return maxima, minima


def _sector_of(angle_deg: float, radius_ratio: float) -> str:
    """극좌표를 6개 sector 이름으로 변환한다.

    angle_deg: centroid 기준 각도 (-180~180, 음수가 좌측=septal)
    radius_ratio: apex(0)에서 base(1)까지의 상대 위치
    """
    wall = "septal" if angle_deg < 0 else "lateral"

    if radius_ratio < 1 / 3:
        level = "apical"
    elif radius_ratio < 2 / 3:
        level = "mid"
    else:
        level = "basal"

    return f"{level}_{wall}"


def _boundary_radii(mask: np.ndarray, n_rays: int = 72) -> tuple[np.ndarray, np.ndarray]:
    """centroid에서 방사형으로 경계까지의 거리를 샘플링한다.

    반환: (각도 배열 deg, 반경 배열 px)
    """
    ys, xs = np.nonzero(mask)
    if ys.size == 0:
        return np.zeros(n_rays), np.zeros(n_rays)

    cy, cx = ys.mean(), xs.mean()
    height, width = mask.shape
    max_radius = math.hypot(height, width) / 2

    angles = np.linspace(-180, 180, n_rays, endpoint=False)
    radii = np.zeros(n_rays, dtype=np.float32)

    for i, angle in enumerate(angles):
        rad = math.radians(angle)
        dy, dx = math.cos(rad), math.sin(rad)
        r = 0.0
        step = 0.5
        last_inside = 0.0
        while r < max_radius:
            y = int(round(cy + dy * r))
            x = int(round(cx + dx * r))
            if not (0 <= y < height and 0 <= x < width) or not mask[y, x]:
                break
            last_inside = r
            r += step
        radii[i] = last_inside

    return angles, radii


def quantify(masks: np.ndarray, fps: float) -> QuantificationResult:
    count, height, width = masks.shape
    total_pixels = height * width

    areas_px = masks.reshape(count, -1).sum(axis=1).astype(np.float32)
    areas_norm = areas_px / total_pixels
    smoothed = _smooth(areas_norm)

    maxima, minima = _find_extrema(smoothed)

    phase_failed = not maxima or not minima
    ed_index = int(np.argmax(smoothed)) if phase_failed else maxima[0]
    es_index = int(np.argmin(smoothed)) if phase_failed else None

    if not phase_failed:
        # ED 이후 첫 극소점을 ES로 본다 (없으면 전체 최소점).
        after = [m for m in minima if m > ed_index]
        es_index = after[0] if after else int(np.argmin(smoothed))

    cycle_count = max(len(maxima), 1) if not phase_failed else 0
    heart_rate = None
    if not phase_failed and len(maxima) >= 2 and fps > 0:
        cycle_frames = float(np.mean(np.diff(maxima)))
        if cycle_frames > 0:
            heart_rate = round(60.0 * fps / cycle_frames, 1)

    area_ed = float(smoothed[ed_index])
    area_es = float(smoothed[es_index])
    ef_proxy = None
    if area_ed > 0 and not phase_failed:
        ef_proxy = round((area_ed - area_es) / area_ed * 100, 2)

    sectors = _sector_metrics(masks, ed_index, es_index, phase_failed)

    key_frames = _select_key_frames(count, ed_index, es_index, sectors, phase_failed)

    metrics = {
        "ed_frame_index": None if phase_failed else int(ed_index),
        "es_frame_index": None if phase_failed else int(es_index),
        "cycle_count": cycle_count,
        "heart_rate_bpm": heart_rate,
        "ef_proxy": ef_proxy,
        "phase_detection_failed": phase_failed,
        "area_curve": [round(float(v), 5) for v in smoothed],
        "area_curve_raw": [round(float(v), 5) for v in areas_norm],
        "sectors": sectors,
        "frame_count": count,
        "fps": round(fps, 2),
    }

    return QuantificationResult(
        metrics=metrics,
        key_frames=key_frames,
        phase_detection_failed=phase_failed,
    )


def _sector_metrics(
    masks: np.ndarray, ed_index: int, es_index: int, phase_failed: bool
) -> list[dict]:
    if phase_failed:
        return [
            {"name": name, "fractional_shortening": None, "hypokinetic_candidate": False}
            for name in SECTOR_NAMES
        ]

    angles, radii_ed = _boundary_radii(masks[ed_index])
    _, radii_es = _boundary_radii(masks[es_index])

    max_r = float(radii_ed.max()) if radii_ed.size else 0.0
    buckets: dict[str, list[float]] = {name: [] for name in SECTOR_NAMES}

    for i, angle in enumerate(angles):
        r_ed = float(radii_ed[i])
        if r_ed <= 1e-6 or max_r <= 0:
            continue
        r_es = float(radii_es[i])
        fs = (r_ed - r_es) / r_ed

        # apex는 위쪽(각도 0에 가까움), base는 아래쪽
        radius_ratio = min(1.0, r_ed / max_r)
        name = _sector_of(angle, radius_ratio)
        buckets[name].append(fs)

    values = {
        name: (round(float(np.mean(vals)), 4) if vals else None)
        for name, vals in buckets.items()
    }

    present = [v for v in values.values() if v is not None]
    mean_fs = float(np.mean(present)) if present else 0.0
    threshold = mean_fs * HYPOKINETIC_RATIO

    return [
        {
            "name": name,
            "fractional_shortening": values[name],
            "hypokinetic_candidate": bool(
                values[name] is not None and mean_fs > 0 and values[name] < threshold
            ),
        }
        for name in SECTOR_NAMES
    ]


def _select_key_frames(
    count: int,
    ed_index: int,
    es_index: int,
    sectors: list[dict],
    phase_failed: bool,
) -> list[KeyFrameSpec]:
    if phase_failed:
        # QNT-006: 유효 cycle 미검출 시 등간격 4장으로 대체한다.
        step = max(1, count // 4)
        indices = [min(count - 1, i * step) for i in range(4)]
        return [
            KeyFrameSpec(frame_key=f"kf_extra_{i + 1}", role="EXTRA", frame_index=idx)
            for i, idx in enumerate(sorted(set(indices)))
        ]

    specs = [
        KeyFrameSpec(frame_key="kf_ed", role="ED", frame_index=int(ed_index)),
        KeyFrameSpec(frame_key="kf_es", role="ES", frame_index=int(es_index)),
    ]

    # hypokinetic 후보가 있으면 ED~ES 중간 프레임을 최대 2장 추가한다.
    hypokinetic = [s for s in sectors if s["hypokinetic_candidate"]]
    if hypokinetic:
        low, high = sorted((int(ed_index), int(es_index)))
        mid = (low + high) // 2
        extras = [idx for idx in {mid} if idx not in {ed_index, es_index}]
        for i, idx in enumerate(extras[:2]):
            specs.append(
                KeyFrameSpec(
                    frame_key=f"kf_extra_{i + 1}", role="EXTRA", frame_index=int(idx)
                )
            )

    return specs
