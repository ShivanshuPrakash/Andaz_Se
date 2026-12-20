"""End-to-end idempotent video-to-recipe processing pipeline."""

from __future__ import annotations

import logging
import tempfile
import uuid
from pathlib import Path
from typing import Optional

from app.config import Settings
from app.schemas import (
    BeginnerSuggestion,
    ConfidenceLevel,
    EvidencePassOutput,
    EvidencePassIngredientAction,
    ExplanationPassOutput,
    IngredientAction,
    IngredientVisualAnalysis,
    Ingredient,
    ProcessingStatus,
    ProvenanceLabel,
    Recipe,
    RecipeStep,
    SourceVideoInfo,
    TimeEstimate,
    VisualCue,
    utc_now_iso,
)
from app.services.gemini_service import GeminiService, GeminiServiceError
from app.services.repository import RecipeRepository
from app.services.storage import StorageAdapter
from app.services.transcribe_service import transcribe_audio
from app.services.video_processor import (
    ExtractedFrame,
    VideoProcessingError,
    extract_frames,
    process_video_file,
)

logger = logging.getLogger(__name__)


def _analyze_targeted_ingredient_actions(
    *,
    recipe_id: str,
    evidence: EvidencePassOutput,
    local_video: Path,
    work_dir: Path,
    duration_seconds: Optional[float],
    settings: Settings,
    storage: StorageAdapter,
    gemini: GeminiService,
) -> tuple[
    dict[tuple[int, int], IngredientVisualAnalysis],
    dict[tuple[int, int], tuple[ExtractedFrame, str]],
]:
    """Extract exact source frames around ingredient actions and validate them with Gemini."""
    analyses: dict[tuple[int, int], IngredientVisualAnalysis] = {}
    action_frames: dict[tuple[int, int], tuple[ExtractedFrame, str]] = {}

    for idx, ingredient in enumerate(evidence.ingredients):
        action_specs = ingredient.actions
        if not action_specs and ingredient.step_number is not None:
            action_specs = [
                EvidencePassIngredientAction(
                    step_number=ingredient.step_number,
                    original_spoken_description=ingredient.original_spoken_description,
                    audio_timestamp_sec=ingredient.audio_timestamp_sec,
                    visual_timestamp_sec=ingredient.visual_timestamp_sec,
                )
            ]

        for action_idx, action in enumerate(action_specs):
            step_number = action.step_number
            spoken_description = action.original_spoken_description
            audio_ts = action.audio_timestamp_sec
            visual_ts = action.visual_timestamp_sec

            candidate_ts = audio_ts if audio_ts is not None else visual_ts
            if candidate_ts is None or step_number is None:
                continue
            if duration_seconds is not None and (candidate_ts < 0 or candidate_ts > duration_seconds + 0.5):
                logger.warning(
                    "Skipping ingredient action %s: candidate timestamp %.1fs is outside video duration",
                    ingredient.name,
                    candidate_ts,
                )
                continue

            offsets = [-1.0, 0.0, 1.0]
            target_timestamps = sorted(
                {
                    round(
                        max(0.0, min(duration_seconds or candidate_ts + 1.0, candidate_ts + offset)),
                        2,
                    )
                    for offset in offsets
                }
            )
            frames: list[ExtractedFrame] = []
            analysis: Optional[IngredientVisualAnalysis] = None
            try:
                frames = extract_frames(
                    local_video,
                    work_dir / f"ingredient_{idx:02d}_action_{action_idx:02d}",
                    target_timestamps,
                    settings,
                )
                analysis = gemini.analyze_ingredient_action(
                    ingredient_name=ingredient.name,
                    original_spoken_description=spoken_description,
                    visual_timestamp_sec=candidate_ts,
                    frame_paths=[frame.path for frame in frames],
                    frame_timestamps=[frame.timestamp_sec for frame in frames],
                )
            except (VideoProcessingError, GeminiServiceError) as exc:
                logger.warning(
                    "Targeted ingredient frame search unavailable for %s action %d: %s",
                    ingredient.name,
                    action_idx,
                    exc,
                )

            if analysis is None:
                continue
            analyses[(idx, action_idx)] = analysis
            if not analysis.action_observed or analysis.best_frame_index is None:
                continue
            if analysis.best_frame_index >= len(frames):
                logger.warning(
                    "Gemini returned an invalid best frame index for ingredient %s",
                    ingredient.name,
                )
                continue

            selected = frames[analysis.best_frame_index]
            frame_key = storage.build_frame_key(
                recipe_id,
                f"ingredient_{idx:02d}_action_{action_idx:02d}_{selected.filename}",
            )
            storage.put_file(frame_key, selected.path, selected.content_type)
            action_frames[(idx, action_idx)] = (selected, frame_key)

    return analyses, action_frames


def merge_passes_into_recipe(
    *,
    recipe_id: str,
    existing_recipe: Optional[Recipe],
    evidence: EvidencePassOutput,
    explanation: ExplanationPassOutput,
    uploaded_frames: list[tuple[ExtractedFrame, str]],
    source_video: SourceVideoInfo,
    settings: Settings,
    language_hint: Optional[str] = None,
    servings_hint: Optional[int] = None,
    title_hint: Optional[str] = None,
    ingredient_visual_analyses: Optional[dict[int, IngredientVisualAnalysis]] = None,
    ingredient_action_frames: Optional[dict[int, tuple[ExtractedFrame, str]]] = None,
    ingredient_action_analyses: Optional[
        dict[tuple[int, int], IngredientVisualAnalysis]
    ] = None,
    targeted_ingredient_action_frames: Optional[
        dict[tuple[int, int], tuple[ExtractedFrame, str]]
    ] = None,
) -> Recipe:
    """Merge Pass 1 (evidence) and Pass 2 (beginner explanation) while keeping provenance strictly separate."""
    tip_by_name = {
        t.ingredient_name.strip().lower(): t
        for t in explanation.ingredient_suggestions
        if t.ingredient_name and (t.suggestion_text or t.estimated_quantity is not None)
    }
    step_exp_by_num = {s.step_number: s for s in explanation.steps}

    # Build ingredients — Pass 1 values are NEVER overwritten by Pass 2
    ingredients: list[Ingredient] = []
    for raw_ing in evidence.ingredients:
        # Enforce strict rule: Pass 1 must not disguise AI suggestions as evidence
        prov = raw_ing.provenance
        if prov == ProvenanceLabel.AI_SUGGESTION:
            prov = ProvenanceLabel.UNCERTAIN

        has_numeric = (
            raw_ing.original_quantity is not None
            and raw_ing.original_quantity > 0
            and bool(raw_ing.unit and raw_ing.unit.strip())
        )
        suggestion_obj: Optional[BeginnerSuggestion] = None
        tip = tip_by_name.get(raw_ing.name.strip().lower())
        if tip:
            parts = []
            if tip.suggestion_text:
                parts.append(tip.suggestion_text)
            elif tip.estimated_quantity is not None:
                unit_str = f" {tip.estimated_unit}" if tip.estimated_unit else ""
                parts.append(f"Suggested starting point: ~{tip.estimated_quantity}{unit_str} (adjust to taste).")
            if parts:
                suggestion_obj = BeginnerSuggestion(
                    text=" ".join(parts),
                    estimated_quantity=tip.estimated_quantity,
                    estimated_unit=tip.estimated_unit,
                    rationale=tip.rationale,
                )

        ingredients.append(
            Ingredient(
                ingredient_id=f"ing_{uuid.uuid4().hex[:8]}",
                name=raw_ing.name.strip(),
                original_quantity=raw_ing.original_quantity if raw_ing.original_quantity is not None else None,
                unit=raw_ing.unit.strip() if raw_ing.unit else None,
                original_spoken_description=raw_ing.original_spoken_description.strip(),
                provenance=prov,
                confidence=raw_ing.confidence,
                is_scalable=has_numeric,
                uncertainty_note=raw_ing.uncertainty_note,
                beginner_suggestion=suggestion_obj,
                category=raw_ing.category,
            )
        )

    # Build steps linked to actual extracted frames
    steps: list[RecipeStep] = []
    frame_lookup = {frame.index: (frame, key) for frame, key in uploaded_frames}
    cover_frame_key: Optional[str] = uploaded_frames[0][1] if uploaded_frames else None
    if len(uploaded_frames) >= 2:
        # Use a late-middle frame (often the finished/simmering dish) as cover if available
        cover_frame_key = uploaded_frames[min(len(uploaded_frames) - 1, max(1, int(len(uploaded_frames) * 0.8)))][1]

    for idx, raw_step in enumerate(evidence.steps):
        prov = raw_step.provenance
        if prov == ProvenanceLabel.AI_SUGGESTION:
            prov = ProvenanceLabel.UNCERTAIN

        matched_frame: Optional[tuple[ExtractedFrame, str]] = None
        if raw_step.frame_index is not None and raw_step.frame_index in frame_lookup:
            matched_frame = frame_lookup[raw_step.frame_index]
        elif raw_step.start_timestamp_sec is not None and uploaded_frames:
            matched_frame = min(
                uploaded_frames,
                key=lambda pair: abs(pair[0].timestamp_sec - raw_step.start_timestamp_sec),
            )

        elif uploaded_frames:
            # Assign closest proportional frame ONLY if we have frames, leaving start_timestamp_sec truthful
            fallback_idx = min(len(uploaded_frames) - 1, int(idx * len(uploaded_frames) / max(1, len(evidence.steps))))
            matched_frame = uploaded_frames[fallback_idx]

        frame_key = matched_frame[1] if matched_frame else None
        frame_ts = matched_frame[0].timestamp_sec if matched_frame else None

        exp = step_exp_by_num.get(raw_step.step_number)
        visual_cues = [
            VisualCue(
                description=cue,
                provenance=ProvenanceLabel.SEEN_IN_VIDEO if prov != ProvenanceLabel.SAID_BY_COOK else ProvenanceLabel.SAID_BY_COOK,
                confidence=raw_step.confidence if raw_step.confidence != ConfidenceLevel.UNKNOWN else ConfidenceLevel.MEDIUM,
            )
            for cue in raw_step.cooking_cues
        ]

        steps.append(
            RecipeStep(
                step_number=raw_step.step_number,
                title=raw_step.title.strip(),
                original_instruction=raw_step.original_instruction.strip(),
                beginner_instruction=exp.beginner_instruction if exp else None,
                start_timestamp_sec=raw_step.start_timestamp_sec,
                end_timestamp_sec=raw_step.end_timestamp_sec,
                frame_key=frame_key,
                frame_timestamp_sec=frame_ts,
                visual_observations=raw_step.visual_observations,
                visual_cues=visual_cues,
                expected_stage_description=exp.expected_stage_description if exp else None,
                provenance=prov,
                confidence=raw_step.confidence,
                uncertainty_note=raw_step.uncertainty_note,
                beginner_tips=exp.beginner_tips if exp else [],
                common_mistakes=exp.common_mistakes if exp else [],
                recovery_guidance=exp.recovery_guidance if exp else [],
                key_terms=exp.key_terms if exp else [],
            )
        )

    visual_analyses = ingredient_visual_analyses or {}
    action_frames = ingredient_action_frames or {}
    targeted_visual_analyses = ingredient_action_analyses or {}
    targeted_action_frames = targeted_ingredient_action_frames or {}

    # Attach targeted visual evidence only when Gemini confirms the action in the exact frame.
    for idx, raw_ing in enumerate(evidence.ingredients):
        action_frame = action_frames.get(idx)
        visual = visual_analyses.get(idx) if action_frame else None
        visual_observation = visual.action_description if visual and visual.action_observed else None
        quantity_assessment = visual.quantity_assessment if visual and visual.action_observed else "not_measurable"
        quantity_estimate = visual.quantity_estimate if visual and visual.action_observed else None
        quantity_min = visual.quantity_range_min if visual and visual.action_observed else None
        quantity_max = visual.quantity_range_max if visual and visual.action_observed else None
        quantity_unit = visual.quantity_unit if visual and visual.action_observed else None
        quantity_confidence = visual.confidence if visual and visual.action_observed else ConfidenceLevel.UNKNOWN
        quantity_uncertainty = (
            visual.uncertainty_note
            if visual and visual.action_observed
            else ("Not measurable from video." if raw_ing.visual_timestamp_sec is not None else None)
        )

        ingredients[idx].step_number = raw_ing.step_number
        ingredients[idx].audio_timestamp_sec = raw_ing.audio_timestamp_sec
        ingredients[idx].visual_timestamp_sec = raw_ing.visual_timestamp_sec
        ingredients[idx].visual_observation = visual_observation
        ingredients[idx].visual_quantity_assessment = quantity_assessment
        ingredients[idx].visual_quantity_estimate = quantity_estimate
        ingredients[idx].visual_quantity_range_min = quantity_min
        ingredients[idx].visual_quantity_range_max = quantity_max
        ingredients[idx].visual_quantity_unit = quantity_unit
        ingredients[idx].visual_quantity_confidence = quantity_confidence
        ingredients[idx].visual_quantity_uncertainty = quantity_uncertainty
        if action_frame:
            ingredients[idx].action_frame_key = action_frame[1]
            ingredients[idx].action_frame_timestamp_sec = action_frame[0].timestamp_sec

        action_specs = raw_ing.actions
        if not action_specs and raw_ing.step_number is not None:
            action_specs = [
                EvidencePassIngredientAction(
                    step_number=raw_ing.step_number,
                    original_spoken_description=raw_ing.original_spoken_description,
                    audio_timestamp_sec=raw_ing.audio_timestamp_sec,
                    visual_timestamp_sec=raw_ing.visual_timestamp_sec,
                )
            ]

        ingredient_actions: list[IngredientAction] = []
        for action_idx, action in enumerate(action_specs):
            targeted_frame = targeted_action_frames.get((idx, action_idx))
            targeted_visual = (
                targeted_visual_analyses.get((idx, action_idx))
                if targeted_frame
                else None
            )
            action_observed = bool(targeted_visual and targeted_visual.action_observed)
            quantity_assessment = (
                targeted_visual.quantity_assessment
                if targeted_visual and action_observed
                else "not_measurable"
            )
            ingredient_actions.append(
                IngredientAction(
                    step_number=action.step_number,
                    original_spoken_description=action.original_spoken_description,
                    audio_timestamp_sec=action.audio_timestamp_sec,
                    visual_timestamp_sec=(
                        targeted_frame[0].timestamp_sec
                        if targeted_frame
                        else action.visual_timestamp_sec
                    ),
                    action_frame_key=targeted_frame[1] if targeted_frame else None,
                    action_frame_timestamp_sec=(
                        targeted_frame[0].timestamp_sec if targeted_frame else None
                    ),
                    visual_observation=(
                        targeted_visual.action_description
                        if targeted_visual and action_observed
                        else None
                    ),
                    visual_quantity_assessment=quantity_assessment,
                    visual_quantity_estimate=(
                        targeted_visual.quantity_estimate
                        if targeted_visual and action_observed
                        else None
                    ),
                    visual_quantity_range_min=(
                        targeted_visual.quantity_range_min
                        if targeted_visual and action_observed
                        else None
                    ),
                    visual_quantity_range_max=(
                        targeted_visual.quantity_range_max
                        if targeted_visual and action_observed
                        else None
                    ),
                    visual_quantity_unit=(
                        targeted_visual.quantity_unit
                        if targeted_visual and action_observed
                        else None
                    ),
                    visual_quantity_confidence=(
                        targeted_visual.confidence
                        if targeted_visual and action_observed
                        else ConfidenceLevel.UNKNOWN
                    ),
                    visual_quantity_uncertainty=(
                        targeted_visual.uncertainty_note
                        if targeted_visual and action_observed
                        else (
                            "Not measurable from video."
                            if action.visual_timestamp_sec is not None or action.audio_timestamp_sec is not None
                            else None
                        )
                    ),
                )
            )

        ingredients[idx].actions = ingredient_actions
        if raw_ing.actions and ingredient_actions:
            first_action = ingredient_actions[0]
            ingredients[idx].step_number = first_action.step_number
            ingredients[idx].audio_timestamp_sec = first_action.audio_timestamp_sec
            ingredients[idx].visual_timestamp_sec = first_action.visual_timestamp_sec
            ingredients[idx].action_frame_key = first_action.action_frame_key
            ingredients[idx].action_frame_timestamp_sec = first_action.action_frame_timestamp_sec
            ingredients[idx].visual_observation = first_action.visual_observation
            ingredients[idx].visual_quantity_assessment = first_action.visual_quantity_assessment
            ingredients[idx].visual_quantity_estimate = first_action.visual_quantity_estimate
            ingredients[idx].visual_quantity_range_min = first_action.visual_quantity_range_min
            ingredients[idx].visual_quantity_range_max = first_action.visual_quantity_range_max
            ingredients[idx].visual_quantity_unit = first_action.visual_quantity_unit
            ingredients[idx].visual_quantity_confidence = first_action.visual_quantity_confidence
            ingredients[idx].visual_quantity_uncertainty = first_action.visual_quantity_uncertainty
        elif not raw_ing.actions:
            ingredients[idx].actions = [
                IngredientAction(
                    step_number=ingredients[idx].step_number or 1,
                    original_spoken_description=ingredients[idx].original_spoken_description,
                    audio_timestamp_sec=ingredients[idx].audio_timestamp_sec,
                    visual_timestamp_sec=ingredients[idx].visual_timestamp_sec,
                    action_frame_key=ingredients[idx].action_frame_key,
                    action_frame_timestamp_sec=ingredients[idx].action_frame_timestamp_sec,
                    visual_observation=ingredients[idx].visual_observation,
                    visual_quantity_assessment=ingredients[idx].visual_quantity_assessment,
                    visual_quantity_estimate=ingredients[idx].visual_quantity_estimate,
                    visual_quantity_range_min=ingredients[idx].visual_quantity_range_min,
                    visual_quantity_range_max=ingredients[idx].visual_quantity_range_max,
                    visual_quantity_unit=ingredients[idx].visual_quantity_unit,
                    visual_quantity_confidence=ingredients[idx].visual_quantity_confidence,
                    visual_quantity_uncertainty=ingredients[idx].visual_quantity_uncertainty,
                )
            ]

    # Time provenance: prefer Pass 1 evidence, fall back to clearly labeled AI estimate
    if evidence.prep_time_minutes is not None:
        prep_time = TimeEstimate(
            minutes=evidence.prep_time_minutes,
            display=f"~{evidence.prep_time_minutes} min",
            provenance=evidence.time_provenance if evidence.time_provenance != ProvenanceLabel.AI_SUGGESTION else ProvenanceLabel.UNCERTAIN,
            note="Supported by video evidence.",
        )
    elif explanation.estimated_prep_time_minutes is not None:
        prep_time = TimeEstimate(
            minutes=explanation.estimated_prep_time_minutes,
            display=f"~{explanation.estimated_prep_time_minutes} min (est.)",
            provenance=ProvenanceLabel.AI_SUGGESTION,
            note="AI beginner estimate — not explicitly stated by the cook.",
        )
    else:
        prep_time = TimeEstimate(provenance=ProvenanceLabel.UNCERTAIN, note="Not specified in the video.")

    if evidence.cook_time_minutes is not None:
        cook_time = TimeEstimate(
            minutes=evidence.cook_time_minutes,
            display=f"~{evidence.cook_time_minutes} min",
            provenance=evidence.time_provenance if evidence.time_provenance != ProvenanceLabel.AI_SUGGESTION else ProvenanceLabel.UNCERTAIN,
            note="Supported by video evidence.",
        )
    elif explanation.estimated_cook_time_minutes is not None:
        cook_time = TimeEstimate(
            minutes=explanation.estimated_cook_time_minutes,
            display=f"~{explanation.estimated_cook_time_minutes} min (est.)",
            provenance=ProvenanceLabel.AI_SUGGESTION,
            note="AI beginner estimate — not explicitly stated by the cook.",
        )
    else:
        cook_time = TimeEstimate(provenance=ProvenanceLabel.UNCERTAIN, note="Not specified in the video.")

    original_servings = evidence.original_servings
    servings_prov = evidence.servings_provenance
    if original_servings is None and servings_hint is not None:
        original_servings = servings_hint
        servings_prov = ProvenanceLabel.UNCERTAIN

    title = (evidence.recipe_name or title_hint or (existing_recipe.title if existing_recipe else "Traditional Recipe")).strip()
    description = (evidence.description or (existing_recipe.description if existing_recipe else "")).strip()

    return Recipe(
        recipe_id=recipe_id,
        title=title,
        description=description,
        beginner_overview=explanation.beginner_overview,
        language=evidence.detected_language or language_hint or (existing_recipe.language if existing_recipe else "Hindi / Hinglish"),
        original_servings=original_servings,
        servings_provenance=servings_prov,
        preparation_time=prep_time,
        cooking_time=cook_time,
        cover_frame_key=cover_frame_key,
        ingredients=ingredients,
        steps=steps,
        source_video=source_video,
        transcript_summary=evidence.transcript_summary,
        transcript_reliability=evidence.transcript_reliability,
        overall_uncertainties=evidence.overall_uncertainties,
        general_beginner_notes=explanation.general_beginner_notes,
        created_at=existing_recipe.created_at if existing_recipe else utc_now_iso(),
        updated_at=utc_now_iso(),
        processing_status=ProcessingStatus.READY,
        processing_stage_message="Recipe book is ready!",
        processing_progress=100,
        error_message=None,
        is_sample=False,
        ai_models_used={
            "evidence_extraction": settings.gemini_model_evidence,
            "beginner_explanation": settings.gemini_model_explanation,
            "live_cooking": settings.gemini_model_live_cooking,
        },
    )


def run_recipe_processing_pipeline(
    *,
    recipe_id: str,
    object_key: str,
    settings: Settings,
    storage: StorageAdapter,
    repository: RecipeRepository,
    gemini: Optional[GeminiService] = None,
    event_id: Optional[str] = None,
    force_retry: bool = False,
) -> Recipe:
    """Execute full video processing pipeline safely and idempotently."""
    gemini_svc = gemini or GeminiService(settings)

    if event_id and not force_retry:
        claimed = repository.try_claim_processing(recipe_id, event_id)
        if not claimed:
            existing = repository.get_recipe(recipe_id)
            if existing:
                logger.info("Duplicate or already-processing event skipped for recipe %s", recipe_id)
                return existing
            raise RuntimeError(f"Recipe {recipe_id} could not be claimed for processing.")

    existing = repository.get_recipe(recipe_id)
    title_hint = existing.title if existing and existing.title != "Untitled Recipe" else None
    language_hint = existing.language if existing else None
    servings_hint = existing.original_servings if existing else None
    orig_filename = existing.source_video.original_filename if existing and existing.source_video else Path(object_key).name
    content_type = existing.source_video.content_type if existing and existing.source_video else "video/mp4"
    size_bytes = existing.source_video.size_bytes if existing and existing.source_video else None

    try:
        repository.update_status(
            recipe_id,
            ProcessingStatus.PROCESSING_VIDEO,
            stage_message="Downloading video and extracting representative frames with FFmpeg...",
            progress=20,
        )

        if not storage.object_exists(object_key):
            raise FileNotFoundError(f"Uploaded video object not found in storage: {object_key}")

        with tempfile.TemporaryDirectory(prefix=f"andaaz_{recipe_id}_") as tmp_dir_str:
            tmp_dir = Path(tmp_dir_str)
            local_video = tmp_dir / Path(object_key).name
            storage.download_to_file(object_key, local_video)

            assets = process_video_file(local_video, tmp_dir / "processed", settings)
            transcript_text: Optional[str] = None
            if (
                settings.use_transcribe
                and settings.storage_backend == "s3"
                and assets.metadata.has_audio
                and assets.audio_path is not None
            ):
                repository.update_status(
                    recipe_id,
                    ProcessingStatus.PROCESSING_VIDEO,
                    stage_message="Transcribing audio with Amazon Transcribe...",
                    progress=35,
                )
                try:
                    transcript_text = transcribe_audio(
                        audio_path=assets.audio_path,
                        recipe_id=recipe_id,
                        language_hint=language_hint,
                        settings=settings,
                        storage=storage,
                    )
                except Exception as exc:
                    logger.warning(
                        "Amazon Transcribe failed for recipe %s; continuing without transcript: %s",
                        recipe_id,
                        exc,
                    )

            # Upload extracted actual frames to private storage (S3 or local)
            uploaded_frames: list[tuple[ExtractedFrame, str]] = []
            for frame in assets.frames:
                frame_key = storage.build_frame_key(recipe_id, frame.filename)
                storage.put_file(frame_key, frame.path, frame.content_type)
                uploaded_frames.append((frame, frame_key))

            repository.update_status(
                recipe_id,
                ProcessingStatus.EXTRACTING_STEPS,
                stage_message=f"Extracted {len(uploaded_frames)} frames. Analyzing audio and visual evidence with Gemini (Pass 1)...",
                progress=50,
            )

            evidence = gemini_svc.extract_recipe_evidence(
                frame_paths=[f.path for f, _ in uploaded_frames],
                frame_timestamps=[f.timestamp_sec for f, _ in uploaded_frames],
                audio_path=assets.audio_path,
                audio_mime_type=assets.audio_mime_type,
                has_audio=assets.metadata.has_audio,
                video_duration_sec=assets.metadata.duration_seconds,
                title_hint=title_hint,
                language_hint=language_hint,
                servings_hint=servings_hint,
                transcript_text=transcript_text,
            )

            repository.update_status(
                recipe_id,
                ProcessingStatus.EXTRACTING_STEPS,
                stage_message="Locating exact ingredient actions and validating visible quantities...",
                progress=65,
            )
            ingredient_action_analyses, targeted_ingredient_action_frames = _analyze_targeted_ingredient_actions(
                recipe_id=recipe_id,
                evidence=evidence,
                local_video=local_video,
                work_dir=tmp_dir / "ingredient_actions",
                duration_seconds=assets.metadata.duration_seconds,
                settings=settings,
                storage=storage,
                gemini=gemini_svc,
            )

            repository.update_status(
                recipe_id,
                ProcessingStatus.GENERATING_RECIPE,
                stage_message="Generating beginner-friendly instructions, cues, and recovery tips (Pass 2)...",
                progress=80,
            )

            explanation = gemini_svc.generate_beginner_explanation(evidence)

            source_video = SourceVideoInfo(
                object_key=object_key,
                original_filename=orig_filename,
                content_type=content_type,
                size_bytes=size_bytes or local_video.stat().st_size,
                duration_seconds=assets.metadata.duration_seconds,
                width=assets.metadata.width,
                height=assets.metadata.height,
                has_audio=assets.metadata.has_audio,
                frame_count_extracted=len(uploaded_frames),
            )

            recipe = merge_passes_into_recipe(
                recipe_id=recipe_id,
                existing_recipe=existing,
                evidence=evidence,
                explanation=explanation,
                uploaded_frames=uploaded_frames,
                source_video=source_video,
                settings=settings,
                language_hint=language_hint,
                servings_hint=servings_hint,
                title_hint=title_hint,
                ingredient_action_analyses=ingredient_action_analyses,
                targeted_ingredient_action_frames=targeted_ingredient_action_frames,
            )

            recipe_json_key = storage.build_recipe_json_key(recipe_id)
            storage.put_bytes(
                recipe_json_key,
                recipe.model_dump_json(indent=2).encode("utf-8"),
                "application/json",
            )
            repository.save_recipe(recipe, recipe_json_key=recipe_json_key)
            if event_id:
                repository.mark_event_processed(recipe_id, event_id)
            return recipe

    except (VideoProcessingError, GeminiServiceError, FileNotFoundError, Exception) as exc:
        error_msg = str(exc) or exc.__class__.__name__
        logger.exception("Processing failed for recipe %s: %s", recipe_id, error_msg)
        repository.update_status(
            recipe_id,
            ProcessingStatus.FAILED,
            stage_message="Processing stopped. Review the error below and retry.",
            progress=0,
            error_message=error_msg[:500],
        )
        raise
