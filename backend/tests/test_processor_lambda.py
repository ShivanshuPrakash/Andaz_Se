"""Tests for the S3-triggered asynchronous video processor Lambda handler."""

from pathlib import Path
from unittest.mock import patch

from app.config import Settings
from app.lambdas.processor_handler import parse_recipe_id_from_key, process_s3_event
from app.schemas import ProcessingStatus, Recipe, SourceVideoInfo
from app.services.repository import LocalJsonRepository
from app.services.storage import LocalStorageAdapter


def test_parse_recipe_id_from_key():
    assert parse_recipe_id_from_key("uploads/rec_abc123/video.mp4", "uploads/") == "rec_abc123"
    assert parse_recipe_id_from_key("frames/rec_abc123/f.jpg", "uploads/") is None
    assert parse_recipe_id_from_key("uploads/onlyfile.mp4", "uploads/") is None


def test_s3_event_prevents_duplicate_processing(tmp_path: Path):
    settings = Settings(
        app_env="test",
        storage_backend="local",
        repository_backend="local",
        local_data_dir=str(tmp_path),
        aws_s3_bucket="andaaz-test-bucket",
    )
    storage = LocalStorageAdapter(settings)
    repo = LocalJsonRepository(settings)

    recipe_id = "rec_lambda1"
    object_key = f"uploads/{recipe_id}/clip.mp4"
    storage.put_bytes(object_key, b"fakevideo", "video/mp4")
    repo.save_recipe(
        Recipe(
            recipe_id=recipe_id,
            title="Test Curry",
            source_video=SourceVideoInfo(
                object_key=object_key,
                original_filename="clip.mp4",
                content_type="video/mp4",
            ),
            processing_status=ProcessingStatus.QUEUED,
        )
    )

    s3_event = {
        "Records": [
            {
                "eventName": "ObjectCreated:Put",
                "eventTime": "2026-12-19T08:00:00Z",
                "s3": {
                    "bucket": {"name": "andaaz-test-bucket"},
                    "object": {"key": object_key, "eTag": "abc123etag"},
                },
            }
        ]
    }

    with patch("app.lambdas.processor_handler.run_recipe_processing_pipeline") as mock_pipe:
        first = process_s3_event(s3_event, settings=settings, storage=storage, repository=repo)
        second = process_s3_event(s3_event, settings=settings, storage=storage, repository=repo)

    assert first["processed"] == [recipe_id]
    assert mock_pipe.call_count == 1
    assert any("duplicate_or_in_progress" in s for s in second["skipped"])


def test_s3_event_ignores_wrong_bucket(tmp_path: Path):
    settings = Settings(
        app_env="test",
        storage_backend="local",
        repository_backend="local",
        local_data_dir=str(tmp_path),
        aws_s3_bucket="expected-bucket",
    )
    storage = LocalStorageAdapter(settings)
    repo = LocalJsonRepository(settings)

    s3_event = {
        "Records": [
            {
                "eventName": "ObjectCreated:Put",
                "s3": {
                    "bucket": {"name": "other-bucket"},
                    "object": {"key": "uploads/rec_1/video.mp4", "eTag": "xyz"},
                },
            }
        ]
    }
    res = process_s3_event(s3_event, settings=settings, storage=storage, repository=repo)
    assert res["processed"] == []
    assert any("wrong_bucket" in s for s in res["skipped"])
