"""Integration test for FFmpeg video probing and frame extraction using a real synthetic video."""

import subprocess
from pathlib import Path

import pytest

from app.config import Settings
from app.services.video_processor import (
    compute_sample_timestamps,
    is_ffmpeg_available,
    process_video_file,
)


def test_compute_sample_timestamps_bounds():
    ts = compute_sample_timestamps(60.0, max_frames=12)
    assert len(ts) == 8
    assert ts[0] >= 0.0
    assert ts[-1] <= 60.0
    assert ts == sorted(ts)


def test_ffmpeg_extracts_real_frames(tmp_path: Path):
    settings = Settings(app_env="test")
    if not is_ffmpeg_available(settings):
        pytest.skip("FFmpeg not available in this environment")

    video_path = tmp_path / "sample.mp4"
    # Generate a tiny 4-second synthetic test MP4 with no external assets
    subprocess.run(
        [
            settings.ffmpeg_bin,
            "-y",
            "-f", "lavfi",
            "-i", "testsrc=duration=4:size=320x240:rate=10",
            "-pix_fmt", "yuv420p",
            str(video_path),
        ],
        capture_output=True,
        check=True,
        timeout=30,
    )

    assets = process_video_file(video_path, tmp_path / "out", settings)
    assert assets.metadata.duration_seconds is not None
    assert assets.metadata.duration_seconds >= 3.5
    assert assets.metadata.width == 320
    assert assets.metadata.height == 240
    assert assets.metadata.has_audio is False
    assert len(assets.frames) >= 3
    for frame in assets.frames:
        assert frame.path.is_file()
        assert frame.path.stat().st_size > 0
        assert frame.timestamp_sec >= 0.0
