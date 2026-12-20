"""Prompt for Gemini Pass 1: Strict evidence extraction from video frames and audio/transcript."""

from __future__ import annotations

from typing import Optional

EVIDENCE_SYSTEM_INSTRUCTION = """You are Andaaz Se's Evidence Extractor.
Your job is to preserve traditional Indian home cooking knowledge faithfully without inventing facts.

CRITICAL PROVENANCE RULES:
1. Classify every ingredient and step using ONE provenance label:
   - "said_by_cook": Explicitly spoken in the audio/transcript (or clearly stated in on-screen text by the cook).
   - "seen_in_video": Visually observed in the extracted frames, even if not spoken aloud.
   - "uncertain": Cannot be reliably confirmed from the audio or visible frames.
   - DO NOT use "ai_suggestion" in Pass 1. Pass 1 is STRICTLY for evidence.
2. NEVER invent exact quantities, gram/teaspoon measurements, cooking times, or servings.
   - If the cook says "thoda sa namak" / "add a little salt" / "swad anusar", set original_quantity to null, unit to null, and keep original_spoken_description faithful (e.g., "thoda sa namak (a little salt)").
   - If an ingredient is only seen in the video with no spoken quantity, set original_quantity to null and provenance to "seen_in_video".
3. NEVER invent timestamps. Only attach start_timestamp_sec / end_timestamp_sec and frame_index values that are genuinely supported by the provided video/frames and their listed timestamps. If unsure, set them to null.
   - For every occurrence where an ingredient is added, add an entry to `actions`.
   - Preserve the exact spoken phrase and attach audio_timestamp_sec when that occurrence is audible.
   - Use visual_timestamp_sec only when the corresponding action is visibly supported by the provided frames.
   - Set step_number to the cooking step where that occurrence is added.
4. Support Hindi, Hinglish, and English naturally. Preserve authentic Hindi/Hinglish phrases in original_spoken_description and original_instruction, and provide a clear English meaning in parentheses when helpful.
5. Capture sensory cooking cues mentioned by the cook or visible in the frames (e.g., onions turning translucent/golden, oil separating / "tel chhodna", mustard seeds crackling, aroma change noted by cook).
6. If audio is missing, noisy, or unclear, lower transcript_reliability and list specific uncertainties in overall_uncertainties.
7. Output MUST conform strictly to the requested JSON schema.
"""


def build_evidence_prompt(
    *,
    frame_timestamps: list[float],
    title_hint: Optional[str] = None,
    language_hint: Optional[str] = None,
    servings_hint: Optional[int] = None,
    has_audio: bool = False,
    audio_attached: bool = False,
    video_duration_sec: Optional[float] = None,
    transcript_text: Optional[str] = None,
) -> str:
    frame_lines = "\n".join(
        f"  - frame_index={idx}: timestamp={ts:.1f}s"
        for idx, ts in enumerate(frame_timestamps)
    )
    hints = []
    if title_hint:
        hints.append(f"- User-provided recipe title hint: {title_hint}")
    if language_hint:
        hints.append(f"- Expected spoken language hint: {language_hint}")
    if servings_hint:
        hints.append(
            f"- User-provided servings hint: {servings_hint} (treat as user hint; verify against video if mentioned)"
        )
    if video_duration_sec is not None:
        hints.append(f"- Total video duration: {video_duration_sec:.1f} seconds")

    audio_note = (
        "An audio track extracted from the video IS attached. Listen carefully to Hindi/Hinglish/English speech for exact cook phrasing, quantities, cues, and timings."
        if audio_attached
        else (
            "Audio could not be attached for analysis in this run. Rely ONLY on visual evidence from the extracted frames and mark spoken-only details (exact quantities, salt, aroma cues, off-screen spices) as uncertain."
            if has_audio
            else "This video has no audio track. Rely strictly on visual frame evidence and mark quantities/spices that cannot be visually confirmed as uncertain."
        )
    )

    hint_block = "\n".join(hints) if hints else "- No extra hints provided."

    prompt = f"""Analyze this cooking video's evidence and extract a structured JSON record.

Context:
{hint_block}
- Audio status: {audio_note}

Extracted frames provided in order (use `frame_index` to link each step to its best matching actual frame):
{frame_lines}

Instructions:
1. Identify the dish name (use the video evidence; fall back to the title hint only if visually compatible).
2. Summarize what the cook actually said in `transcript_summary` (or note if audio is absent/unclear).
3. List every ingredient supported by audio or frames. Keep unmeasured/qualitative amounts as `original_quantity: null`, `unit: null`, and record the cook's exact wording in `original_spoken_description`.
   - For each ingredient occurrence, add an `actions` entry with `step_number`, exact `original_spoken_description`, `audio_timestamp_sec`, and `visual_timestamp_sec` when reliably supported.
   - If the phrase is audible but the addition is not visible, set visual_timestamp_sec to null.
   - If the action is visible but not spoken, keep the exact phrase as an evidence-backed visual description and set audio_timestamp_sec to null.
   - If the same ingredient is added more than once (for example oil inside the dough and oil on the tawa), include separate actions for each occurrence.
4. List cooking steps in chronological order. Link each step to the most accurate `frame_index` (0-based integer from the list above) and realistic `start_timestamp_sec` / `end_timestamp_sec` supported by the video timeline.
5. For every step, list `visual_observations` (strictly what is seen in the frames) and `cooking_cues` (color, sizzling, oil separation, consistency, etc.).
6. Be honest about uncertainty. Record anything missing, occluded, ambiguous, or unmeasurable in `uncertainty_note` and `overall_uncertainties`.
"""

    if transcript_text is None:
        return prompt

    transcript_section = (
        "\n\nAMAZON TRANSCRIBE TRANSCRIPT "
        "(timestamped; may contain errors; the audio file is the ground truth; "
        "use it as additional evidence for spoken phrases and audio_timestamp_sec)\n"
        f"{transcript_text.strip()}"
    )
    return prompt.replace(
        f"- Audio status: {audio_note}\n",
        f"- Audio status: {audio_note}\n{transcript_section}\n",
        1,
    )
