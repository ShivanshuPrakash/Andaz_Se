"""Optional Amazon Transcribe evidence extraction."""

from __future__ import annotations

import json
import logging
import time
import uuid
from pathlib import Path
from typing import Optional

import boto3

from app.config import Settings
from app.services.storage import StorageAdapter

logger = logging.getLogger(__name__)

MAX_WORDS_PER_PHRASE = 12


def _build_job_name(recipe_id: str) -> str:
    """Build a unique Transcribe job name for every call/retry."""
    timestamp = time.time_ns()
    suffix = uuid.uuid4().hex[:8]
    return f"andaaz-{recipe_id}-{timestamp}-{suffix}"


def _format_timestamp(seconds: float) -> str:
    return f"{seconds:.1f}s"


def parse_transcript_json(raw_json: str) -> Optional[str]:
    """Convert Transcribe JSON into compact timestamped phrases."""
    try:
        data = json.loads(raw_json)
        results = data.get("results", {})
        items = results.get("items", [])
    except (json.JSONDecodeError, AttributeError, TypeError):
        return None

    phrases: list[str] = []
    words: list[str] = []
    phrase_start: Optional[float] = None

    def flush_phrase() -> None:
        nonlocal words, phrase_start
        if words and phrase_start is not None:
            phrases.append(f"[{_format_timestamp(phrase_start)}] {' '.join(words)}")
        words = []
        phrase_start = None

    for item in items:
        if not isinstance(item, dict):
            continue
        item_type = item.get("type")
        alternatives = item.get("alternatives", [])
        content = (
            alternatives[0].get("content", "").strip()
            if alternatives and isinstance(alternatives[0], dict)
            else ""
        )
        if not content:
            continue

        if item_type == "pronunciation":
            try:
                start = float(item.get("start_time"))
            except (TypeError, ValueError):
                continue
            if phrase_start is None:
                phrase_start = start
            words.append(content)
            if len(words) >= MAX_WORDS_PER_PHRASE:
                flush_phrase()
        elif item_type == "punctuation" and words:
            words[-1] += content
            if content in (".", "!", "?"):
                flush_phrase()

    flush_phrase()
    if phrases:
        return "\n".join(phrases)

    transcripts = results.get("transcripts", [])
    if transcripts and isinstance(transcripts[0], dict):
        fallback = str(transcripts[0].get("transcript", "")).strip()
        if fallback:
            return f"[0.0s] {fallback}"
    return None


def transcribe_audio(
    audio_path: Path,
    recipe_id: str,
    language_hint: Optional[str],
    settings: Settings,
    storage: StorageAdapter,
) -> Optional[str]:
    """Upload audio to S3, run Amazon Transcribe, and return timestamped text."""
    del language_hint
    try:
        if not audio_path.is_file():
            logger.warning("Amazon Transcribe skipped: audio file not found.")
            return None

        audio_prefix = settings.aws_s3_audio_prefix.strip("/")
        transcript_prefix = settings.aws_s3_transcripts_prefix.strip("/")
        audio_key = f"{audio_prefix}/{recipe_id}/audio.mp3"
        transcript_key = f"{transcript_prefix}/{recipe_id}/transcript.json"

        storage.put_file(audio_key, audio_path, "audio/mpeg")

        client = boto3.client("transcribe", region_name=settings.aws_region)
        job_name = _build_job_name(recipe_id)
        client.start_transcription_job(
            TranscriptionJobName=job_name,
            Media={
                "MediaFileUri": f"s3://{settings.aws_s3_bucket}/{audio_key}",
            },
            MediaFormat="mp3",
            IdentifyLanguage=True,
            LanguageOptions=["hi-IN", "en-IN"],
            OutputBucketName=settings.aws_s3_bucket,
            OutputKey=transcript_key,
        )

        deadline = time.monotonic() + settings.transcribe_max_wait_seconds
        while time.monotonic() < deadline:
            response = client.get_transcription_job(TranscriptionJobName=job_name)
            job = response.get("TranscriptionJob", {})
            status = job.get("TranscriptionJobStatus")
            if status == "COMPLETED":
                raw_json = storage.read_text(transcript_key)
                return parse_transcript_json(raw_json)
            if status == "FAILED":
                reason = job.get("FailureReason", "unknown failure")
                logger.warning("Amazon Transcribe job failed: %s", reason)
                return None
            time.sleep(2)

        logger.warning(
            "Amazon Transcribe timed out after %s seconds.",
            settings.transcribe_max_wait_seconds,
        )
        return None
    except Exception as exc:
        logger.warning("Amazon Transcribe unavailable; continuing without transcript: %s", exc)
        return None
