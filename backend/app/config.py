"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Runtime mode
    app_env: Literal["local", "aws", "test"] = "local"
    storage_backend: Literal["local", "s3"] = "local"
    repository_backend: Literal["local", "dynamodb"] = "local"

    # Server & CORS
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    public_api_base_url: str = "http://localhost:8000"

    # Local filesystem paths
    local_data_dir: str = "./data"

    # Limits
    max_upload_size_mb: int = Field(default=150, ge=1, le=2048)
    allowed_video_extensions: str = ".mp4,.mov,.webm,.mkv,.m4v,.avi"
    allowed_image_extensions: str = ".jpg,.jpeg,.png,.webp"
    max_frame_samples: int = Field(default=12, ge=3, le=30)
    max_cooking_check_image_mb: int = Field(default=8, ge=1, le=20)
    rate_limit_per_minute: int = Field(default=30, ge=5, le=600)

    # Gemini
    gemini_api_key: str = ""
    gemini_model_evidence: str = "gemini-3.5-flash-lite"
    gemini_model_explanation: str = "gemini-3.5-flash-lite"
    gemini_model_live_cooking: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: int = Field(default=120, ge=10, le=600)
    gemini_max_retries: int = Field(default=2, ge=0, le=5)

    # Sample data
    enable_sample_recipe: bool = True

    # AWS
    aws_region: str = "ap-south-1"
    aws_s3_bucket: str = "andaaz-se-media-dev"
    aws_s3_upload_prefix: str = "uploads/"
    aws_s3_frames_prefix: str = "frames/"
    aws_s3_recipes_prefix: str = "recipes/"
    aws_s3_audio_prefix: str = "audio/"
    aws_s3_transcripts_prefix: str = "transcripts/"
    aws_dynamodb_table: str = "andaaz-se-recipes-dev"
    aws_presign_upload_expires_seconds: int = Field(default=900, ge=60, le=3600)
    aws_presign_get_expires_seconds: int = Field(default=3600, ge=60, le=86400)
    aws_endpoint_url: str = ""

    # Optional Amazon Transcribe evidence
    use_transcribe: bool = False
    transcribe_max_wait_seconds: int = 420

    # FFmpeg
    ffmpeg_bin: str = "ffmpeg"
    ffprobe_bin: str = "ffprobe"

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        return origins or ["http://localhost:5173"]

    @property
    def allowed_video_ext_set(self) -> set[str]:
        return {e.strip().lower() for e in self.allowed_video_extensions.split(",") if e.strip()}

    @property
    def allowed_image_ext_set(self) -> set[str]:
        return {e.strip().lower() for e in self.allowed_image_extensions.split(",") if e.strip()}

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def max_cooking_check_image_bytes(self) -> int:
        return self.max_cooking_check_image_mb * 1024 * 1024

    @property
    def data_path(self) -> Path:
        return Path(self.local_data_dir).resolve()

    @property
    def gemini_configured(self) -> bool:
        key = (self.gemini_api_key or "").strip()
        return bool(key) and key != "your_gemini_api_key_here"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
