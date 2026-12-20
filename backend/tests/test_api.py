"""End-to-end API tests covering uploads, recipe lifecycle, retry, and cooking assistant."""

from __future__ import annotations

import base64
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import _repo_cache, _storage_cache, create_app, get_gemini, get_repository, get_storage
from app.sample_data import build_sample_recipe
from app.schemas import ConfidenceLevel, CookingVisualAnalysis, ProcessingStatus
from app.services.repository import LocalJsonRepository
from app.services.storage import LocalStorageAdapter


@pytest.fixture()
def test_client(tmp_path: Path):
    _storage_cache.clear()
    _repo_cache.clear()
    settings = Settings(
        app_env="test",
        storage_backend="local",
        repository_backend="local",
        local_data_dir=str(tmp_path),
        enable_sample_recipe=False,
        gemini_api_key="",
        max_upload_size_mb=5,
    )
    storage = LocalStorageAdapter(settings)
    repo = LocalJsonRepository(settings)
    fake_gemini = MagicMock()

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_repository] = lambda: repo
    app.dependency_overrides[get_gemini] = lambda: fake_gemini

    client = TestClient(app)
    yield client, storage, repo, fake_gemini
    app.dependency_overrides.clear()


def test_health_endpoint(test_client):
    client, *_ = test_client
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["storage_backend"] == "local"
    assert body["repository_backend"] == "local"


def test_presign_rejects_invalid_extension_and_oversize(test_client):
    client, *_ = test_client
    bad_ext = client.post(
        "/api/upload/presign",
        json={"filename": "notes.txt", "content_type": "text/plain", "size_bytes": 100},
    )
    assert bad_ext.status_code == 400

    too_big = client.post(
        "/api/upload/presign",
        json={"filename": "huge.mp4", "content_type": "video/mp4", "size_bytes": 10 * 1024 * 1024},
    )
    assert too_big.status_code == 413


def test_full_upload_create_status_retry_lifecycle(test_client):
    client, storage, repo, _ = test_client

    presign = client.post(
        "/api/upload/presign",
        json={"filename": "dal.mp4", "content_type": "video/mp4", "size_bytes": 16},
    )
    assert presign.status_code == 200
    meta = presign.json()
    recipe_id = meta["recipe_id"]
    object_key = meta["object_key"]

    # Creating recipe before upload must fail
    missing_upload = client.post(
        "/api/recipes",
        json={
            "recipe_id": recipe_id,
            "object_key": object_key,
            "original_filename": "dal.mp4",
            "content_type": "video/mp4",
            "size_bytes": 16,
        },
    )
    assert missing_upload.status_code == 400

    # Reject mismatched/traversal object key
    bad_key = client.post(
        "/api/recipes",
        json={
            "recipe_id": recipe_id,
            "object_key": f"uploads/other_id/dal.mp4",
            "original_filename": "dal.mp4",
        },
    )
    assert bad_key.status_code == 400

    # Upload bytes via local presigned URL
    put_resp = client.put(
        f"/api/upload/local/{object_key}",
        content=b"0123456789abcdef",
        headers={"Content-Type": "video/mp4"},
    )
    assert put_resp.status_code == 200
    assert storage.object_exists(object_key)

    # Create recipe job
    created = client.post(
        "/api/recipes",
        json={
            "recipe_id": recipe_id,
            "object_key": object_key,
            "original_filename": "dal.mp4",
            "title_hint": "Mom's Dal",
            "language_hint": "Hinglish",
            "servings_hint": 4,
        },
    )
    assert created.status_code == 202
    assert created.json()["processing_status"] == "queued"

    # Simulate failure and test retry
    repo.update_status(recipe_id, ProcessingStatus.FAILED, error_message="Temp error")
    status_resp = client.get(f"/api/recipes/{recipe_id}/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["can_retry"] is True

    retry_resp = client.post(f"/api/recipes/{recipe_id}/retry")
    assert retry_resp.status_code == 200
    assert retry_resp.json()["processing_status"] == "queued"


def test_cooking_check_and_unclear_image_and_feedback(test_client):
    client, _, repo, fake_gemini = test_client
    sample = build_sample_recipe()
    repo.save_recipe(sample)

    fake_gemini.analyze_live_cooking_frame.return_value = CookingVisualAnalysis(
        cooking_area_visible=False,
        stage_can_be_assessed=False,
        detected_observations=[],
        assessment="uncertain",
        recommended_next_action="Point the camera closer to the pan.",
        confidence=ConfidenceLevel.LOW,
        needs_another_image=True,
        camera_adjustment_hint="Reduce glare and center the pot.",
    )

    dummy_img = base64.b64encode(b"\xff\xd8\xff\xe0" + b"0" * 64).decode("ascii")
    resp = client.post(
        "/api/cooking/check",
        json={
            "recipe_id": sample.recipe_id,
            "step_number": 2,
            "image_base64": f"data:image/jpeg;base64,{dummy_img}",
            "image_mime_type": "image/jpeg",
            "current_state": "in_progress",
            "consecutive_ready_count": 1,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["analysis"]["cooking_area_visible"] is False
    assert data["consecutive_ready_count"] == 0
    assert data["suggested_state"] == "in_progress"
    assert data["requires_user_confirmation"] is True

    # Manual recovery feedback works cleanly via rule-based guide when Gemini key isn't configured
    fb = client.post(
        "/api/cooking/feedback",
        json={
            "recipe_id": sample.recipe_id,
            "step_number": 3,
            "manual_description": "My onions are browning too fast and sticking",
        },
    )
    assert fb.status_code == 200
    fb_data = fb.json()
    assert fb_data["source"] == "rule_based_guide"
    assert len(fb_data["suggested_actions"]) >= 1


def test_cooking_speech_endpoint_returns_audio(test_client, monkeypatch):
    client, *_ = test_client

    class FakeTranslateResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [[["Namaste, aaj hum dal banayenge.", "Namaste, today we will make dal.", None]]]

    class FakeAudioResponse:
        headers = {"Content-Type": "audio/mpeg"}
        content = b"fake-mp3"

        def raise_for_status(self):
            return None

    import app.main as main_module

    responses = iter([FakeTranslateResponse(), FakeAudioResponse()])
    monkeypatch.setattr(
        main_module.requests,
        "get",
        lambda *args, **kwargs: next(responses),
    )
    resp = client.post(
        "/api/cooking/speak",
        json={"text": "Namaste, aaj hum dal banayenge.", "language": "hi-IN"},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("audio/mpeg")
    assert resp.content == b"fake-mp3"
