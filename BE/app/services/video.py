"""영상 metadata 추출 및 poster 생성.

MEDIA_PROBE=ffprobe 이면 실제 ffmpeg/ffprobe를 사용하고,
MEDIA_PROBE=mock 이면 ffmpeg 없이 그럴듯한 고정 metadata를 만들어낸다.
로컬에서 ffmpeg 설치 없이 전체 흐름을 확인하기 위한 것이다.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import struct
import subprocess
import zlib
from dataclasses import dataclass
from fractions import Fraction
from typing import Optional

from app.core.config import FFMPEG_BIN, FFPROBE_BIN, MEDIA_PROBE
from app.core.logging import get_logger

logger = get_logger(__name__)


class MediaProbeError(Exception):
    pass


@dataclass
class VideoMetadata:
    codec: Optional[str]
    container_format: Optional[str]
    duration_ms: Optional[int]
    fps: Optional[float]
    width: Optional[int]
    height: Optional[int]
    frame_count: Optional[int]
    raw: dict


def _parse_fps(rate: str | None) -> Optional[float]:
    """ffprobe의 '30000/1001' 같은 유리수 표기를 float으로 바꾼다."""
    if not rate:
        return None
    try:
        value = float(Fraction(rate))
    except (ValueError, ZeroDivisionError):
        return None
    return value if value > 0 else None


def _probe_ffprobe(path: str) -> VideoMetadata:
    cmd = [
        FFPROBE_BIN,
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        path,
    ]

    try:
        completed = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except FileNotFoundError:
        raise MediaProbeError(
            f"{FFPROBE_BIN} not found. Install ffmpeg or set MEDIA_PROBE=mock."
        )
    except subprocess.TimeoutExpired:
        raise MediaProbeError("ffprobe timed out.")

    if completed.returncode != 0:
        raise MediaProbeError(f"ffprobe failed: {completed.stderr.strip()[:500]}")

    try:
        data = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise MediaProbeError(f"Could not parse the ffprobe output: {exc}")

    streams = data.get("streams", [])
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video_stream is None:
        raise MediaProbeError("The file contains no video stream.")

    fmt = data.get("format", {})
    duration_s = fmt.get("duration") or video_stream.get("duration")
    duration_ms = int(float(duration_s) * 1000) if duration_s else None

    fps = _parse_fps(video_stream.get("avg_frame_rate")) or _parse_fps(
        video_stream.get("r_frame_rate")
    )

    frame_count = video_stream.get("nb_frames")
    frame_count = int(frame_count) if frame_count and str(frame_count).isdigit() else None
    if frame_count is None and fps and duration_ms:
        # nb_frames가 없는 컨테이너가 있어 duration×fps로 추정한다.
        frame_count = int(round(fps * duration_ms / 1000))

    return VideoMetadata(
        codec=video_stream.get("codec_name"),
        container_format=fmt.get("format_name"),
        duration_ms=duration_ms,
        fps=fps,
        width=video_stream.get("width"),
        height=video_stream.get("height"),
        frame_count=frame_count,
        raw={"format": fmt, "video_stream": video_stream},
    )


def _probe_mock(path: str) -> VideoMetadata:
    """ffmpeg 없이 결정적인 metadata를 만들어낸다.

    파일 내용 해시로 값을 흔들어서, 서로 다른 파일이 같은 값을 갖지 않게 한다.
    실제 디코딩을 하지 않으므로 품질 검사 단계에서는 쓸 수 없다.
    """
    size = os.path.getsize(path)
    with open(path, "rb") as fh:
        digest = hashlib.sha256(fh.read(65536)).digest()

    seed = int.from_bytes(digest[:4], "big")

    fps = [25.0, 30.0, 50.0, 60.0][seed % 4]
    width, height = [(640, 480), (720, 576), (800, 600), (1024, 768)][(seed >> 2) % 4]
    frame_count = 96 + (seed >> 4) % 240
    duration_ms = int(round(frame_count / fps * 1000))

    return VideoMetadata(
        codec="h264",
        container_format="mov,mp4,m4a,3gp,3g2,mj2",
        duration_ms=duration_ms,
        fps=fps,
        width=width,
        height=height,
        frame_count=frame_count,
        raw={
            "mock": True,
            "note": "Generated without ffmpeg (MEDIA_PROBE=mock).",
            "source_size_bytes": size,
        },
    )


def probe(path: str) -> VideoMetadata:
    if MEDIA_PROBE == "mock":
        return _probe_mock(path)
    return _probe_ffprobe(path)


# ------------------------------------------------------------------ poster


def _png_bytes(width: int, height: int, pixels: bytes) -> bytes:
    """의존성 없이 RGB PNG를 인코딩한다 (Pillow 미사용)."""

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)  # filter type 0
        raw.extend(pixels[y * stride : (y + 1) * stride])

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + chunk(b"IEND", b"")
    )


def _mock_poster(width: int = 320, height: int = 240) -> bytes:
    """초음파 sector처럼 보이는 부채꼴 이미지를 그린다."""
    pixels = bytearray(width * height * 3)
    apex_x, apex_y = width / 2, height * 0.08
    max_radius = height * 0.86
    half_angle = math.radians(37)

    for y in range(height):
        for x in range(width):
            dx, dy = x - apex_x, y - apex_y
            radius = math.hypot(dx, dy)
            inside = False
            if dy > 0 and radius < max_radius:
                inside = abs(math.atan2(dx, dy)) < half_angle

            if inside:
                # 반경에 따라 감쇠하는 speckle 느낌
                falloff = 1.0 - (radius / max_radius) ** 1.5
                noise = ((x * 7 + y * 13) % 23) / 23.0 * 0.35
                value = int(max(0.0, min(1.0, falloff * 0.75 + noise)) * 235)
            else:
                value = 8

            offset = (y * width + x) * 3
            pixels[offset] = value
            pixels[offset + 1] = value
            pixels[offset + 2] = value

    return _png_bytes(width, height, bytes(pixels))


def extract_poster(source_path: str, destination_path: str, at_seconds: float = 0.0) -> None:
    if MEDIA_PROBE == "mock":
        with open(destination_path, "wb") as fh:
            fh.write(_mock_poster())
        return

    cmd = [
        FFMPEG_BIN,
        "-y",
        "-v",
        "error",
        "-ss",
        str(at_seconds),
        "-i",
        source_path,
        "-frames:v",
        "1",
        destination_path,
    ]

    try:
        completed = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except FileNotFoundError:
        raise MediaProbeError(
            f"{FFMPEG_BIN} not found. Install ffmpeg or set MEDIA_PROBE=mock."
        )
    except subprocess.TimeoutExpired:
        raise MediaProbeError("ffmpeg timed out while extracting the poster frame.")

    if completed.returncode != 0:
        raise MediaProbeError(f"ffmpeg failed: {completed.stderr.strip()[:500]}")


def poster_content_type() -> str:
    return "image/png" if MEDIA_PROBE == "mock" else "image/jpeg"
