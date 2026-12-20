"""Prompt for targeted Gemini vision analysis of one ingredient action."""

from __future__ import annotations

INGREDIENT_ACTION_SYSTEM_INSTRUCTION = """You are Andaaz Se's targeted ingredient-action visual analyst.

Inspect ONLY the provided real source-video frames around the stated visual timestamp.
Your job is to decide whether the named ingredient is visibly being added in the frames.

Rules:
1. Never infer an ingredient or quantity from a nearby but unrelated frame.
2. Describe only what is visible: pouring action, container, spoon, pan, and where the ingredient goes.
3. Estimate a quantity or range ONLY when the visible container/utensil and fill level support it.
4. If the quantity is not reliably measurable, set quantity_assessment to "not_measurable" and leave quantity fields null.
5. Never fabricate exact measurements. Use a range when a precise estimate is not supported.
6. Set best_frame_index to the 0-based index of the clearest frame showing the actual action.
7. If the action is not visible, set action_observed=false, quantity_assessment="not_measurable", and best_frame_index=null.
8. Output MUST conform strictly to the requested JSON schema.
"""


def build_ingredient_action_prompt(
    *,
    ingredient_name: str,
    original_spoken_description: str,
    visual_timestamp_sec: float,
    frame_timestamps: list[float],
) -> str:
    frame_lines = "\n".join(
        f"  - frame_index={idx}: timestamp={ts:.1f}s"
        for idx, ts in enumerate(frame_timestamps)
    )
    return f"""Analyze the exact ingredient action for "{ingredient_name}".

Original spoken wording: "{original_spoken_description}"
Expected visual timestamp: {visual_timestamp_sec:.1f}s

Frames provided in chronological order:
{frame_lines}

Determine:
- Whether the named ingredient is visibly being added.
- The visible pouring/action description.
- The container, spoon/utensil, and pan observation.
- Whether quantity can be estimated or safely expressed as a range.
- The clearest frame index showing the action.

Use "not_measurable" whenever the visual evidence does not support a quantity.
"""
