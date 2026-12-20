"""Tests for optional Amazon Transcribe evidence."""

from pathlib import Path
from unittest.mock import MagicMock

from app.config import Settings
from app.services.transcribe_service import (
    _build_job_name,
    parse_transcript_json,
    transcribe_audio,
)


def test_parse_transcript_json_groups_timestamped_phrases():
    raw_json = """{
      "results": {
        "items": [
          {"type": "pronunciation", "start_time": "12.4", "alternatives": [{"content": "thoda"}]},
          {"type": "pronunciation", "start_time": "12.8", "alternatives": [{"content": "sa"}]},
          {"type": "pronunciation", "start_time": "13.1", "alternatives": [{"content": "namak"}]},
          {"type": "punctuation", "alternatives": [{"content": "."}]},
          {"type": "pronunciation", "start_time": "14.0", "alternatives": [{"content": "daal"}]},
          {"type": "pronunciation", "start_time": "14.4", "alternatives": [{"content": "do"}]},
          {"type": "punctuation", "alternatives": [{"content": "."}]}
        ]
      }
    }"""

    assert parse_transcript_json(raw_json) == (
        "[12.4s] thoda sa namak.\n"
        "[14.0s] daal do."
    )


def test_transcribe_job_name_is_unique_per_call(monkeypatch):
    timestamps = iter([1_700_000_000_000_000_000, 1_700_000_000_000_000_001])
    monkeypatch.setattr(
        "app.services.transcribe_service.time.time_ns",
        lambda: next(timestamps),
    )

    first = _build_job_name("rec_test")
    second = _build_job_name("rec_test")

    assert first.startswith("andaaz-rec_test-")
    assert second.startswith("andaaz-rec_test-")
    assert first != second


def test_transcribe_audio_failure_returns_none(tmp_path: Path, monkeypatch):
    settings = Settings(
        app_env="test",
        storage_backend="s3",
        aws_s3_bucket="test-bucket",
        use_transcribe=True,
    )
    audio_path = tmp_path / "audio.mp3"
    audio_path.write_bytes(b"fake-mp3")
    storage = MagicMock()

    def raise_client_error(*args, **kwargs):
        raise RuntimeError("mock AWS failure")

    import app.services.transcribe_service as transcribe_module

    monkeypatch.setattr(transcribe_module.boto3, "client", raise_client_error)

    assert transcribe_audio(
        audio_path=audio_path,
        recipe_id="rec_test",
        language_hint="Hinglish",
        settings=settings,
        storage=storage,
    ) is None
