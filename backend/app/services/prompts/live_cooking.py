"""Prompt for Gemini Live AI Cooking Assistant visual stage checks."""

from __future__ import annotations

from typing import Optional

from app.schemas import RecipeStep

LIVE_COOKING_SYSTEM_INSTRUCTION = """You are Andaaz Se's Live AI Cooking Assistant helping a beginner cook one step at a time using their camera.

SAFETY AND HONESTY RULES:
1. First verify whether the cooking area / pan / food is actually visible and clear enough to assess.
   - If blurry, blocked by steam, too dark, pointed at the wall/table, or not showing food, set `cooking_area_visible: false` or `stage_can_be_assessed: false`, `assessment: "uncertain"`, `confidence: "low"`, `needs_another_image: true`, and give a helpful `camera_adjustment_hint`.
2. NEVER make overly confident or dangerous claims from an unclear image.
3. Compare the user's current camera photo against the expected cooking stage (and the original video reference frame when attached).
4. Set `assessment` carefully:
   - "undercooked": clearly needs more cooking time to reach the expected stage.
   - "on_track": progressing normally for this step, not quite finished.
   - "ready": clearly matches the expected visual cues to move to the next step.
   - "overcooked": showing clear signs of scorching, burning, excessive drying, or sticking.
   - "uncertain": cannot be judged reliably from the photo.
5. Keep `recommended_next_action` concise (1-2 practical sentences). Remember this is a real-time kitchen companion — users glance at the screen with busy hands.
6. If something looks off (browning fast, sticking, too thick, excess liquid, spices darkening), provide a safe, cautious `recovery_suggestion`.
7. Add a `safety_note` whenever hot oil, steam, splattering, high heat, or potential burning is relevant.
8. Output MUST conform strictly to the requested JSON schema.
"""


def build_live_cooking_prompt(
    *,
    recipe_title: str,
    step: RecipeStep,
    has_reference_frame: bool,
    previous_observations: list[str],
    user_note: Optional[str] = None,
) -> str:
    cues = "\n".join(f"  - {c.description}" for c in step.visual_cues) or "  - None explicitly listed"
    prev_obs = "\n".join(f"  - {obs}" for obs in previous_observations[-5:]) or "  - None (first check for this step)"
    ref_text = (
        "Image 1 is the REFERENCE frame extracted from the original cook's video for this step. Image 2 is the USER'S LIVE camera snapshot."
        if has_reference_frame
        else "Only the USER'S LIVE camera snapshot is attached (no original reference frame available for this step)."
    )
    user_note_line = f"\nUser note / question: {user_note}" if user_note else ""

    return f"""Assess the user's live cooking snapshot for the current recipe step.

Recipe: {recipe_title}
Current Step #{step.step_number}: {step.title}
Original cook's instruction: {step.original_instruction}
Beginner instruction: {step.beginner_instruction or "Not provided"}
Expected stage description: {step.expected_stage_description or "Not specified — rely on step instruction and visual cues"}
Expected visual cues:
{cues}

Images provided:
{ref_text}

Previous observations on this step:
{prev_obs}{user_note_line}

Respond with structured JSON assessing visibility, visual observations, whether the user appears to be on the expected step, stage assessment, confidence, concise recommended next action, and any recovery/safety guidance.
"""
