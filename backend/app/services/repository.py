"""Recipe metadata repository adapters: local JSON (dev) and Amazon DynamoDB (cloud)."""

from __future__ import annotations

import json
import logging
import threading
from abc import ABC, abstractmethod
from decimal import Decimal
from pathlib import Path
from typing import Any, Optional

import boto3
from botocore.exceptions import ClientError

from app.config import Settings
from app.schemas import ProcessingStatus, Recipe, utc_now_iso

logger = logging.getLogger(__name__)


def _to_dynamo_value(val: Any) -> Any:
    """Recursively convert floats to Decimal for DynamoDB compatibility."""
    if isinstance(val, float):
        return Decimal(str(val))
    if isinstance(val, dict):
        return {k: _to_dynamo_value(v) for k, v in val.items() if v is not None}
    if isinstance(val, list):
        return [_to_dynamo_value(v) for v in val]
    return val


def _from_dynamo_value(val: Any) -> Any:
    """Recursively convert Decimal back to int/float."""
    if isinstance(val, Decimal):
        return int(val) if val % 1 == 0 else float(val)
    if isinstance(val, dict):
        return {k: _from_dynamo_value(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_from_dynamo_value(v) for v in val]
    return val


class RecipeRepository(ABC):
    """Stores recipe metadata, processing status, and idempotency markers."""

    backend_name: str

    @abstractmethod
    def save_recipe(self, recipe: Recipe, recipe_json_key: Optional[str] = None) -> None:
        ...

    @abstractmethod
    def get_recipe(self, recipe_id: str) -> Optional[Recipe]:
        ...

    @abstractmethod
    def list_recipes(self) -> list[Recipe]:
        ...

    @abstractmethod
    def update_status(
        self,
        recipe_id: str,
        status: ProcessingStatus,
        *,
        stage_message: Optional[str] = None,
        progress: Optional[int] = None,
        error_message: Optional[str] = None,
    ) -> Optional[Recipe]:
        ...

    @abstractmethod
    def try_claim_processing(self, recipe_id: str, event_id: str) -> bool:
        """Atomically claim a recipe job for processing to prevent duplicate S3 event runs."""
        ...

    @abstractmethod
    def mark_event_processed(self, recipe_id: str, event_id: str) -> None:
        ...

    @abstractmethod
    def get_recipe_json_key(self, recipe_id: str) -> Optional[str]:
        ...

    @abstractmethod
    def delete_recipe(self, recipe_id: str) -> bool:
        ...


class LocalJsonRepository(RecipeRepository):
    """Thread-safe local JSON repository for development and unit tests."""

    backend_name = "local"

    def __init__(self, settings: Settings) -> None:
        self.db_path: Path = settings.data_path / "recipes_db.json"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        if not self.db_path.exists():
            self._write_all({"recipes": {}, "processed_events": {}, "json_keys": {}})

    def _read_all(self) -> dict[str, Any]:
        try:
            raw = self.db_path.read_text(encoding="utf-8")
            data = json.loads(raw)
            data.setdefault("recipes", {})
            data.setdefault("processed_events", {})
            data.setdefault("json_keys", {})
            return data
        except (FileNotFoundError, json.JSONDecodeError):
            return {"recipes": {}, "processed_events": {}, "json_keys": {}}

    def _write_all(self, data: dict[str, Any]) -> None:
        tmp = self.db_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.db_path)

    def save_recipe(self, recipe: Recipe, recipe_json_key: Optional[str] = None) -> None:
        with self._lock:
            data = self._read_all()
            recipe.updated_at = utc_now_iso()
            data["recipes"][recipe.recipe_id] = recipe.model_dump(mode="json")
            if recipe_json_key:
                data["json_keys"][recipe.recipe_id] = recipe_json_key
            self._write_all(data)

    def get_recipe(self, recipe_id: str) -> Optional[Recipe]:
        with self._lock:
            data = self._read_all()
            item = data["recipes"].get(recipe_id)
            if not item:
                return None
            return Recipe.model_validate(item)

    def list_recipes(self) -> list[Recipe]:
        with self._lock:
            data = self._read_all()
            recipes = [Recipe.model_validate(v) for v in data["recipes"].values()]
        recipes.sort(key=lambda r: r.created_at, reverse=True)
        return recipes

    def update_status(
        self,
        recipe_id: str,
        status: ProcessingStatus,
        *,
        stage_message: Optional[str] = None,
        progress: Optional[int] = None,
        error_message: Optional[str] = None,
    ) -> Optional[Recipe]:
        with self._lock:
            data = self._read_all()
            raw = data["recipes"].get(recipe_id)
            if not raw:
                return None
            recipe = Recipe.model_validate(raw)
            recipe.processing_status = status
            if stage_message is not None:
                recipe.processing_stage_message = stage_message
            if progress is not None:
                recipe.processing_progress = max(0, min(100, progress))
            if error_message is not None or status != ProcessingStatus.FAILED:
                recipe.error_message = error_message
            recipe.updated_at = utc_now_iso()
            data["recipes"][recipe_id] = recipe.model_dump(mode="json")
            self._write_all(data)
            return recipe

    def try_claim_processing(self, recipe_id: str, event_id: str) -> bool:
        with self._lock:
            data = self._read_all()
            seen: list[str] = data["processed_events"].setdefault(recipe_id, [])
            if event_id in seen:
                return False
            raw = data["recipes"].get(recipe_id)
            if raw:
                current_status = raw.get("processing_status")
                if current_status in (
                    ProcessingStatus.PROCESSING_VIDEO.value,
                    ProcessingStatus.EXTRACTING_STEPS.value,
                    ProcessingStatus.GENERATING_RECIPE.value,
                    ProcessingStatus.READY.value,
                ):
                    return False
                raw["processing_status"] = ProcessingStatus.PROCESSING_VIDEO.value
                raw["processing_stage_message"] = "Starting video processing..."
                raw["processing_progress"] = 10
                raw["error_message"] = None
                raw["updated_at"] = utc_now_iso()
            seen.append(event_id)
            self._write_all(data)
            return True

    def mark_event_processed(self, recipe_id: str, event_id: str) -> None:
        with self._lock:
            data = self._read_all()
            seen: list[str] = data["processed_events"].setdefault(recipe_id, [])
            if event_id not in seen:
                seen.append(event_id)
                self._write_all(data)

    def get_recipe_json_key(self, recipe_id: str) -> Optional[str]:
        with self._lock:
            data = self._read_all()
            return data["json_keys"].get(recipe_id)

    def delete_recipe(self, recipe_id: str) -> bool:
        with self._lock:
            data = self._read_all()
            existed = recipe_id in data["recipes"]
            data["recipes"].pop(recipe_id, None)
            data["json_keys"].pop(recipe_id, None)
            data["processed_events"].pop(recipe_id, None)
            self._write_all(data)
            return existed


class DynamoDBRepository(RecipeRepository):
    """Amazon DynamoDB repository storing recipe metadata, status, and idempotency state."""

    backend_name = "dynamodb"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        kwargs: dict[str, Any] = {"region_name": settings.aws_region}
        if settings.aws_endpoint_url:
            kwargs["endpoint_url"] = settings.aws_endpoint_url
        self.dynamodb = boto3.resource("dynamodb", **kwargs)
        self.table = self.dynamodb.Table(settings.aws_dynamodb_table)

    def save_recipe(self, recipe: Recipe, recipe_json_key: Optional[str] = None) -> None:
        recipe.updated_at = utc_now_iso()
        # Keep DynamoDB item well within 400KB: full recipe is always persisted in S3 as well.
        item: dict[str, Any] = {
            "recipe_id": recipe.recipe_id,
            "title": recipe.title,
            "description": recipe.description,
            "language": recipe.language,
            "original_servings": recipe.original_servings,
            "cover_frame_key": recipe.cover_frame_key,
            "step_count": len(recipe.steps),
            "ingredient_count": len(recipe.ingredients),
            "processing_status": recipe.processing_status.value,
            "processing_stage_message": recipe.processing_stage_message,
            "processing_progress": recipe.processing_progress,
            "error_message": recipe.error_message,
            "upload_key": recipe.source_video.object_key if recipe.source_video else None,
            "recipe_json_key": recipe_json_key,
            "created_at": recipe.created_at,
            "updated_at": recipe.updated_at,
            "is_sample": recipe.is_sample,
        }
        # Store compact recipe snapshot if metadata-only isn't sufficient (small enough for MVP recipes)
        payload_json = json.dumps(recipe.model_dump(mode="json"), ensure_ascii=False)
        if len(payload_json.encode("utf-8")) < 320_000:
            item["recipe_data"] = payload_json
        self.table.put_item(Item=_to_dynamo_value(item))

    def _item_to_recipe(self, item: dict[str, Any]) -> Recipe:
        clean = _from_dynamo_value(item)
        if clean.get("recipe_data"):
            data = json.loads(clean["recipe_data"])
            # Always let top-level authoritative status fields win
            data["processing_status"] = clean.get("processing_status", data.get("processing_status"))
            data["processing_stage_message"] = clean.get("processing_stage_message", data.get("processing_stage_message"))
            data["processing_progress"] = clean.get("processing_progress", data.get("processing_progress", 0))
            data["error_message"] = clean.get("error_message")
            data["updated_at"] = clean.get("updated_at", data.get("updated_at"))
            return Recipe.model_validate(data)
        return Recipe(
            recipe_id=clean["recipe_id"],
            title=clean.get("title", "Untitled Recipe"),
            description=clean.get("description", ""),
            language=clean.get("language", "Hindi / Hinglish"),
            original_servings=clean.get("original_servings"),
            cover_frame_key=clean.get("cover_frame_key"),
            created_at=clean.get("created_at", utc_now_iso()),
            updated_at=clean.get("updated_at", utc_now_iso()),
            processing_status=ProcessingStatus(clean.get("processing_status", "queued")),
            processing_stage_message=clean.get("processing_stage_message"),
            processing_progress=int(clean.get("processing_progress", 0)),
            error_message=clean.get("error_message"),
            is_sample=bool(clean.get("is_sample", False)),
        )

    def get_recipe(self, recipe_id: str) -> Optional[Recipe]:
        resp = self.table.get_item(Key={"recipe_id": recipe_id})
        item = resp.get("Item")
        if not item:
            return None
        return self._item_to_recipe(item)

    def list_recipes(self) -> list[Recipe]:
        items: list[dict[str, Any]] = []
        resp = self.table.scan()
        items.extend(resp.get("Items", []))
        while "LastEvaluatedKey" in resp:
            resp = self.table.scan(ExclusiveStartKey=resp["LastEvaluatedKey"])
            items.extend(resp.get("Items", []))
        recipes = [self._item_to_recipe(i) for i in items]
        recipes.sort(key=lambda r: r.created_at, reverse=True)
        return recipes

    def update_status(
        self,
        recipe_id: str,
        status: ProcessingStatus,
        *,
        stage_message: Optional[str] = None,
        progress: Optional[int] = None,
        error_message: Optional[str] = None,
    ) -> Optional[Recipe]:
        expr_parts = ["#st = :st", "updated_at = :ua"]
        names: dict[str, str] = {"#st": "processing_status"}
        values: dict[str, Any] = {":st": status.value, ":ua": utc_now_iso()}

        if stage_message is not None:
            expr_parts.append("processing_stage_message = :sm")
            values[":sm"] = stage_message
        if progress is not None:
            expr_parts.append("processing_progress = :pg")
            values[":pg"] = max(0, min(100, progress))
        if error_message is not None:
            expr_parts.append("error_message = :em")
            values[":em"] = error_message
        elif status != ProcessingStatus.FAILED:
            expr_parts.append("error_message = :em")
            values[":em"] = None

        try:
            self.table.update_item(
                Key={"recipe_id": recipe_id},
                UpdateExpression="SET " + ", ".join(expr_parts),
                ExpressionAttributeNames=names,
                ExpressionAttributeValues=values,
                ConditionExpression="attribute_exists(recipe_id)",
            )
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                return None
            raise
        return self.get_recipe(recipe_id)

    def try_claim_processing(self, recipe_id: str, event_id: str) -> bool:
        try:
            self.table.update_item(
                Key={"recipe_id": recipe_id},
                UpdateExpression=(
                    "SET #st = :processing, processing_stage_message = :sm, "
                    "processing_progress = :pg, error_message = :em, "
                    "last_event_id = :eid, updated_at = :ua"
                ),
                ConditionExpression=(
                    "(attribute_not_exists(last_event_id) OR last_event_id <> :eid) AND "
                    "(attribute_not_exists(#st) OR #st IN (:uploading, :queued, :failed))"
                ),
                ExpressionAttributeNames={"#st": "processing_status"},
                ExpressionAttributeValues={
                    ":processing": ProcessingStatus.PROCESSING_VIDEO.value,
                    ":sm": "Starting video processing...",
                    ":pg": 10,
                    ":em": None,
                    ":eid": event_id,
                    ":ua": utc_now_iso(),
                    ":uploading": ProcessingStatus.UPLOADING.value,
                    ":queued": ProcessingStatus.QUEUED.value,
                    ":failed": ProcessingStatus.FAILED.value,
                },
            )
            return True
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                logger.info("Skipped duplicate/in-progress event %s for recipe %s", event_id, recipe_id)
                return False
            raise

    def mark_event_processed(self, recipe_id: str, event_id: str) -> None:
        self.table.update_item(
            Key={"recipe_id": recipe_id},
            UpdateExpression="SET last_event_id = :eid, updated_at = :ua",
            ExpressionAttributeValues={":eid": event_id, ":ua": utc_now_iso()},
        )

    def get_recipe_json_key(self, recipe_id: str) -> Optional[str]:
        resp = self.table.get_item(
            Key={"recipe_id": recipe_id},
            ProjectionExpression="recipe_json_key",
        )
        item = resp.get("Item")
        return item.get("recipe_json_key") if item else None

    def delete_recipe(self, recipe_id: str) -> bool:
        try:
            self.table.delete_item(
                Key={"recipe_id": recipe_id},
                ConditionExpression="attribute_exists(recipe_id)",
            )
            return True
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                return False
            raise


def build_repository(settings: Settings) -> RecipeRepository:
    if settings.repository_backend == "dynamodb":
        return DynamoDBRepository(settings)
    return LocalJsonRepository(settings)
