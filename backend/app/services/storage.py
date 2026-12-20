"""Storage adapters: local filesystem (dev) and Amazon S3 (cloud)."""

from __future__ import annotations

import logging
import mimetypes
import re
from abc import ABC, abstractmethod
from pathlib import Path, PurePosixPath
from typing import Optional
from urllib.parse import quote

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.config import Settings

logger = logging.getLogger(__name__)

_SAFE_SEGMENT_RE = re.compile(r"[^a-zA-Z0-9._-]+")


def sanitize_filename(filename: str) -> str:
    """Return a safe filename without path components."""
    base = Path(filename).name
    base = base.replace(" ", "_")
    base = _SAFE_SEGMENT_RE.sub("", base)
    return base[:120] or "upload.mp4"


def validate_object_key(object_key: str, allowed_prefixes: tuple[str, ...] = ("uploads/", "frames/", "recipes/")) -> str:
    """Validate an object key to prevent traversal or arbitrary bucket access."""
    key = (object_key or "").strip().lstrip("/")
    if not key or ".." in key or "\\" in key or "\x00" in key:
        raise ValueError("Invalid object key")
    normalized = str(PurePosixPath(key))
    if not any(normalized.startswith(prefix) for prefix in allowed_prefixes):
        raise ValueError(f"Object key must start with one of {allowed_prefixes}")
    return normalized


class StorageAdapter(ABC):
    """Abstract object storage used by API, pipeline, and Lambdas."""

    backend_name: str

    @abstractmethod
    def build_upload_key(self, recipe_id: str, filename: str) -> str:
        ...

    @abstractmethod
    def build_frame_key(self, recipe_id: str, frame_filename: str) -> str:
        ...

    @abstractmethod
    def build_recipe_json_key(self, recipe_id: str) -> str:
        ...

    @abstractmethod
    def create_presigned_upload(
        self, object_key: str, content_type: str, expires_in: Optional[int] = None
    ) -> dict[str, object]:
        ...

    @abstractmethod
    def get_presigned_read_url(self, object_key: str, expires_in: Optional[int] = None) -> Optional[str]:
        ...

    @abstractmethod
    def object_exists(self, object_key: str) -> bool:
        ...

    @abstractmethod
    def put_bytes(self, object_key: str, data: bytes, content_type: str) -> None:
        ...

    @abstractmethod
    def put_file(self, object_key: str, local_path: Path, content_type: str) -> None:
        ...

    @abstractmethod
    def download_to_file(self, object_key: str, local_path: Path) -> Path:
        ...

    @abstractmethod
    def read_bytes(self, object_key: str) -> bytes:
        ...

    @abstractmethod
    def read_text(self, object_key: str) -> str:
        ...


class LocalStorageAdapter(StorageAdapter):
    """Filesystem storage adapter mimicking private S3 prefixes for local dev."""

    backend_name = "local"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.root = settings.data_path / "storage"
        self.root.mkdir(parents=True, exist_ok=True)
        for prefix in (settings.aws_s3_upload_prefix, settings.aws_s3_frames_prefix, settings.aws_s3_recipes_prefix):
            (self.root / prefix.strip("/")).mkdir(parents=True, exist_ok=True)

    def _resolve(self, object_key: str) -> Path:
        safe_key = validate_object_key(
            object_key,
            allowed_prefixes=(
                self.settings.aws_s3_upload_prefix,
                self.settings.aws_s3_frames_prefix,
                self.settings.aws_s3_recipes_prefix,
            ),
        )
        full_path = (self.root / safe_key).resolve()
        if self.root.resolve() not in full_path.parents and full_path != self.root.resolve():
            raise ValueError("Resolved path escapes storage root")
        return full_path

    def build_upload_key(self, recipe_id: str, filename: str) -> str:
        prefix = self.settings.aws_s3_upload_prefix.strip("/")
        return f"{prefix}/{recipe_id}/{sanitize_filename(filename)}"

    def build_frame_key(self, recipe_id: str, frame_filename: str) -> str:
        prefix = self.settings.aws_s3_frames_prefix.strip("/")
        return f"{prefix}/{recipe_id}/{sanitize_filename(frame_filename)}"

    def build_recipe_json_key(self, recipe_id: str) -> str:
        prefix = self.settings.aws_s3_recipes_prefix.strip("/")
        return f"{prefix}/{recipe_id}/recipe.json"

    def create_presigned_upload(
        self, object_key: str, content_type: str, expires_in: Optional[int] = None
    ) -> dict[str, object]:
        safe_key = validate_object_key(object_key)
        base = self.settings.public_api_base_url.rstrip("/")
        url = f"{base}/api/upload/local/{quote(safe_key, safe='/')}"
        return {
            "upload_url": url,
            "headers": {"Content-Type": content_type},
            "expires_in_seconds": expires_in or self.settings.aws_presign_upload_expires_seconds,
        }

    def get_presigned_read_url(self, object_key: str, expires_in: Optional[int] = None) -> Optional[str]:
        if not object_key:
            return None
        try:
            safe_key = validate_object_key(object_key)
        except ValueError:
            return None
        base = self.settings.public_api_base_url.rstrip("/")
        return f"{base}/api/media/{quote(safe_key, safe='/')}"

    def object_exists(self, object_key: str) -> bool:
        try:
            return self._resolve(object_key).is_file()
        except ValueError:
            return False

    def put_bytes(self, object_key: str, data: bytes, content_type: str) -> None:
        path = self._resolve(object_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def put_file(self, object_key: str, local_path: Path, content_type: str) -> None:
        path = self._resolve(object_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(local_path.read_bytes())

    def download_to_file(self, object_key: str, local_path: Path) -> Path:
        src = self._resolve(object_key)
        if not src.is_file():
            raise FileNotFoundError(f"Object not found: {object_key}")
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_bytes(src.read_bytes())
        return local_path

    def read_bytes(self, object_key: str) -> bytes:
        src = self._resolve(object_key)
        if not src.is_file():
            raise FileNotFoundError(f"Object not found: {object_key}")
        return src.read_bytes()

    def read_text(self, object_key: str) -> str:
        return self.read_bytes(object_key).decode("utf-8")

    def get_local_path(self, object_key: str) -> Path:
        return self._resolve(object_key)


class S3StorageAdapter(StorageAdapter):
    """Amazon S3 storage adapter with private bucket access and presigned URLs."""

    backend_name = "s3"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.bucket = settings.aws_s3_bucket
        client_kwargs: dict[str, object] = {
            "region_name": settings.aws_region,
            "config": Config(signature_version="s3v4"),
        }
        if settings.aws_endpoint_url:
            client_kwargs["endpoint_url"] = settings.aws_endpoint_url
        self.client = boto3.client("s3", **client_kwargs)

    def _allowed_prefixes(self) -> tuple[str, ...]:
        return (
            self.settings.aws_s3_upload_prefix,
            self.settings.aws_s3_frames_prefix,
            self.settings.aws_s3_recipes_prefix,
        )

    def build_upload_key(self, recipe_id: str, filename: str) -> str:
        prefix = self.settings.aws_s3_upload_prefix.strip("/")
        return f"{prefix}/{recipe_id}/{sanitize_filename(filename)}"

    def build_frame_key(self, recipe_id: str, frame_filename: str) -> str:
        prefix = self.settings.aws_s3_frames_prefix.strip("/")
        return f"{prefix}/{recipe_id}/{sanitize_filename(frame_filename)}"

    def build_recipe_json_key(self, recipe_id: str) -> str:
        prefix = self.settings.aws_s3_recipes_prefix.strip("/")
        return f"{prefix}/{recipe_id}/recipe.json"

    def create_presigned_upload(
        self, object_key: str, content_type: str, expires_in: Optional[int] = None
    ) -> dict[str, object]:
        safe_key = validate_object_key(object_key, self._allowed_prefixes())
        ttl = expires_in or self.settings.aws_presign_upload_expires_seconds
        url = self.client.generate_presigned_url(
            ClientMethod="put_object",
            Params={
                "Bucket": self.bucket,
                "Key": safe_key,
                "ContentType": content_type,
            },
            ExpiresIn=ttl,
        )
        return {
            "upload_url": url,
            "headers": {"Content-Type": content_type},
            "expires_in_seconds": ttl,
        }

    def get_presigned_read_url(self, object_key: str, expires_in: Optional[int] = None) -> Optional[str]:
        if not object_key:
            return None
        safe_key = validate_object_key(object_key, self._allowed_prefixes())
        ttl = expires_in or self.settings.aws_presign_get_expires_seconds
        return self.client.generate_presigned_url(
            ClientMethod="get_object",
            Params={"Bucket": self.bucket, "Key": safe_key},
            ExpiresIn=ttl,
        )

    def object_exists(self, object_key: str) -> bool:
        safe_key = validate_object_key(object_key, self._allowed_prefixes())
        try:
            self.client.head_object(Bucket=self.bucket, Key=safe_key)
            return True
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in ("404", "NoSuchKey", "NotFound"):
                return False
            raise

    def put_bytes(self, object_key: str, data: bytes, content_type: str) -> None:
        safe_key = validate_object_key(object_key, self._allowed_prefixes())
        self.client.put_object(
            Bucket=self.bucket,
            Key=safe_key,
            Body=data,
            ContentType=content_type,
        )

    def put_file(self, object_key: str, local_path: Path, content_type: str) -> None:
        safe_key = validate_object_key(object_key, self._allowed_prefixes())
        self.client.upload_file(
            Filename=str(local_path),
            Bucket=self.bucket,
            Key=safe_key,
            ExtraArgs={"ContentType": content_type},
        )

    def download_to_file(self, object_key: str, local_path: Path) -> Path:
        safe_key = validate_object_key(object_key, self._allowed_prefixes())
        local_path.parent.mkdir(parents=True, exist_ok=True)
        self.client.download_file(self.bucket, safe_key, str(local_path))
        return local_path

    def read_bytes(self, object_key: str) -> bytes:
        safe_key = validate_object_key(object_key, self._allowed_prefixes())
        resp = self.client.get_object(Bucket=self.bucket, Key=safe_key)
        return resp["Body"].read()

    def read_text(self, object_key: str) -> str:
        return self.read_bytes(object_key).decode("utf-8")


def guess_media_type(object_key: str) -> str:
    mime, _ = mimetypes.guess_type(object_key)
    return mime or "application/octet-stream"


def build_storage(settings: Settings) -> StorageAdapter:
    if settings.storage_backend == "s3":
        return S3StorageAdapter(settings)
    return LocalStorageAdapter(settings)
