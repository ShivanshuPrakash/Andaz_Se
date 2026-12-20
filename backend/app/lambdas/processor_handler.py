"""Asynchronous S3-triggered AWS Lambda handler for Andaaz Se video processing.

Handles:
- S3 ObjectCreated event parsing and validation
- Safe recipe_id extraction from uploads/{recipe_id}/{filename}
- Idempotent processing via DynamoDB conditional claim (prevents duplicate runs)
- Explicit retry payload support ({"andaaz_retry": true, "recipe_id": ..., "object_key": ...})
- Full FFmpeg + Gemini Pass 1 + Pass 2 + S3 frames/recipe JSON + DynamoDB status updates
"""

from __future__ import annotations

import logging
from typing import Any, Optional
from urllib.parse import unquote_plus

from app.config import Settings, get_settings
from app.services.pipeline import run_recipe_processing_pipeline
from app.services.repository import RecipeRepository, build_repository
from app.services.storage import StorageAdapter, build_storage, validate_object_key

logger = logging.getLogger(__name__)
logging.getLogger().setLevel(logging.INFO)


def parse_recipe_id_from_key(object_key: str, upload_prefix: str = "uploads/") -> Optional[str]:
    prefix = upload_prefix.strip("/") + "/"
    if not object_key.startswith(prefix):
        return None
    remainder = object_key[len(prefix) :]
    parts = remainder.split("/")
    if len(parts) < 2 or not parts[0]:
        return None
    return parts[0]


def build_event_id(record: dict[str, Any], object_key: str) -> str:
    s3_obj = record.get("s3", {}).get("object", {})
    etag = s3_obj.get("eTag") or s3_obj.get("etag") or ""
    sequencer = s3_obj.get("sequencer") or ""
    event_time = record.get("eventTime") or ""
    return f"{object_key}:{etag}:{sequencer or event_time}"


def process_s3_event(
    event: dict[str, Any],
    *,
    settings: Optional[Settings] = None,
    storage: Optional[StorageAdapter] = None,
    repository: Optional[RecipeRepository] = None,
) -> dict[str, Any]:
    cfg = settings or get_settings()
    store = storage or build_storage(cfg)
    repo = repository or build_repository(cfg)

    # Support explicit safe retry invocation from API Lambda
    if event.get("andaaz_retry") and event.get("recipe_id") and event.get("object_key"):
        recipe_id = str(event["recipe_id"])
        expected_prefix = f"{cfg.aws_s3_upload_prefix.strip('/')}/{recipe_id}/"
        object_key = validate_object_key(str(event["object_key"]), allowed_prefixes=(expected_prefix,))
        recipe = run_recipe_processing_pipeline(
            recipe_id=recipe_id,
            object_key=object_key,
            settings=cfg,
            storage=store,
            repository=repo,
            force_retry=True,
        )
        return {"processed": [recipe.recipe_id], "skipped": [], "errors": []}

    records = event.get("Records", [])
    if not isinstance(records, list):
        raise ValueError("Invalid S3 event payload: 'Records' must be a list.")

    processed: list[str] = []
    skipped: list[str] = []
    errors: list[dict[str, str]] = []

    for record in records:
        try:
            event_name = str(record.get("eventName", ""))
            if event_name and not event_name.startswith("ObjectCreated:"):
                skipped.append(f"ignored_event:{event_name}")
                continue

            s3_info = record.get("s3", {})
            bucket_name = s3_info.get("bucket", {}).get("name")
            if bucket_name and cfg.aws_s3_bucket and bucket_name != cfg.aws_s3_bucket:
                logger.warning("Ignoring event from unexpected bucket: %s", bucket_name)
                skipped.append(f"wrong_bucket:{bucket_name}")
                continue

            raw_key = s3_info.get("object", {}).get("key", "")
            object_key = unquote_plus(str(raw_key))
            object_key = validate_object_key(
                object_key,
                allowed_prefixes=(cfg.aws_s3_upload_prefix.strip("/") + "/",),
            )

            recipe_id = parse_recipe_id_from_key(object_key, cfg.aws_s3_upload_prefix)
            if not recipe_id:
                skipped.append(f"invalid_key_layout:{object_key}")
                continue

            event_id = build_event_id(record, object_key)
            if not repo.try_claim_processing(recipe_id, event_id):
                skipped.append(f"duplicate_or_in_progress:{recipe_id}")
                continue

            # Already claimed above — pass event_id=None so pipeline does not re-claim itself
            run_recipe_processing_pipeline(
                recipe_id=recipe_id,
                object_key=object_key,
                settings=cfg,
                storage=store,
                repository=repo,
                event_id=None,
                force_retry=True,
            )
            repo.mark_event_processed(recipe_id, event_id)
            processed.append(recipe_id)
        except Exception as exc:
            logger.exception("Failed processing S3 record: %s", exc)
            errors.append({"error": str(exc)[:300]})

    return {"processed": processed, "skipped": skipped, "errors": errors}


def handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    return process_s3_event(event)
