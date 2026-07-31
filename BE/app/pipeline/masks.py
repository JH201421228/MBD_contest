"""Mask 후처리 (07_AI_PIPELINE_SPEC Segmentation 후처리).

threshold → largest component → hole fill → close → 실패 검사 → temporal smoothing

scipy/OpenCV 없이 numpy만으로 구현한다. 프레임별 파이썬 루프 대신
[T, H, W] 스택 전체를 한 번에 처리해야 실용적인 속도가 나온다.
(프레임당 BFS는 256×256×240프레임에서 수십 초 이상 걸린다.)
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

THRESHOLD = 0.5
MIN_AREA_RATIO = 0.01
MAX_AREA_RATIO = 0.70
MIN_CONFIDENCE = 0.5
MAX_CENTROID_JUMP_RATIO = 0.25

# label propagation 반복 상한. 영역 지름보다 크면 충분하다.
MAX_PROPAGATION_STEPS = 512


@dataclass
class MaskPostprocessResult:
    masks: np.ndarray  # [T, H, W] bool
    failed_frames: list[int]
    mean_confidence: float
    temporal_consistency: float
    centroids: np.ndarray  # [T, 2] (y, x), 실패 프레임은 nan


def _propagate_max(values: np.ndarray, allowed: np.ndarray) -> np.ndarray:
    """allowed 영역 안에서 4-이웃 최댓값을 수렴할 때까지 전파한다.

    values, allowed: [T, H, W]. 프레임(T) 축으로는 전파하지 않는다.
    """
    current = values
    for _ in range(MAX_PROPAGATION_STEPS):
        nxt = current

        # 위/아래/좌/우 이웃과 max
        nxt = np.maximum(nxt, np.pad(current[:, 1:, :], ((0, 0), (0, 1), (0, 0))))
        nxt = np.maximum(nxt, np.pad(current[:, :-1, :], ((0, 0), (1, 0), (0, 0))))
        nxt = np.maximum(nxt, np.pad(current[:, :, 1:], ((0, 0), (0, 0), (0, 1))))
        nxt = np.maximum(nxt, np.pad(current[:, :, :-1], ((0, 0), (0, 0), (1, 0))))

        nxt = np.where(allowed, nxt, 0)

        if np.array_equal(nxt, current):
            break
        current = nxt

    return current


def _largest_components(binary: np.ndarray) -> np.ndarray:
    """각 프레임에서 가장 큰 4-연결 성분만 남긴다. [T, H, W] 일괄 처리."""
    count, height, width = binary.shape
    if not binary.any():
        return binary

    # 픽셀마다 고유 id를 주고 연결된 영역 안에서 최댓값을 전파하면
    # 같은 성분에 속한 픽셀은 모두 같은 라벨(성분 내 최대 id)을 갖게 된다.
    ids = np.arange(1, height * width + 1, dtype=np.int32).reshape(1, height, width)
    labels = np.where(binary, ids, 0).astype(np.int32)
    labels = _propagate_max(labels, binary)

    result = np.zeros_like(binary)

    for t in range(count):
        frame_labels = labels[t]
        if not frame_labels.any():
            continue
        values, counts = np.unique(frame_labels[frame_labels > 0], return_counts=True)
        winner = values[np.argmax(counts)]
        result[t] = frame_labels == winner

    return result


def _fill_holes(binary: np.ndarray) -> np.ndarray:
    """가장자리에서 배경을 전파하고, 닿지 않은 배경을 구멍으로 보고 채운다."""
    background = ~binary
    seed = np.zeros_like(binary, dtype=np.int32)

    # 테두리의 배경 픽셀을 시작점으로 삼는다.
    seed[:, 0, :] = background[:, 0, :]
    seed[:, -1, :] = background[:, -1, :]
    seed[:, :, 0] = background[:, :, 0]
    seed[:, :, -1] = background[:, :, -1]

    outside = _propagate_max(seed, background) > 0
    return binary | ~outside


def _dilate(binary: np.ndarray) -> np.ndarray:
    result = binary.copy()
    result[:, 1:, :] |= binary[:, :-1, :]
    result[:, :-1, :] |= binary[:, 1:, :]
    result[:, :, 1:] |= binary[:, :, :-1]
    result[:, :, :-1] |= binary[:, :, 1:]
    return result


def _erode(binary: np.ndarray) -> np.ndarray:
    # 경계 밖은 True로 취급해 테두리가 깎이지 않게 한다.
    result = binary.copy()
    result[:, 1:, :] &= binary[:, :-1, :]
    result[:, :-1, :] &= binary[:, 1:, :]
    result[:, :, 1:] &= binary[:, :, :-1]
    result[:, :, :-1] &= binary[:, :, 1:]
    return result


def _close(binary: np.ndarray) -> np.ndarray:
    return _erode(_dilate(binary))


def _centroids_of(masks: np.ndarray) -> np.ndarray:
    count, height, width = masks.shape
    ys = np.arange(height, dtype=np.float32).reshape(1, height, 1)
    xs = np.arange(width, dtype=np.float32).reshape(1, 1, width)

    areas = masks.sum(axis=(1, 2)).astype(np.float32)
    result = np.full((count, 2), np.nan, dtype=np.float32)

    valid = areas > 0
    if valid.any():
        sum_y = (masks * ys).sum(axis=(1, 2))
        sum_x = (masks * xs).sum(axis=(1, 2))
        result[valid, 0] = sum_y[valid] / areas[valid]
        result[valid, 1] = sum_x[valid] / areas[valid]

    return result


def postprocess(probabilities: np.ndarray) -> MaskPostprocessResult:
    """[T, H, W] 확률맵 → 정제된 binary mask."""
    count, height, width = probabilities.shape
    total_pixels = height * width

    binary = probabilities >= THRESHOLD
    binary = _largest_components(binary)
    binary = _fill_holes(binary)
    binary = _close(binary)

    areas = binary.sum(axis=(1, 2)).astype(np.float32)
    area_ratios = areas / total_pixels

    # mask 내부 확률의 평균을 신뢰도로 본다.
    masked_sum = (probabilities * binary).sum(axis=(1, 2))
    confidences = np.divide(
        masked_sum, areas, out=np.zeros_like(masked_sum), where=areas > 0
    )

    failed = set(
        np.nonzero(
            (area_ratios < MIN_AREA_RATIO)
            | (area_ratios > MAX_AREA_RATIO)
            | (confidences < MIN_CONFIDENCE)
        )[0].tolist()
    )

    masks = binary.copy()
    for t in failed:
        masks[t] = False

    centroids = _centroids_of(masks)

    # centroid가 크게 튀는 프레임도 실패로 본다.
    jump_limit = MAX_CENTROID_JUMP_RATIO * max(height, width)
    for t in range(1, count):
        if t in failed or (t - 1) in failed:
            continue
        if np.isnan(centroids[t]).any() or np.isnan(centroids[t - 1]).any():
            continue
        if float(np.linalg.norm(centroids[t] - centroids[t - 1])) > jump_limit:
            failed.add(t)
            masks[t] = False
            centroids[t] = np.nan

    failed_list = sorted(failed)
    masks = _interpolate_failed(masks, failed_list)

    valid_indices = [t for t in range(count) if t not in failed]
    mean_confidence = (
        float(confidences[valid_indices].mean()) if valid_indices else 0.0
    )

    return MaskPostprocessResult(
        masks=masks,
        failed_frames=failed_list,
        mean_confidence=round(mean_confidence, 5),
        temporal_consistency=round(_temporal_consistency(masks), 5),
        centroids=centroids,
    )


def _interpolate_failed(masks: np.ndarray, failed: list[int]) -> np.ndarray:
    """실패 프레임은 가장 가까운 성공 프레임의 mask로 채운다."""
    if not failed:
        return masks

    count = masks.shape[0]
    failed_set = set(failed)
    result = masks.copy()

    for t in failed:
        prev_t = next((i for i in range(t - 1, -1, -1) if i not in failed_set), None)
        next_t = next((i for i in range(t + 1, count) if i not in failed_set), None)

        if prev_t is None and next_t is None:
            continue
        source = prev_t if prev_t is not None else next_t
        result[t] = masks[source]

    return result


def _temporal_consistency(masks: np.ndarray) -> float:
    """연속 프레임 mask의 평균 Dice. 1에 가까울수록 안정적이다."""
    if masks.shape[0] < 2:
        return 1.0

    a = masks[:-1]
    b = masks[1:]
    intersection = np.logical_and(a, b).sum(axis=(1, 2)).astype(np.float32)
    denom = a.sum(axis=(1, 2)) + b.sum(axis=(1, 2))

    valid = denom > 0
    if not valid.any():
        return 0.0

    return float((2.0 * intersection[valid] / denom[valid]).mean())
