"""Pydantic schemas for Andaaz Se recipes, provenance, uploads, and live cooking assistant."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ProvenanceLabel(str, Enum):
    SAID_BY_COOK = "said_by_cook"
    SEEN_IN_VIDEO = "seen_in_video"
    AI_SUGGESTION = "ai_suggestion"
    UNCERTAIN = "uncertain"


class ProcessingStatus(str, Enum):
    UPLOADING = "uploading"
    QUEUED = "queued"
    PROCESSING_VIDEO = "processing_video"
    EXTRACTING_STEPS = "extracting_steps"
    GENERATING_RECIPE = "generating_recipe"
    READY = "ready"
    FAILED = "failed"


class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"


class CookingState(str, Enum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    NEEDS_ATTENTION = "needs_attention"
    READY_FOR_NEXT_STEP = "ready_for_next_step"
    COMPLETED = "completed"


class TimeEstimate(BaseModel):
    minutes: Optional[int] = Field(default=None, ge=0, le=1440)
    display: Optional[str] = None
    provenance: ProvenanceLabel = ProvenanceLabel.UNCERTAIN
    note: Optional[str] = None


class BeginnerSuggestion(BaseModel):
    text: str
    estimated_quantity: Optional[float] = Field(default=None, ge=0)
    estimated_unit: Optional[str] = None
    rationale: Optional[str] = None
    label: str = "AI Suggestion — Estimate, not confirmed by the original cook"


class Ingredient(BaseModel):
    ingredient_id: str
    name: str
    original_quantity: Optional[float] = Field(default=None, ge=0)
    unit: Optional[str] = None
    original_spoken_description: str
    provenance: ProvenanceLabel = ProvenanceLabel.UNCERTAIN
    confidence: ConfidenceLevel = ConfidenceLevel.UNKNOWN
    is_scalable: bool = False
    uncertainty_note: Optional[str] = None
    beginner_suggestion: Optional[BeginnerSuggestion] = None
    category: Optional[str] = None
    step_number: Optional[int] = Field(default=None, ge=1)
    audio_timestamp_sec: Optional[float] = Field(default=None, ge=0)
    visual_timestamp_sec: Optional[float] = Field(default=None, ge=0)
    action_frame_key: Optional[str] = None
    action_frame_url: Optional[str] = None
    action_frame_timestamp_sec: Optional[float] = Field(default=None, ge=0)
    visual_observation: Optional[str] = None
    visual_quantity_assessment: Literal["estimated", "range", "not_measurable"] = "not_measurable"
    visual_quantity_estimate: Optional[float] = Field(default=None, ge=0)
    visual_quantity_range_min: Optional[float] = Field(default=None, ge=0)
    visual_quantity_range_max: Optional[float] = Field(default=None, ge=0)
    visual_quantity_unit: Optional[str] = None
    visual_quantity_confidence: ConfidenceLevel = ConfidenceLevel.UNKNOWN
    visual_quantity_uncertainty: Optional[str] = None
    actions: list["IngredientAction"] = Field(default_factory=list)

    @field_validator("is_scalable", mode="before")
    @classmethod
    def default_scalable(cls, v: object) -> bool:
        return bool(v)


class VisualCue(BaseModel):
    description: str
    provenance: ProvenanceLabel = ProvenanceLabel.SEEN_IN_VIDEO
    confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM


class RecoveryTip(BaseModel):
    issue: str
    suggestion: str
    provenance: ProvenanceLabel = ProvenanceLabel.AI_SUGGESTION
    safety_note: Optional[str] = None


class GlossaryTerm(BaseModel):
    term: str
    explanation: str
    provenance: ProvenanceLabel = ProvenanceLabel.AI_SUGGESTION


class RecipeStep(BaseModel):
    step_number: int = Field(ge=1)
    title: str
    original_instruction: str
    beginner_instruction: Optional[str] = None
    start_timestamp_sec: Optional[float] = Field(default=None, ge=0)
    end_timestamp_sec: Optional[float] = Field(default=None, ge=0)
    frame_key: Optional[str] = None
    frame_url: Optional[str] = None
    frame_timestamp_sec: Optional[float] = Field(default=None, ge=0)
    visual_observations: list[str] = Field(default_factory=list)
    visual_cues: list[VisualCue] = Field(default_factory=list)
    expected_stage_description: Optional[str] = None
    provenance: ProvenanceLabel = ProvenanceLabel.UNCERTAIN
    confidence: ConfidenceLevel = ConfidenceLevel.UNKNOWN
    uncertainty_note: Optional[str] = None
    beginner_tips: list[str] = Field(default_factory=list)
    common_mistakes: list[str] = Field(default_factory=list)
    recovery_guidance: list[RecoveryTip] = Field(default_factory=list)
    key_terms: list[GlossaryTerm] = Field(default_factory=list)
    duration_note: Optional[str] = None


class SourceVideoInfo(BaseModel):
    object_key: str
    original_filename: str
    content_type: str
    size_bytes: Optional[int] = None
    duration_seconds: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    has_audio: Optional[bool] = None
    frame_count_extracted: int = 0
    video_url: Optional[str] = None


class EvidencePassIngredient(BaseModel):
    """Strict output schema for Gemini Pass 1 (Evidence Extraction)."""

    name: str
    original_quantity: Optional[float] = None
    unit: Optional[str] = None
    original_spoken_description: str
    provenance: ProvenanceLabel = ProvenanceLabel.UNCERTAIN
    confidence: ConfidenceLevel = ConfidenceLevel.UNKNOWN
    uncertainty_note: Optional[str] = None
    category: Optional[str] = None
    step_number: Optional[int] = Field(default=None, ge=1)
    audio_timestamp_sec: Optional[float] = Field(default=None, ge=0)
    visual_timestamp_sec: Optional[float] = Field(default=None, ge=0)
    actions: list["EvidencePassIngredientAction"] = Field(default_factory=list)


class EvidencePassIngredientAction(BaseModel):
    """One occurrence of an ingredient being added in the video."""

    step_number: int = Field(ge=1)
    original_spoken_description: str
    audio_timestamp_sec: Optional[float] = Field(default=None, ge=0)
    visual_timestamp_sec: Optional[float] = Field(default=None, ge=0)


class IngredientAction(BaseModel):
    """A source-backed occurrence of an ingredient being added."""

    step_number: int = Field(ge=1)
    original_spoken_description: str
    audio_timestamp_sec: Optional[float] = Field(default=None, ge=0)
    visual_timestamp_sec: Optional[float] = Field(default=None, ge=0)
    action_frame_key: Optional[str] = None
    action_frame_url: Optional[str] = None
    action_frame_timestamp_sec: Optional[float] = Field(default=None, ge=0)
    visual_observation: Optional[str] = None
    visual_quantity_assessment: Literal["estimated", "range", "not_measurable"] = "not_measurable"
    visual_quantity_estimate: Optional[float] = Field(default=None, ge=0)
    visual_quantity_range_min: Optional[float] = Field(default=None, ge=0)
    visual_quantity_range_max: Optional[float] = Field(default=None, ge=0)
    visual_quantity_unit: Optional[str] = None
    visual_quantity_confidence: ConfidenceLevel = ConfidenceLevel.UNKNOWN
    visual_quantity_uncertainty: Optional[str] = None


class EvidencePassStep(BaseModel):
    step_number: int = Field(ge=1)
    title: str
    original_instruction: str
    start_timestamp_sec: Optional[float] = None
    end_timestamp_sec: Optional[float] = None
    frame_index: Optional[int] = None
    visual_observations: list[str] = Field(default_factory=list)
    cooking_cues: list[str] = Field(default_factory=list)
    provenance: ProvenanceLabel = ProvenanceLabel.UNCERTAIN
    confidence: ConfidenceLevel = ConfidenceLevel.UNKNOWN
    uncertainty_note: Optional[str] = None


class EvidencePassOutput(BaseModel):
    recipe_name: str
    description: Optional[str] = None
    detected_language: Optional[str] = None
    original_servings: Optional[int] = None
    servings_provenance: ProvenanceLabel = ProvenanceLabel.UNCERTAIN
    prep_time_minutes: Optional[int] = None
    cook_time_minutes: Optional[int] = None
    time_provenance: ProvenanceLabel = ProvenanceLabel.UNCERTAIN
    transcript_summary: Optional[str] = None
    transcript_reliability: ConfidenceLevel = ConfidenceLevel.UNKNOWN
    ingredients: list[EvidencePassIngredient] = Field(default_factory=list)
    steps: list[EvidencePassStep] = Field(default_factory=list)
    overall_uncertainties: list[str] = Field(default_factory=list)


class IngredientVisualAnalysis(BaseModel):
    """Targeted visual validation for one ingredient action."""

    action_observed: bool = False
    action_description: str
    container_description: Optional[str] = None
    utensil_description: Optional[str] = None
    pan_observation: Optional[str] = None
    quantity_assessment: Literal["estimated", "range", "not_measurable"] = "not_measurable"
    quantity_estimate: Optional[float] = Field(default=None, ge=0)
    quantity_range_min: Optional[float] = Field(default=None, ge=0)
    quantity_range_max: Optional[float] = Field(default=None, ge=0)
    quantity_unit: Optional[str] = None
    confidence: ConfidenceLevel = ConfidenceLevel.UNKNOWN
    uncertainty_note: Optional[str] = None
    best_frame_index: Optional[int] = Field(default=None, ge=0)


class ExplanationPassIngredientTip(BaseModel):
    ingredient_name: str
    suggestion_text: Optional[str] = None
    estimated_quantity: Optional[float] = None
    estimated_unit: Optional[str] = None
    rationale: Optional[str] = None


class ExplanationPassStep(BaseModel):
    step_number: int = Field(ge=1)
    beginner_instruction: str
    expected_stage_description: Optional[str] = None
    beginner_tips: list[str] = Field(default_factory=list)
    common_mistakes: list[str] = Field(default_factory=list)
    recovery_guidance: list[RecoveryTip] = Field(default_factory=list)
    key_terms: list[GlossaryTerm] = Field(default_factory=list)


class ExplanationPassOutput(BaseModel):
    """Strict output schema for Gemini Pass 2 (Beginner-Friendly Explanation)."""

    beginner_overview: Optional[str] = None
    estimated_prep_time_minutes: Optional[int] = None
    estimated_cook_time_minutes: Optional[int] = None
    ingredient_suggestions: list[ExplanationPassIngredientTip] = Field(default_factory=list)
    steps: list[ExplanationPassStep] = Field(default_factory=list)
    general_beginner_notes: list[str] = Field(default_factory=list)


class Recipe(BaseModel):
    recipe_id: str
    title: str
    description: str = ""
    beginner_overview: Optional[str] = None
    language: str = "Hindi / Hinglish"
    original_servings: Optional[int] = Field(default=None, ge=1, le=100)
    servings_provenance: ProvenanceLabel = ProvenanceLabel.UNCERTAIN
    preparation_time: TimeEstimate = Field(default_factory=TimeEstimate)
    cooking_time: TimeEstimate = Field(default_factory=TimeEstimate)
    cover_frame_key: Optional[str] = None
    cover_frame_url: Optional[str] = None
    ingredients: list[Ingredient] = Field(default_factory=list)
    steps: list[RecipeStep] = Field(default_factory=list)
    source_video: Optional[SourceVideoInfo] = None
    transcript_summary: Optional[str] = None
    transcript_reliability: ConfidenceLevel = ConfidenceLevel.UNKNOWN
    overall_uncertainties: list[str] = Field(default_factory=list)
    general_beginner_notes: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    processing_status: ProcessingStatus = ProcessingStatus.QUEUED
    processing_stage_message: Optional[str] = None
    processing_progress: int = Field(default=0, ge=0, le=100)
    error_message: Optional[str] = None
    is_sample: bool = False
    ai_models_used: dict[str, str] = Field(default_factory=dict)


class RecipeListItem(BaseModel):
    recipe_id: str
    title: str
    description: str = ""
    language: str = "Hindi / Hinglish"
    original_servings: Optional[int] = None
    cover_frame_url: Optional[str] = None
    step_count: int = 0
    ingredient_count: int = 0
    processing_status: ProcessingStatus
    processing_stage_message: Optional[str] = None
    processing_progress: int = 0
    error_message: Optional[str] = None
    created_at: str
    updated_at: str
    is_sample: bool = False


class StatusResponse(BaseModel):
    recipe_id: str
    processing_status: ProcessingStatus
    processing_stage_message: Optional[str] = None
    processing_progress: int = 0
    error_message: Optional[str] = None
    updated_at: str
    can_retry: bool = False
    source_video_key: Optional[str] = None


# ---- Upload & Recipe Creation Requests ----

class PresignUploadRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=120)
    size_bytes: int = Field(ge=1)


class PresignUploadResponse(BaseModel):
    recipe_id: str
    object_key: str
    upload_url: str
    method: Literal["PUT"] = "PUT"
    headers: dict[str, str] = Field(default_factory=dict)
    expires_in_seconds: int
    storage_backend: Literal["local", "s3"]


class CreateRecipeRequest(BaseModel):
    recipe_id: str = Field(min_length=4, max_length=80)
    object_key: str = Field(min_length=1, max_length=512)
    original_filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(default="video/mp4", max_length=120)
    size_bytes: Optional[int] = Field(default=None, ge=1)
    title_hint: Optional[str] = Field(default=None, max_length=160)
    language_hint: Optional[str] = Field(default="Hindi / Hinglish", max_length=80)
    servings_hint: Optional[int] = Field(default=None, ge=1, le=100)


# ---- Live Cooking Assistant Schemas ----

class CookingAssessment(str, Enum):
    UNDERCooked = "undercooked"
    ON_TRACK = "on_track"
    READY = "ready"
    OVERCOOKED = "overcooked"
    UNCERTAIN = "uncertain"


class CookingCheckRequest(BaseModel):
    recipe_id: str
    step_number: int = Field(ge=1)
    image_base64: str = Field(min_length=20)
    image_mime_type: str = Field(default="image/jpeg")
    current_state: CookingState = CookingState.IN_PROGRESS
    consecutive_ready_count: int = Field(default=0, ge=0, le=20)
    previous_observations: list[str] = Field(default_factory=list, max_length=5)
    user_note: Optional[str] = Field(default=None, max_length=500)


class CookingVisualAnalysis(BaseModel):
    """Structured output expected from Gemini Live Cooking Check."""

    cooking_area_visible: bool
    stage_can_be_assessed: bool
    detected_observations: list[str] = Field(default_factory=list)
    matches_expected_step: Optional[bool] = None
    assessment: Literal["undercooked", "on_track", "ready", "overcooked", "uncertain"] = "uncertain"
    recommended_next_action: str
    confidence: ConfidenceLevel = ConfidenceLevel.UNKNOWN
    needs_another_image: bool = True
    camera_adjustment_hint: Optional[str] = None
    recovery_suggestion: Optional[str] = None
    safety_note: Optional[str] = None


class CookingCheckResponse(BaseModel):
    recipe_id: str
    step_number: int
    analysis: CookingVisualAnalysis
    suggested_state: CookingState
    consecutive_ready_count: int
    advance_recommendation: Literal["stay", "confirm_before_advancing", "address_issue"]
    requires_user_confirmation: bool = True
    model_used: str


class CookingFeedbackRequest(BaseModel):
    recipe_id: str
    step_number: int = Field(ge=1)
    issue_type: Optional[str] = Field(default=None, max_length=80)
    manual_description: str = Field(min_length=2, max_length=1000)


class CookingFeedbackResponse(BaseModel):
    recipe_id: str
    step_number: int
    guidance: str
    likely_issue: Optional[str] = None
    suggested_actions: list[str] = Field(default_factory=list)
    safety_note: Optional[str] = None
    source: Literal["gemini", "rule_based_guide"]
    model_used: Optional[str] = None


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    language: Literal["en-IN", "hi-IN"] = "en-IN"


# ---- Serving Scaling Schema ----

class ScaledIngredient(BaseModel):
    ingredient_id: str
    name: str
    original_quantity: Optional[float] = None
    scaled_quantity: Optional[float] = None
    unit: Optional[str] = None
    original_spoken_description: str
    is_scaled: bool
    scaling_note: Optional[str] = None
    provenance: ProvenanceLabel
    beginner_suggestion: Optional[BeginnerSuggestion] = None


class HealthResponse(BaseModel):
    status: str = "ok"
    app: str = "Andaaz Se"
    storage_backend: str
    repository_backend: str
    gemini_configured: bool
    ffmpeg_available: bool
    models: dict[str, str]
