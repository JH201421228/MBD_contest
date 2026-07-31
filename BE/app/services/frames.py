"""프레임 로딩.

MEDIA_PROBE=ffprobe 이면 ffmpeg로 rawvideo를 뽑아 numpy로 읽고,
MEDIA_PROBE=mock 이면 파일 해시에서 결정적으로 합성 프레임을 만든다.

이미지 라이브러리(PIL/OpenCV) 의존을 피하려고 ffmpeg에서 gray rawvideo를
직접 받아 numpy로 reshape 한다.
"""

from __future__ import annotations

import hashlib
import math
import struct
import subprocess
import zlib
from dataclasses import dataclass

import numpy as np

from app.core.config import FFMPEG_BIN, MEDIA_PROBE
from app.core.logging import get_logger
from app.services.video import VideoMetadata

logger = get_logger(__name__)

# 파이프라인 내부 처리 해상도. 원본이 커도 여기로 리사이즈해 다룬다.
#
# 128px면 LV 면적·sector 지표를 내는 데 충분하고, mask 후처리의
# label propagation 비용이 해상도의 제곱에 비례하므로 256보다 8배 빠르다.
WORK_SIZE = 128

# 한 번에 처리할 최대 프레임 수. 정량화에는 몇 개 심장주기면 충분하다.
MAX_FRAMES = 160


class FrameLoadError(Exception):
    pass


@dataclass
class FrameSequence:
    """[T, H, W] uint8 grayscale 프레임 묶음."""

    frames: np.ndarray
    fps: float
    source_width: int
    source_height: int

    @property
    def count(self) -> int:
        return int(self.frames.shape[0])


def _ffmpeg_frames(path: str, size: int, max_frames: int) -> np.ndarray:
    cmd = [
        FFMPEG_BIN,
        "-v",
        "error",
        "-i",
        path,
        "-vf",
        f"scale={size}:{size}",
        "-frames:v",
        str(max_frames),
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "-",
    ]

    try:
        completed = subprocess.run(cmd, capture_output=True, timeout=300)
    except FileNotFoundError:
        raise FrameLoadError(
            f"{FFMPEG_BIN} not found. Install ffmpeg or set MEDIA_PROBE=mock."
        )
    except subprocess.TimeoutExpired:
        raise FrameLoadError("ffmpeg timed out while extracting frames.")

    if completed.returncode != 0:
        raise FrameLoadError(
            f"ffmpeg failed: {completed.stderr.decode('utf-8', 'replace')[:500]}"
        )

    buffer = np.frombuffer(completed.stdout, dtype=np.uint8)
    frame_pixels = size * size
    usable = (buffer.size // frame_pixels) * frame_pixels
    if usable == 0:
        raise FrameLoadError("ffmpeg returned no frames.")

    return buffer[:usable].reshape(-1, size, size)


def _mock_frames(path: str, size: int, count: int) -> np.ndarray:
    """박동하는 좌심실처럼 보이는 합성 프레임.

    실제 초음파는 아니지만 area curve가 주기적으로 변해서 ED/ES 검출과
    정량화 파이프라인을 결정적으로 검증할 수 있다.
    """
    with open(path, "rb") as fh:
        digest = hashlib.sha256(fh.read(65536)).digest()
    seed = int.from_bytes(digest[:4], "big")
    rng = np.random.default_rng(seed)

    # 한 심장주기 길이와 국소 벽운동 저하 여부를 파일마다 다르게 만든다.
    cycle = 18 + seed % 12
    hypo_strength = ((seed >> 8) % 100) / 100.0

    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    apex_y, apex_x = size * 0.08, size / 2
    center_y, center_x = size * 0.5, size / 2

    sector_radius = size * 0.86
    sector_half_angle = math.radians(37)
    dy_s, dx_s = yy - apex_y, xx - apex_x
    radius_s = np.hypot(dx_s, dy_s)
    with np.errstate(invalid="ignore"):
        angle_s = np.abs(np.arctan2(dx_s, np.maximum(dy_s, 1e-6)))
    sector_mask = (dy_s > 0) & (radius_s < sector_radius) & (angle_s < sector_half_angle)

    frames = np.zeros((count, size, size), dtype=np.uint8)

    for t in range(count):
        phase = 2 * math.pi * (t % cycle) / cycle
        # 수축기에 작아지는 좌심실 (0.68 ~ 1.0 배)
        scale = 0.84 + 0.16 * math.cos(phase)

        ry = size * 0.26 * scale
        rx = size * 0.155 * scale

        ny = (yy - center_y) / ry
        nx = (xx - center_x) / rx

        # 중격(왼쪽)만 덜 수축하게 만들어 hypokinetic 후보가 잡히도록 한다.
        septal = xx < center_x
        septal_scale = 1.0 + hypo_strength * 0.22 * (1.0 - math.cos(phase)) / 2.0
        nx = np.where(septal, nx / septal_scale, nx)

        cavity = (ny**2 + nx**2) < 1.0

        # 배경: 감쇠 + speckle
        falloff = np.clip(1.0 - (radius_s / sector_radius) ** 1.5, 0, 1)
        speckle = rng.random((size, size)).astype(np.float32) * 0.4
        image = (falloff * 0.55 + speckle) * sector_mask

        # 심근은 밝고 cavity는 어둡다
        image = np.where(cavity, image * 0.12, image)
        frames[t] = np.clip(image * 255, 0, 255).astype(np.uint8)

    return frames


def load_frames(
    local_path: str,
    meta: VideoMetadata | None = None,
    *,
    size: int = WORK_SIZE,
    max_frames: int = MAX_FRAMES,
) -> FrameSequence:
    if MEDIA_PROBE == "mock":
        count = min(max_frames, (meta.frame_count if meta else None) or 120)
        frames = _mock_frames(local_path, size, max(count, 32))
    else:
        frames = _ffmpeg_frames(local_path, size, max_frames)

    fps = float(meta.fps) if meta and meta.fps else 30.0
    return FrameSequence(
        frames=frames,
        fps=fps,
        source_width=(meta.width if meta else size) or size,
        source_height=(meta.height if meta else size) or size,
    )


# ------------------------------------------------------------------ PNG 출력


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def encode_png_rgb(rgb: np.ndarray) -> bytes:
    """[H, W, 3] uint8 → PNG bytes. Pillow 없이 직접 인코딩한다."""
    height, width, _ = rgb.shape
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter type 0
        raw.extend(rgb[y].tobytes())

    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + _png_chunk(b"IEND", b"")
    )


def gray_to_png(frame: np.ndarray) -> bytes:
    rgb = np.repeat(frame[:, :, None], 3, axis=2)
    return encode_png_rgb(rgb)


def overlay_to_png(frame: np.ndarray, mask: np.ndarray, alpha: float = 0.45) -> bytes:
    """LV mask를 청록색으로 얹은 overlay 이미지."""
    rgb = np.repeat(frame[:, :, None], 3, axis=2).astype(np.float32)
    tint = np.array([15, 190, 175], dtype=np.float32)

    binary = mask > 0.5
    rgb[binary] = rgb[binary] * (1 - alpha) + tint * alpha

    # 경계선을 진하게 그려 mask 윤곽을 눈에 띄게 한다.
    edge = binary ^ _erode(binary)
    rgb[edge] = np.array([255, 235, 59], dtype=np.float32)

    return encode_png_rgb(np.clip(rgb, 0, 255).astype(np.uint8))


def _erode(binary: np.ndarray) -> np.ndarray:
    padded = np.pad(binary, 1, mode="constant", constant_values=False)
    result = binary.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            shifted = padded[1 + dy : 1 + dy + binary.shape[0], 1 + dx : 1 + dx + binary.shape[1]]
            result &= shifted
    return result
