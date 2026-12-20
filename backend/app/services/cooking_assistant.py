"""Deterministic cooking assistant logic: serving scaling, state machine, and recovery guide."""

from __future__ import annotations

from typing import Literal, Optional

from app.schemas import (
    ConfidenceLevel,
    CookingState,
    CookingVisualAnalysis,
    Ingredient,
    ScaledIngredient,
)

# Require repeated reliable "ready" checks before recommending advancing automatically.
READY_CONFIRMATIONS_REQUIRED = 2

COMMON_RECOVERY_GUIDE: dict[str, dict[str, object]] = {
    "onions_browning_fast": {
        "likely_issue": "Pan temperature is too high or onions lack enough moisture/fat.",
        "actions": [
            "Lower the heat immediately to low or medium-low.",
            "Add a splash (1–2 tablespoons) of warm water to lift browning bits and slow caramelization.",
            "Stir continuously and scrape the bottom of the pan so nothing chars.",
        ],
        "safety_note": "Add water slowly and stand back slightly — hot oil/pan may splatter steam.",
    },
    "gravy_too_thick": {
        "likely_issue": "Excess moisture evaporated during simmering or thickening ingredients settled.",
        "actions": [
            "Add warm water (or warm broth/milk if the recipe uses dairy) a little at a time while stirring.",
            "Reduce heat to low and simmer 1–2 minutes until the texture relaxes.",
            "Taste after adjusting liquid, since dilution can soften salt and spice intensity.",
        ],
        "safety_note": "Avoid pouring cold water aggressively into a vigorously boiling thick gravy to prevent splattering.",
    },
    "food_sticking": {
        "likely_issue": "Food is drying out, heat is too high, or the pan needed more stirring/fat.",
        "actions": [
            "Turn heat down to low.",
            "Add a small splash of warm water (for curries/masalas) to gently deglaze and release stuck bits.",
            "Avoid scraping aggressively if the stuck layer has already turned black/burnt — transfer unburnt food to a clean pan instead.",
        ],
        "safety_note": "Do not scrape burnt carbonized residue back into the dish; it turns the whole recipe bitter.",
    },
    "excess_liquid": {
        "likely_issue": "More water/liquid remained than needed for the target consistency.",
        "actions": [
            "Uncover the pan and simmer gently over medium to medium-low heat to evaporate excess water.",
            "Stir periodically so the bottom does not catch as it thickens.",
            "Pause before adding extra salt — flavors concentrate as liquid reduces.",
        ],
        "safety_note": "Watch for thicker bubbles splattering as liquid reduces.",
    },
    "spices_burning": {
        "likely_issue": "Dry ground spices hit oil that was too hot or stayed on high heat without moisture.",
        "actions": [
            "Pull the pan off the burner briefly and drop heat to the lowest setting.",
            "If spices are only darkening slightly, add a splash of water or tomatoes/onion base right away to cool the pan.",
            "If spices have turned dark black and smell acrid/burnt, discard that batch and restart the tempering safely — burnt spices cannot be fixed.",
        ],
        "safety_note": "Never pour water into deep smoking oil; use a small cautious splash only in shallow tadka/masala off the flame.",
    },
}


def format_quantity(value: float) -> str:
    rounded = round(value, 2)
    if abs(rounded - int(rounded)) < 0.01:
        return str(int(round(rounded)))
    return f"{rounded:.2f}".rstrip("0").rstrip(".")


def scale_ingredients(
    ingredients: list[Ingredient],
    original_servings: Optional[int],
    target_servings: int,
) -> list[ScaledIngredient]:
    """Deterministically scale only ingredients that have a known numeric quantity and unit."""
    can_scale_ratio = bool(original_servings and original_servings > 0 and target_servings > 0)
    ratio = (target_servings / original_servings) if can_scale_ratio else 1.0

    scaled: list[ScaledIngredient] = []
    for ing in ingredients:
        has_numeric = ing.original_quantity is not None and ing.original_quantity > 0 and bool(ing.unit)
        if has_numeric and can_scale_ratio:
            new_qty = round(ing.original_quantity * ratio, 2)
            scaled.append(
                ScaledIngredient(
                    ingredient_id=ing.ingredient_id,
                    name=ing.name,
                    original_quantity=ing.original_quantity,
                    scaled_quantity=new_qty,
                    unit=ing.unit,
                    original_spoken_description=ing.original_spoken_description,
                    is_scaled=True,
                    scaling_note=f"Scaled from {original_servings} to {target_servings} servings",
                    provenance=ing.provenance,
                    beginner_suggestion=ing.beginner_suggestion,
                )
            )
        else:
            if not has_numeric:
                note = "Qualitative or unspecified amount — adjust to taste (not scaled numerically)."
            else:
                note = "Original serving count is unknown — numeric quantity preserved as-is."
            scaled.append(
                ScaledIngredient(
                    ingredient_id=ing.ingredient_id,
                    name=ing.name,
                    original_quantity=ing.original_quantity,
                    scaled_quantity=None,
                    unit=ing.unit,
                    original_spoken_description=ing.original_spoken_description,
                    is_scaled=False,
                    scaling_note=note,
                    provenance=ing.provenance,
                    beginner_suggestion=ing.beginner_suggestion,
                )
            )
    return scaled


def evaluate_cooking_state(
    *,
    current_state: CookingState,
    consecutive_ready_count: int,
    analysis: CookingVisualAnalysis,
) -> tuple[CookingState, int, Literal["stay", "confirm_before_advancing", "address_issue"]]:
    """Deterministic state transition helper.

    Never automatically advances past a step based on a single positive AI response.
    """
    if current_state == CookingState.COMPLETED:
        return CookingState.COMPLETED, consecutive_ready_count, "stay"

    # Unclear camera view never triggers advancement or resets into a false alarm
    if not analysis.cooking_area_visible or not analysis.stage_can_be_assessed:
        return CookingState.IN_PROGRESS, 0, "stay"

    if analysis.assessment == "overcooked":
        return CookingState.NEEDS_ATTENTION, 0, "address_issue"

    if analysis.assessment == "ready":
        reliable = analysis.confidence in (ConfidenceLevel.HIGH, ConfidenceLevel.MEDIUM)
        new_count = consecutive_ready_count + (1 if reliable else 0)
        if new_count >= READY_CONFIRMATIONS_REQUIRED:
            return CookingState.READY_FOR_NEXT_STEP, new_count, "confirm_before_advancing"
        return CookingState.IN_PROGRESS, new_count, "stay"

    if analysis.assessment == "on_track":
        return CookingState.IN_PROGRESS, 0, "stay"

    if analysis.assessment == "undercooked":
        return CookingState.IN_PROGRESS, 0, "stay"

    return CookingState.IN_PROGRESS, 0, "stay"


def match_rule_based_recovery(issue_type: Optional[str], description: str) -> Optional[dict[str, object]]:
    """Return safe, deterministic recovery suggestions for common cooking issues."""
    if issue_type and issue_type in COMMON_RECOVERY_GUIDE:
        return {"key": issue_type, **COMMON_RECOVERY_GUIDE[issue_type]}

    text = description.lower()
    keyword_map: list[tuple[str, tuple[str, ...]]] = [
        ("spices_burning", ("spice", "masala burn", "burning spice", "jeera burn", "tadka burn", "jal gaya", "burnt spice")),
        ("onions_browning_fast", ("onion", "pyaz", "pyaaz", "browning too fast", "browning fast", "browned")),
        ("food_sticking", ("stick", "chipak", "bottom", "scorching", "pan bottom")),
        ("gravy_too_thick", ("too thick", "thick", "dry", "gaadha", "gaadi", "paste")),
        ("excess_liquid", ("too watery", "watery", "excess water", "excess liquid", "runny", "patla", "too much water")),
    ]
    for key, keywords in keyword_map:
        if any(kw in text for kw in keywords):
            return {"key": key, **COMMON_RECOVERY_GUIDE[key]}
    return None
