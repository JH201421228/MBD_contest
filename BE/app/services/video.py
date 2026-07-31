"""영상 metadata 추출. ffprobe/ffmpeg CLI를 사용한다."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from fractions import Fraction
from typing import Optional

from app.core.config import FFMPEG_BIN, FFPROBE_BIN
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


def probe(path: str) -> VideoMetadata:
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
            f"{FFPROBE_BIN} not found. ffmpeg must be installed in the runtime image."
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


def extract_poster(source_path: str, destination_path: str, at_seconds: float = 0.0) -> None:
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
        "-q:v",
        "3",
        destination_path,
    ]

    try:
        completed = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except FileNotFoundError:
        raise MediaProbeError(
            f"{FFMPEG_BIN} not found. ffmpeg must be installed in the runtime image."
        )
    except subprocess.TimeoutExpired:
        raise MediaProbeError("ffmpeg timed out while extracting the poster frame.")

    if completed.returncode != 0:
        raise MediaProbeError(f"ffmpeg failed: {completed.stderr.strip()[:500]}")
