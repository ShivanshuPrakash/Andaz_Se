"""FFmpeg-based video inspection, representative frame sampling, and audio extraction."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from app.config import Settings

logger = logging.getLogger(__name__)


class VideoProcessingError(RuntimeError):
    """Raised when FFmpeg/FFprobe fails to process an uploaded video."""


@dataclass
class ExtractedFrame:
    index: int
    timestamp_sec: float
    path: Path
    filename: str
    content_type: str = "image/jpeg"


@dataclass
class VideoMetadata:
    duration_seconds: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    has_audio: bool = False
    format_name: Optional[str] = None


@dataclass
class ProcessedVideoAssets:
    metadata: VideoMetadata
    frames: list[ExtractedFrame] = field(default_factory=list)
    audio_path: Optional[Path] = None
    audio_mime_type: Optional[str] = None


def is_ffmpeg_available(settings: Settings) -> bool:
    return shutil.which(settings.ffmpeg_bin) is not None and shutil.which(settings.ffprobe_bin) is not None


def probe_video(video_path: Path, settings: Settings) -> VideoMetadata:
    """Inspect a video file using ffprobe."""
    if not video_path.is_file():
        raise VideoProcessingError(f"Video file not found: {video_path}")

    cmd = [
        settings.ffprobe_bin,
        "-v", "error",
        "-show_format",
        "-show_streams",
        "-of", "json",
        str(video_path),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=True)
    except FileNotFoundError as exc:
        raise VideoProcessingError("ffprobe is not installed or not on PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise VideoProcessingError("Timed out while inspecting video metadata.") from exc
    except subprocess.CalledProcessError as exc:
        stderr = (exc.stderr or "").strip()
        raise VideoProcessingError(f"Unable to read video metadata: {stderr[:300]}") from exc

    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise VideoProcessingError("ffprobe returned invalid JSON output.") from exc

    streams = data.get("streams", [])
    fmt = data.get("format", {})

    duration: Optional[float] = None
    if fmt.get("duration") is not None:
        try:
            duration = max(0.0, float(fmt["duration"]))
        except (TypeError, ValueError):
            duration = None

    width: Optional[int] = None
    height: Optional[int] = None
    has_audio = False
    for stream in streams:
        codec_type = stream.get("codec_type")
        if codec_type == "video" and width is None:
            width = stream.get("width")
            height = stream.get("height")
            if duration is None and stream.get("duration") is not None:
                try:
                    duration = max(0.0, float(stream["duration"]))
                except (TypeError, ValueError):
                    pass
        elif codec_type == "audio":
            has_audio = True

    return VideoMetadata(
        duration_seconds=duration,
        width=width,
        height=height,
        has_audio=has_audio,
        format_name=fmt.get("format_name"),
    )


def compute_sample_timestamps(duration_seconds: Optional[float], max_frames: int) -> list[float]:
    """Compute evenly distributed representative timestamps while avoiding blank edges."""
    if not duration_seconds or duration_seconds <= 0.5:
        return [0.0]

    if duration_seconds <= 3.0:
        count = min(max_frames, 3)
        step = duration_seconds / (count + 1)
        return [round(step * (i + 1), 2) for i in range(count)]

    # Dynamic sampling: ~1 frame every 8–10 seconds for short clips, capped at max_frames
    if duration_seconds <= 20:
        target = min(max_frames, 5)
    elif duration_seconds <= 60:
        target = min(max_frames, 8)
    elif duration_seconds <= 180:
        target = min(max_frames, 10)
    else:
        target = max_frames

    start_margin = min(1.0, duration_seconds * 0.04)
    end_margin = min(1.0, duration_seconds * 0.04)
    usable_start = start_margin
    usable_end = max(usable_start + 0.5, duration_seconds - end_margin)
    if target <= 1:
        return [round((usable_start + usable_end) / 2.0, 2)]

    interval = (usable_end - usable_start) / (target - 1)
    return [round(usable_start + i * interval, 2) for i in range(target)]


def extract_frames(
    video_path: Path,
    output_dir: Path,
    timestamps: list[float],
    settings: Settings,
    max_width: int = 960,
) -> list[ExtractedFrame]:
    """Extract JPEG frames at exact target timestamps using FFmpeg."""
    output_dir.mkdir(parents=True, exist_ok=True)
    frames: list[ExtractedFrame] = []

    for idx, ts in enumerate(timestamps):
        filename = f"frame_{idx:02d}_{int(ts * 1000):06d}ms.jpg"
        out_path = output_dir / filename
        cmd = [
            settings.ffmpeg_bin,
            "-y",
            "-ss", f"{ts:.2f}",
            "-i", str(video_path),
            "-frames:v", "1",
            "-vf", f"scale='min({max_width},iw)':-2",
            "-q:v", "4",
            str(out_path),
        ]
        try:
            subprocess.run(cmd, capture_output=True, text=True, timeout=45, check=True)
        except FileNotFoundError as exc:
            raise VideoProcessingError("ffmpeg is not installed or not on PATH.") from exc
        except subprocess.TimeoutExpired:
            logger.warning("Timed out extracting frame %d at %.2fs", idx, ts)
            continue
        except subprocess.CalledProcessError as exc:
            logger.warning("Failed extracting frame %d at %.2fs: %s", idx, ts, (exc.stderr or "")[:200])
            continue

        if out_path.is_file() and out_path.stat().st_size > 0:
            frames.append(ExtractedFrame(index=len(frames), timestamp_sec=ts, path=out_path, filename=filename))

    if not frames:
        raise VideoProcessingError("FFmpeg could not extract any usable frames from the video.")
    return frames


def extract_audio_track(
    video_path: Path,
    output_dir: Path,
    settings: Settings,
    max_duration_sec: int = 420,
) -> Optional[Path]:
    """Extract a lightweight mono MP3 audio track for Gemini transcription/evidence extraction."""
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / "audio_track.mp3"
    cmd = [
        settings.ffmpeg_bin,
        "-y",
        "-i", str(video_path),
        "-t", str(max_duration_sec),
        "-vn",
        "-ac", "1",
        "-ar", "16000",
        "-b:a", "48k",
        str(out_path),
    ]
    try:
        subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=True)
    except Exception as exc:
        logger.warning("Audio extraction skipped due to error: %s", exc)
        return None

    if out_path.is_file() and out_path.stat().st_size > 128:
        # Keep inline payload sensible (< 14 MB for direct part upload)
        if out_path.stat().st_size <= 14 * 1024 * 1024:
            return out_path
        logger.warning("Extracted audio exceeded inline size limit (%d bytes); skipping inline attach.", out_path.stat().st_size)
    return None


def process_video_file(video_path: Path, work_dir: Path, settings: Settings) -> ProcessedVideoAssets:
    """Run full FFmpeg pipeline: probe -> sample timestamps -> extract frames -> extract audio."""
    metadata = probe_video(video_path, settings)
    timestamps = compute_sample_timestamps(metadata.duration_seconds, settings.max_frame_samples)
    frames = extract_frames(video_path, work_dir / "frames", timestamps, settings)
    audio_path: Optional[Path] = None
    audio_mime: Optional[str] = None
    if metadata.has_audio:
        audio_path = extract_audio_track(video_path, work_dir / "audio", settings)
        if audio_path is not None:
            audio_mime = "audio/mpeg"
    return ProcessedVideoAssets(
        metadata=metadata,
        frames=frames,
        audio_path=audio_path,
        audio_mime_type=audio_mime,
    )
