"""FastAPI application for Andaaz Se."""

from __future__ import annotations

import base64
import binascii
import json
import logging
import textwrap
import threading
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional
from urllib.parse import unquote

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.responses import Response
import requests

from app.config import Settings, get_settings
from app.sample_data import SAMPLE_RECIPE_ID, build_sample_recipe
from app.schemas import (
    CookingCheckRequest,
    CookingCheckResponse,
    CookingFeedbackRequest,
    CookingFeedbackResponse,
    CreateRecipeRequest,
    HealthResponse,
    PresignUploadRequest,
    PresignUploadResponse,
    ProcessingStatus,
    Recipe,
    RecipeListItem,
    SourceVideoInfo,
    SpeechRequest,
    StatusResponse,
    utc_now_iso,
)
from app.services.cooking_assistant import evaluate_cooking_state, match_rule_based_recovery
from app.services.gemini_service import GeminiService, GeminiServiceError
from app.services.pipeline import run_recipe_processing_pipeline
from app.services.repository import RecipeRepository, build_repository
from app.services.storage import (
    LocalStorageAdapter,
    StorageAdapter,
    build_storage,
    guess_media_type,
    sanitize_filename,
    validate_object_key,
)
from app.services.video_processor import is_ffmpeg_available

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


# ---- Lightweight in-memory rate limiter for abuse protection ----
class SlidingWindowRateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit_per_minute: int) -> bool:
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            dq = self._hits[key]
            while dq and dq[0] < cutoff:
                dq.popleft()
            if len(dq) >= limit_per_minute:
                return False
            dq.append(now)
            return True


_rate_limiter = SlidingWindowRateLimiter()
_storage_cache: dict[str, StorageAdapter] = {}
_repo_cache: dict[str, RecipeRepository] = {}


def get_storage(settings: Settings = Depends(get_settings)) -> StorageAdapter:
    key = f"{settings.storage_backend}:{settings.local_data_dir}:{settings.aws_s3_bucket}"
    if key not in _storage_cache:
        _storage_cache[key] = build_storage(settings)
    return _storage_cache[key]


def get_repository(settings: Settings = Depends(get_settings)) -> RecipeRepository:
    key = f"{settings.repository_backend}:{settings.local_data_dir}:{settings.aws_dynamodb_table}"
    if key not in _repo_cache:
        _repo_cache[key] = build_repository(settings)
    return _repo_cache[key]


def get_gemini(settings: Settings = Depends(get_settings)) -> GeminiService:
    return GeminiService(settings)


def _check_rate_limit(request: Request, settings: Settings, bucket: str) -> None:
    if settings.app_env == "test":
        return
    client_ip = request.client.host if request.client else "unknown"
    if not _rate_limiter.allow(f"{bucket}:{client_ip}", settings.rate_limit_per_minute):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait a moment and try again.",
        )


def _hydrate_recipe_urls(recipe: Recipe, storage: StorageAdapter) -> Recipe:
    """Attach short-lived presigned GET URLs (or local media URLs) without mutating stored keys."""
    clone = recipe.model_copy(deep=True)
    if clone.cover_frame_key:
        clone.cover_frame_url = storage.get_presigned_read_url(clone.cover_frame_key)
    for step in clone.steps:
        if step.frame_key:
            step.frame_url = storage.get_presigned_read_url(step.frame_key)
    for ingredient in clone.ingredients:
        if ingredient.action_frame_key:
            ingredient.action_frame_url = storage.get_presigned_read_url(ingredient.action_frame_key)
        for action in ingredient.actions:
            if action.action_frame_key:
                action.action_frame_url = storage.get_presigned_read_url(action.action_frame_key)
    if clone.source_video and clone.source_video.object_key:
        clone.source_video.video_url = storage.get_presigned_read_url(clone.source_video.object_key)
    return clone


def _seed_sample_if_enabled(settings: Settings, repo: RecipeRepository) -> None:
    if not settings.enable_sample_recipe or settings.app_env == "test":
        return
    try:
        if repo.get_recipe(SAMPLE_RECIPE_ID) is None:
            repo.save_recipe(build_sample_recipe())
            logger.info("Seeded clearly labeled sample recipe: %s", SAMPLE_RECIPE_ID)
    except Exception as exc:
        logger.warning("Could not seed sample recipe on startup: %s", exc)


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        cfg = get_settings()
        repo = get_repository(cfg)
        _seed_sample_if_enabled(cfg, repo)
        yield

    settings = get_settings()
    app = FastAPI(
        title="Andaaz Se API",
        description="AI Recipe Book Generator and Live AI Cooking Assistant preserving traditional Indian recipes.",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Requested-With"],
    )

    @app.exception_handler(ValueError)
    async def value_error_handler(_: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.get("/api/health", response_model=HealthResponse, tags=["System"])
    def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
        return HealthResponse(
            status="ok",
            storage_backend=settings.storage_backend,
            repository_backend=settings.repository_backend,
            gemini_configured=settings.gemini_configured,
            ffmpeg_available=is_ffmpeg_available(settings),
            models={
                "evidence_extraction": settings.gemini_model_evidence,
                "beginner_explanation": settings.gemini_model_explanation,
                "live_cooking": settings.gemini_model_live_cooking,
            },
        )

    # ---- Upload endpoints ----

    @app.post("/api/upload/presign", response_model=PresignUploadResponse, tags=["Upload"])
    def presign_upload(
        payload: PresignUploadRequest,
        request: Request,
        settings: Settings = Depends(get_settings),
        storage: StorageAdapter = Depends(get_storage),
    ) -> PresignUploadResponse:
        _check_rate_limit(request, settings, "presign")

        safe_name = sanitize_filename(payload.filename)
        ext = Path(safe_name).suffix.lower()
        if ext not in settings.allowed_video_ext_set:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Unsupported video file type '{ext or 'unknown'}'. "
                    f"Allowed formats: {', '.join(sorted(settings.allowed_video_ext_set))}."
                ),
            )

        content_type = payload.content_type.strip().lower()
        if not (content_type.startswith("video/") or content_type == "application/octet-stream"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only video MIME types are accepted for cooking video uploads.",
            )

        if payload.size_bytes > settings.max_upload_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"File exceeds the maximum upload size of {settings.max_upload_size_mb} MB.",
            )

        recipe_id = f"rec_{uuid.uuid4().hex[:12]}"
        object_key = storage.build_upload_key(recipe_id, safe_name)
        signed = storage.create_presigned_upload(object_key=object_key, content_type=content_type)

        return PresignUploadResponse(
            recipe_id=recipe_id,
            object_key=object_key,
            upload_url=str(signed["upload_url"]),
            headers=dict(signed["headers"]),  # type: ignore[arg-type]
            expires_in_seconds=int(signed["expires_in_seconds"]),  # type: ignore[arg-type]
            storage_backend=settings.storage_backend,
        )

    @app.put("/api/upload/local/{object_key:path}", tags=["Upload"])
    async def local_upload_put(
        object_key: str,
        request: Request,
        settings: Settings = Depends(get_settings),
        storage: StorageAdapter = Depends(get_storage),
    ) -> dict[str, object]:
        if settings.storage_backend != "local" or not isinstance(storage, LocalStorageAdapter):
            raise HTTPException(status_code=404, detail="Local upload endpoint is disabled in AWS mode.")

        decoded_key = unquote(object_key)
        upload_prefix = settings.aws_s3_upload_prefix.strip("/") + "/"
        safe_key = validate_object_key(decoded_key, allowed_prefixes=(upload_prefix,))
        ext = Path(safe_key).suffix.lower()
        if ext not in settings.allowed_video_ext_set:
            raise HTTPException(status_code=400, detail="Unsupported video file extension.")

        # Stream to disk while enforcing size cap
        target_path = storage.get_local_path(safe_key)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        total = 0
        try:
            with target_path.open("wb") as fh:
                async for chunk in request.stream():
                    total += len(chunk)
                    if total > settings.max_upload_bytes:
                        raise HTTPException(
                            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                            detail=f"Upload exceeded {settings.max_upload_size_mb} MB limit.",
                        )
                    fh.write(chunk)
        except Exception:
            if target_path.exists():
                target_path.unlink(missing_ok=True)
            raise

        if total == 0:
            target_path.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail="Uploaded file was empty.")

        return {"status": "uploaded", "object_key": safe_key, "size_bytes": total}

    @app.get("/api/media/{object_key:path}", tags=["Media"])
    def serve_local_media(
        object_key: str,
        settings: Settings = Depends(get_settings),
        storage: StorageAdapter = Depends(get_storage),
    ) -> Response:
        if settings.storage_backend != "local" or not isinstance(storage, LocalStorageAdapter):
            raise HTTPException(status_code=404, detail="Local media endpoint is disabled in AWS mode.")

        decoded_key = unquote(object_key)
        safe_key = validate_object_key(
            decoded_key,
            allowed_prefixes=(
                settings.aws_s3_upload_prefix,
                settings.aws_s3_frames_prefix,
                settings.aws_s3_recipes_prefix,
            ),
        )
        file_path = storage.get_local_path(safe_key)
        if not file_path.is_file():
            raise HTTPException(status_code=404, detail="Media asset not found.")
        return FileResponse(path=file_path, media_type=guess_media_type(safe_key))

    # ---- Recipe CRUD & Job Creation ----

    @app.post("/api/recipes", response_model=Recipe, status_code=status.HTTP_202_ACCEPTED, tags=["Recipes"])
    def create_recipe_job(
        payload: CreateRecipeRequest,
        background_tasks: BackgroundTasks,
        request: Request,
        settings: Settings = Depends(get_settings),
        storage: StorageAdapter = Depends(get_storage),
        repo: RecipeRepository = Depends(get_repository),
    ) -> Recipe:
        _check_rate_limit(request, settings, "create_recipe")

        # Validate client-provided object key strictly matches uploads/{recipe_id}/
        expected_prefix = f"{settings.aws_s3_upload_prefix.strip('/')}/{payload.recipe_id}/"
        safe_key = validate_object_key(payload.object_key, allowed_prefixes=(expected_prefix,))

        ext = Path(safe_key).suffix.lower()
        if ext not in settings.allowed_video_ext_set:
            raise HTTPException(status_code=400, detail="Unsupported video extension in object key.")

        if not storage.object_exists(safe_key):
            raise HTTPException(
                status_code=400,
                detail="Uploaded video object could not be found. Please complete the upload before creating the recipe.",
            )

        existing = repo.get_recipe(payload.recipe_id)
        if existing is not None:
            return _hydrate_recipe_urls(existing, storage)

        now = utc_now_iso()
        initial_title = (payload.title_hint or Path(payload.original_filename).stem.replace("_", " ").replace("-", " ")).strip() or "Untitled Recipe"

        recipe = Recipe(
            recipe_id=payload.recipe_id,
            title=initial_title,
            description="Processing uploaded cooking video...",
            language=payload.language_hint or "Hindi / Hinglish",
            original_servings=payload.servings_hint,
            source_video=SourceVideoInfo(
                object_key=safe_key,
                original_filename=sanitize_filename(payload.original_filename),
                content_type=payload.content_type,
                size_bytes=payload.size_bytes,
            ),
            created_at=now,
            updated_at=now,
            processing_status=ProcessingStatus.QUEUED,
            processing_stage_message=(
                "Video uploaded. Queued for local processing..."
                if settings.storage_backend == "local"
                else "Video uploaded to S3. Waiting for AWS Lambda video processor..."
            ),
            processing_progress=10,
        )
        repo.save_recipe(recipe)

        # In local mode, execute processing asynchronously inside FastAPI BackgroundTasks.
        # In AWS mode (S3), the S3 ObjectCreated event triggers the separate processor Lambda.
        if settings.storage_backend == "local" and settings.app_env != "test":
            background_tasks.add_task(
                _safe_background_process,
                recipe_id=recipe.recipe_id,
                object_key=safe_key,
                settings=settings,
                storage=storage,
                repo=repo,
                force_retry=False,
            )

        return _hydrate_recipe_urls(recipe, storage)

    @app.get("/api/recipes", response_model=list[RecipeListItem], tags=["Recipes"])
    def list_recipes(
        storage: StorageAdapter = Depends(get_storage),
        repo: RecipeRepository = Depends(get_repository),
    ) -> list[RecipeListItem]:
        recipes = repo.list_recipes()
        items: list[RecipeListItem] = []
        for r in recipes:
            cover_url = storage.get_presigned_read_url(r.cover_frame_key) if r.cover_frame_key else None
            items.append(
                RecipeListItem(
                    recipe_id=r.recipe_id,
                    title=r.title,
                    description=r.description,
                    language=r.language,
                    original_servings=r.original_servings,
                    cover_frame_url=cover_url,
                    step_count=len(r.steps),
                    ingredient_count=len(r.ingredients),
                    processing_status=r.processing_status,
                    processing_stage_message=r.processing_stage_message,
                    processing_progress=r.processing_progress,
                    error_message=r.error_message,
                    created_at=r.created_at,
                    updated_at=r.updated_at,
                    is_sample=r.is_sample,
                )
            )
        return items

    @app.get("/api/recipes/{recipe_id}", response_model=Recipe, tags=["Recipes"])
    def get_recipe(
        recipe_id: str,
        storage: StorageAdapter = Depends(get_storage),
        repo: RecipeRepository = Depends(get_repository),
    ) -> Recipe:
        recipe = repo.get_recipe(recipe_id)
        if not recipe:
            raise HTTPException(status_code=404, detail="Recipe not found.")
        return _hydrate_recipe_urls(recipe, storage)

    @app.get("/api/recipes/{recipe_id}/status", response_model=StatusResponse, tags=["Recipes"])
    def get_recipe_status(
        recipe_id: str,
        repo: RecipeRepository = Depends(get_repository),
    ) -> StatusResponse:
        recipe = repo.get_recipe(recipe_id)
        if not recipe:
            raise HTTPException(status_code=404, detail="Recipe not found.")
        return StatusResponse(
            recipe_id=recipe.recipe_id,
            processing_status=recipe.processing_status,
            processing_stage_message=recipe.processing_stage_message,
            processing_progress=recipe.processing_progress,
            error_message=recipe.error_message,
            updated_at=recipe.updated_at,
            can_retry=recipe.processing_status == ProcessingStatus.FAILED and bool(recipe.source_video),
            source_video_key=recipe.source_video.object_key if recipe.source_video else None,
        )

    @app.post("/api/recipes/{recipe_id}/retry", response_model=StatusResponse, tags=["Recipes"])
    def retry_recipe_processing(
        recipe_id: str,
        background_tasks: BackgroundTasks,
        request: Request,
        settings: Settings = Depends(get_settings),
        storage: StorageAdapter = Depends(get_storage),
        repo: RecipeRepository = Depends(get_repository),
    ) -> StatusResponse:
        _check_rate_limit(request, settings, "retry")
        recipe = repo.get_recipe(recipe_id)
        if not recipe:
            raise HTTPException(status_code=404, detail="Recipe not found.")
        if recipe.is_sample or not recipe.source_video:
            raise HTTPException(status_code=400, detail="This recipe does not have a source video to reprocess.")
        if recipe.processing_status in (
            ProcessingStatus.PROCESSING_VIDEO,
            ProcessingStatus.EXTRACTING_STEPS,
            ProcessingStatus.GENERATING_RECIPE,
        ):
            raise HTTPException(status_code=409, detail="Recipe is currently being processed.")
        if not storage.object_exists(recipe.source_video.object_key):
            raise HTTPException(status_code=400, detail="Source video file is no longer available in storage.")

        updated = repo.update_status(
            recipe_id,
            ProcessingStatus.QUEUED,
            stage_message="Queued for retry...",
            progress=5,
            error_message=None,
        )
        assert updated is not None

        if settings.storage_backend == "local" and settings.app_env != "test":
            background_tasks.add_task(
                _safe_background_process,
                recipe_id=recipe_id,
                object_key=recipe.source_video.object_key,
                settings=settings,
                storage=storage,
                repo=repo,
                force_retry=True,
            )
        elif settings.storage_backend == "s3":
            # In AWS mode, asynchronously invoke the processor Lambda if configured via env,
            # otherwise report clearly that the job is reset to queued.
            import os

            processor_fn = os.getenv("PROCESSOR_LAMBDA_NAME", "").strip()
            if processor_fn:
                import json as _json

                import boto3

                lam = boto3.client("lambda", region_name=settings.aws_region)
                lam.invoke(
                    FunctionName=processor_fn,
                    InvocationType="Event",
                    Payload=_json.dumps(
                        {
                            "andaaz_retry": True,
                            "recipe_id": recipe_id,
                            "object_key": recipe.source_video.object_key,
                        }
                    ).encode("utf-8"),
                )

        return StatusResponse(
            recipe_id=updated.recipe_id,
            processing_status=updated.processing_status,
            processing_stage_message=updated.processing_stage_message,
            processing_progress=updated.processing_progress,
            error_message=updated.error_message,
            updated_at=updated.updated_at,
            can_retry=False,
            source_video_key=recipe.source_video.object_key,
        )

    @app.delete("/api/recipes/{recipe_id}", tags=["Recipes"])
    def delete_recipe(
        recipe_id: str,
        repo: RecipeRepository = Depends(get_repository),
    ) -> dict[str, object]:
        deleted = repo.delete_recipe(recipe_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Recipe not found.")
        return {"deleted": True, "recipe_id": recipe_id}

    # ---- Live AI Cooking Assistant endpoints ----

    @app.post("/api/cooking/speak", tags=["Cooking Assistant"])
    def cooking_speech(
        payload: SpeechRequest,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> Response:
        _check_rate_limit(request, settings, "cooking_speech")
        language = payload.language.split("-", 1)[0]
        speech_text = payload.text
        if language == "hi":
            try:
                translation = requests.get(
                    "https://translate.googleapis.com/translate_a/single",
                    params={
                        "client": "gtx",
                        "sl": "auto",
                        "tl": "hi",
                        "dt": "t",
                        "q": payload.text,
                    },
                    headers={"User-Agent": "Mozilla/5.0"},
                    timeout=20,
                )
                translation.raise_for_status()
                translated_data = translation.json()
                speech_text = "".join(
                    segment[0]
                    for segment in translated_data[0]
                    if isinstance(segment, list) and segment and isinstance(segment[0], str)
                )
            except (requests.RequestException, json.JSONDecodeError, IndexError, TypeError) as exc:
                raise HTTPException(
                    status_code=502,
                    detail="Hindi translation service is temporarily unavailable.",
                ) from exc
            if not speech_text.strip():
                raise HTTPException(
                    status_code=502,
                    detail="Hindi translation service returned an empty response.",
                )

        url = "https://translate.google.com/translate_tts"
        speech_chunks = textwrap.wrap(
            speech_text,
            width=180,
            break_long_words=False,
            break_on_hyphens=False,
        ) or [speech_text]
        audio_parts: list[bytes] = []
        try:
            for chunk in speech_chunks:
                params = {
                    "ie": "UTF-8",
                    "tl": language,
                    "q": chunk,
                    "client": "tw-ob",
                }
                result = requests.get(
                    url,
                    params=params,
                    headers={"User-Agent": "Mozilla/5.0"},
                    timeout=20,
                )
                result.raise_for_status()
                content_type = result.headers.get("Content-Type", "").lower()
                if not content_type.startswith("audio/") or not result.content:
                    raise HTTPException(
                        status_code=502,
                        detail="Speech service returned an invalid audio response.",
                    )
                audio_parts.append(result.content)
        except requests.RequestException as exc:
            raise HTTPException(
                status_code=502,
                detail="Hindi/English speech service is temporarily unavailable.",
            ) from exc

        return Response(content=b"".join(audio_parts), media_type="audio/mpeg")

    @app.post("/api/cooking/check", response_model=CookingCheckResponse, tags=["Cooking Assistant"])
    def cooking_visual_check(
        payload: CookingCheckRequest,
        request: Request,
        settings: Settings = Depends(get_settings),
        storage: StorageAdapter = Depends(get_storage),
        repo: RecipeRepository = Depends(get_repository),
        gemini: GeminiService = Depends(get_gemini),
    ) -> CookingCheckResponse:
        _check_rate_limit(request, settings, "cooking_check")

        recipe = repo.get_recipe(payload.recipe_id)
        if not recipe:
            raise HTTPException(status_code=404, detail="Recipe not found.")
        step = next((s for s in recipe.steps if s.step_number == payload.step_number), None)
        if not step:
            raise HTTPException(status_code=404, detail=f"Step {payload.step_number} not found in recipe.")

        mime = payload.image_mime_type.strip().lower()
        if mime not in ("image/jpeg", "image/jpg", "image/png", "image/webp"):
            raise HTTPException(status_code=400, detail="Unsupported camera image MIME type.")

        # Strip optional data URL prefix safely
        raw_b64 = payload.image_base64.strip()
        if "," in raw_b64 and raw_b64.startswith("data:"):
            raw_b64 = raw_b64.split(",", 1)[1]
        try:
            image_bytes = base64.b64decode(raw_b64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(status_code=400, detail="Invalid base64 image payload.") from exc

        if not image_bytes:
            raise HTTPException(status_code=400, detail="Captured image is empty.")
        if len(image_bytes) > settings.max_cooking_check_image_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"Image exceeds {settings.max_cooking_check_image_mb} MB limit.",
            )

        # Optionally include the original extracted reference frame from storage
        ref_bytes: Optional[bytes] = None
        if step.frame_key and storage.object_exists(step.frame_key):
            try:
                ref_bytes = storage.read_bytes(step.frame_key)
            except Exception:
                logger.warning("Could not read reference frame for %s step %d", recipe.recipe_id, step.step_number)

        try:
            analysis = gemini.analyze_live_cooking_frame(
                recipe_title=recipe.title,
                step=step,
                camera_image_bytes=image_bytes,
                camera_mime_type="image/jpeg" if mime == "image/jpg" else mime,
                reference_frame_bytes=ref_bytes,
                previous_observations=payload.previous_observations,
                user_note=payload.user_note,
            )
        except GeminiServiceError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        suggested_state, new_ready_count, advance_rec = evaluate_cooking_state(
            current_state=payload.current_state,
            consecutive_ready_count=payload.consecutive_ready_count,
            analysis=analysis,
        )

        return CookingCheckResponse(
            recipe_id=recipe.recipe_id,
            step_number=step.step_number,
            analysis=analysis,
            suggested_state=suggested_state,
            consecutive_ready_count=new_ready_count,
            advance_recommendation=advance_rec,
            requires_user_confirmation=True,
            model_used=settings.gemini_model_live_cooking,
        )

    @app.post("/api/cooking/feedback", response_model=CookingFeedbackResponse, tags=["Cooking Assistant"])
    def cooking_manual_feedback(
        payload: CookingFeedbackRequest,
        request: Request,
        settings: Settings = Depends(get_settings),
        repo: RecipeRepository = Depends(get_repository),
        gemini: GeminiService = Depends(get_gemini),
    ) -> CookingFeedbackResponse:
        _check_rate_limit(request, settings, "cooking_feedback")

        recipe = repo.get_recipe(payload.recipe_id)
        if not recipe:
            raise HTTPException(status_code=404, detail="Recipe not found.")
        step = next((s for s in recipe.steps if s.step_number == payload.step_number), None)
        if not step:
            raise HTTPException(status_code=404, detail=f"Step {payload.step_number} not found in recipe.")

        rule_match = match_rule_based_recovery(payload.issue_type, payload.manual_description)

        if settings.gemini_configured and settings.app_env != "test":
            try:
                guidance, actions, safety = gemini.generate_recovery_feedback(
                    recipe_title=recipe.title,
                    step=step,
                    manual_description=payload.manual_description,
                    issue_type=payload.issue_type,
                )
                return CookingFeedbackResponse(
                    recipe_id=recipe.recipe_id,
                    step_number=step.step_number,
                    guidance=guidance,
                    likely_issue=str(rule_match["likely_issue"]) if rule_match else None,
                    suggested_actions=actions,
                    safety_note=safety or (str(rule_match["safety_note"]) if rule_match else None),
                    source="gemini",
                    model_used=settings.gemini_model_live_cooking,
                )
            except GeminiServiceError as exc:
                logger.warning("Gemini recovery feedback unavailable, falling back to guide: %s", exc)

        if rule_match:
            return CookingFeedbackResponse(
                recipe_id=recipe.recipe_id,
                step_number=step.step_number,
                guidance="Based on our built-in kitchen recovery guide (not a live AI response), try these cautious steps:",
                likely_issue=str(rule_match["likely_issue"]),
                suggested_actions=list(rule_match["actions"]),  # type: ignore[arg-type]
                safety_note=str(rule_match["safety_note"]),
                source="rule_based_guide",
                model_used=None,
            )

        return CookingFeedbackResponse(
            recipe_id=recipe.recipe_id,
            step_number=step.step_number,
            guidance=(
                "Because the camera/AI could not confirm the exact issue right now, lower the heat, "
                "pause briefly, and check aroma, color, and pan moisture before continuing."
            ),
            likely_issue="Unspecified cooking concern",
            suggested_actions=[
                "Drop heat to low so nothing progresses too quickly while you inspect.",
                "Stir gently to check whether food is sticking to the bottom.",
                "Configure GEMINI_API_KEY on the backend or upload a clearer photo for tailored guidance.",
            ],
            safety_note="When in doubt about burnt or spoiled food, do not taste or serve it.",
            source="rule_based_guide",
            model_used=None,
        )

    return app


def _safe_background_process(
    *,
    recipe_id: str,
    object_key: str,
    settings: Settings,
    storage: StorageAdapter,
    repo: RecipeRepository,
    force_retry: bool,
) -> None:
    try:
        run_recipe_processing_pipeline(
            recipe_id=recipe_id,
            object_key=object_key,
            settings=settings,
            storage=storage,
            repository=repo,
            force_retry=force_retry,
        )
    except Exception:
        # Pipeline already recorded FAILED status + useful error message in repository.
        logger.error("Background processing ended with failure for recipe %s", recipe_id)


app = create_app()
