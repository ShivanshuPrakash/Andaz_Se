"""Central Gemini AI service supporting separate models, structured JSON output, and Pydantic validation."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.schemas import (
    CookingVisualAnalysis,
    EvidencePassOutput,
    ExplanationPassOutput,
    IngredientVisualAnalysis,
    RecipeStep,
)
from app.services.prompts.beginner_explanation import (
    EXPLANATION_SYSTEM_INSTRUCTION,
    build_explanation_prompt,
)
from app.services.prompts.evidence_extraction import (
    EVIDENCE_SYSTEM_INSTRUCTION,
    build_evidence_prompt,
)
from app.services.prompts.live_cooking import (
    LIVE_COOKING_SYSTEM_INSTRUCTION,
    build_live_cooking_prompt,
)
from app.services.prompts.ingredient_action import (
    INGREDIENT_ACTION_SYSTEM_INSTRUCTION,
    build_ingredient_action_prompt,
)

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class GeminiServiceError(RuntimeError):
    """Raised when Gemini is unconfigured, unreachable, or returns invalid structured output."""


def extract_json_object(raw_text: str) -> str:
    """Extract a JSON object cleanly even if wrapped in markdown code fences."""
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("Empty response text from Gemini.")

    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE)
    if fence_match:
        text = fence_match.group(1).strip()

    if text.startswith("{") and text.endswith("}"):
        return text

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        return text[start : end + 1]
    raise ValueError("No JSON object found in Gemini response.")


def parse_and_validate_model(raw_text: str, schema_cls: Type[T]) -> T:
    """Parse raw model text into a validated Pydantic model."""
    json_str = extract_json_object(raw_text)
    try:
        parsed = json.loads(json_str)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed JSON from Gemini: {exc}") from exc
    return schema_cls.model_validate(parsed)


class GeminiService:
    """Centralized wrapper around the Google GenAI SDK."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = None

    def _ensure_client(self):
        if not self.settings.gemini_configured:
            raise GeminiServiceError(
                "GEMINI_API_KEY is not configured. Add your Gemini API key to .env on the backend to run AI analysis."
            )
        if self._client is None:
            try:
                from google import genai
            except ImportError as exc:
                raise GeminiServiceError("google-genai package is not installed.") from exc
            self._client = genai.Client(api_key=self.settings.gemini_api_key.strip())
        return self._client

    def _call_structured(
        self,
        *,
        model: str,
        system_instruction: str,
        contents: list[object],
        schema_cls: Type[T],
    ) -> T:
        from google.genai import types

        client = self._ensure_client()
        max_attempts = self.settings.gemini_max_retries + 1
        last_error: Optional[Exception] = None

        for attempt in range(1, max_attempts + 1):
            try:
                request_contents = list(contents)
                if attempt > 1:
                    request_contents.append(
                        f"Your previous output could not be validated ({last_error}). "
                        "Return ONLY valid JSON strictly matching the required schema."
                    )

                config = types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.2,
                    response_mime_type="application/json",
                    response_schema=schema_cls,
                )
                response = client.models.generate_content(
                    model=model,
                    contents=request_contents,
                    config=config,
                )
                raw_text = getattr(response, "text", None) or ""
                return parse_and_validate_model(raw_text, schema_cls)
            except (ValidationError, ValueError) as exc:
                last_error = exc
                logger.warning("Gemini structured output validation failed (attempt %d/%d): %s", attempt, max_attempts, exc)
            except Exception as exc:
                last_error = exc
                logger.warning("Gemini API call failed on model %s (attempt %d/%d): %s", model, attempt, max_attempts, type(exc).__name__)
                # Do not swallow auth errors endlessly
                msg = str(exc).lower()
                if "api key" in msg or "permission" in msg or "unauthenticated" in msg or "401" in msg or "403" in msg:
                    raise GeminiServiceError(
                        "Gemini authentication failed. Verify GEMINI_API_KEY in your backend environment."
                    ) from exc

        raise GeminiServiceError(
            f"Gemini failed to return a valid structured response after {max_attempts} attempts: {last_error}"
        )

    def extract_recipe_evidence(
        self,
        *,
        frame_paths: list[Path],
        frame_timestamps: list[float],
        audio_path: Optional[Path] = None,
        audio_mime_type: Optional[str] = None,
        has_audio: bool = False,
        video_duration_sec: Optional[float] = None,
        title_hint: Optional[str] = None,
        language_hint: Optional[str] = None,
        servings_hint: Optional[int] = None,
        transcript_text: Optional[str] = None,
    ) -> EvidencePassOutput:
        """Pass 1: Extract strictly evidence-backed ingredients, steps, cues, and uncertainties."""
        from google.genai import types

        prompt = build_evidence_prompt(
            frame_timestamps=frame_timestamps,
            title_hint=title_hint,
            language_hint=language_hint,
            servings_hint=servings_hint,
            has_audio=has_audio,
            audio_attached=audio_path is not None and audio_path.is_file(),
            video_duration_sec=video_duration_sec,
            transcript_text=transcript_text,
        )

        contents: list[object] = [prompt]
        for idx, frame_path in enumerate(frame_paths):
            ts = frame_timestamps[idx] if idx < len(frame_timestamps) else 0.0
            contents.append(f"Frame index {idx} (timestamp {ts:.1f}s):")
            contents.append(
                types.Part.from_bytes(
                    data=frame_path.read_bytes(),
                    mime_type="image/jpeg",
                )
            )

        if audio_path is not None and audio_path.is_file() and audio_mime_type:
            contents.append("Audio track extracted from the cooking video:")
            contents.append(
                types.Part.from_bytes(
                    data=audio_path.read_bytes(),
                    mime_type=audio_mime_type,
                )
            )

        return self._call_structured(
            model=self.settings.gemini_model_evidence,
            system_instruction=EVIDENCE_SYSTEM_INSTRUCTION,
            contents=contents,
            schema_cls=EvidencePassOutput,
        )

    def generate_beginner_explanation(self, evidence: EvidencePassOutput) -> ExplanationPassOutput:
        """Pass 2: Produce separate beginner-friendly explanations without overwriting evidence."""
        prompt = build_explanation_prompt(evidence)
        return self._call_structured(
            model=self.settings.gemini_model_explanation,
            system_instruction=EXPLANATION_SYSTEM_INSTRUCTION,
            contents=[prompt],
            schema_cls=ExplanationPassOutput,
        )

    def analyze_ingredient_action(
        self,
        *,
        ingredient_name: str,
        original_spoken_description: str,
        visual_timestamp_sec: float,
        frame_paths: list[Path],
        frame_timestamps: list[float],
    ) -> IngredientVisualAnalysis:
        """Inspect exact source-video frames around one ingredient action."""
        from google.genai import types

        prompt = build_ingredient_action_prompt(
            ingredient_name=ingredient_name,
            original_spoken_description=original_spoken_description,
            visual_timestamp_sec=visual_timestamp_sec,
            frame_timestamps=frame_timestamps,
        )
        contents: list[object] = [prompt]
        for idx, frame_path in enumerate(frame_paths):
            ts = frame_timestamps[idx] if idx < len(frame_timestamps) else visual_timestamp_sec
            contents.append(f"Frame index {idx} (timestamp {ts:.1f}s):")
            contents.append(
                types.Part.from_bytes(
                    data=frame_path.read_bytes(),
                    mime_type="image/jpeg",
                )
            )

        return self._call_structured(
            model=self.settings.gemini_model_evidence,
            system_instruction=INGREDIENT_ACTION_SYSTEM_INSTRUCTION,
            contents=contents,
            schema_cls=IngredientVisualAnalysis,
        )

    def analyze_live_cooking_frame(
        self,
        *,
        recipe_title: str,
        step: RecipeStep,
        camera_image_bytes: bytes,
        camera_mime_type: str,
        reference_frame_bytes: Optional[bytes] = None,
        reference_mime_type: str = "image/jpeg",
        previous_observations: Optional[list[str]] = None,
        user_note: Optional[str] = None,
    ) -> CookingVisualAnalysis:
        """Analyze a user's live camera frame against the expected cooking stage."""
        from google.genai import types

        prompt = build_live_cooking_prompt(
            recipe_title=recipe_title,
            step=step,
            has_reference_frame=reference_frame_bytes is not None,
            previous_observations=previous_observations or [],
            user_note=user_note,
        )

        contents: list[object] = [prompt]
        if reference_frame_bytes:
            contents.append("Image 1 — Reference frame from the original cook's video:")
            contents.append(types.Part.from_bytes(data=reference_frame_bytes, mime_type=reference_mime_type))
            contents.append("Image 2 — User's live camera snapshot:")
        else:
            contents.append("User's live camera snapshot:")

        contents.append(types.Part.from_bytes(data=camera_image_bytes, mime_type=camera_mime_type))

        return self._call_structured(
            model=self.settings.gemini_model_live_cooking,
            system_instruction=LIVE_COOKING_SYSTEM_INSTRUCTION,
            contents=contents,
            schema_cls=CookingVisualAnalysis,
        )

    def generate_recovery_feedback(
        self,
        *,
        recipe_title: str,
        step: RecipeStep,
        manual_description: str,
        issue_type: Optional[str] = None,
    ) -> tuple[str, list[str], Optional[str]]:
        """Generate cautious contextual recovery guidance from a user's manual description."""
        from pydantic import BaseModel as _BM

        class _FeedbackOut(_BM):
            guidance: str
            suggested_actions: list[str]
            safety_note: Optional[str] = None

        prompt = f"""The user is cooking "{recipe_title}" and is currently on Step {step.step_number}: {step.title}.
Step instruction: {step.beginner_instruction or step.original_instruction}
Issue category (optional): {issue_type or "not specified"}
User's description: {manual_description}

Give cautious, realistic, food-safe recovery suggestions. Do not guarantee a fix if food may be burnt or spoiled."""

        out = self._call_structured(
            model=self.settings.gemini_model_live_cooking,
            system_instruction=(
                "You are Andaaz Se's cautious kitchen companion. Give concise, practical, food-safe "
                "recovery advice for home cooking issues. Acknowledge uncertainty clearly."
            ),
            contents=[prompt],
            schema_cls=_FeedbackOut,
        )
        return out.guidance, out.suggested_actions, out.safety_note
