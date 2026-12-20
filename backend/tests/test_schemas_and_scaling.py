"""Tests for deterministic serving scaling and strict Pass 1 / Pass 2 provenance separation."""

from app.config import Settings
from app.schemas import (
    ConfidenceLevel,
    EvidencePassIngredient,
    EvidencePassIngredientAction,
    EvidencePassOutput,
    EvidencePassStep,
    ExplanationPassIngredientTip,
    ExplanationPassOutput,
    ExplanationPassStep,
    Ingredient,
    IngredientVisualAnalysis,
    ProvenanceLabel,
    RecoveryTip,
    SourceVideoInfo,
)
from app.services.cooking_assistant import scale_ingredients
from app.services.pipeline import merge_passes_into_recipe
from app.services.video_processor import ExtractedFrame
from pathlib import Path


def test_serving_scaling_numeric_only_and_preserves_qualitative():
    ingredients = [
        Ingredient(
            ingredient_id="1",
            name="Toor dal",
            original_quantity=1.0,
            unit="cup",
            original_spoken_description="1 cup dal",
            provenance=ProvenanceLabel.SAID_BY_COOK,
            is_scalable=True,
        ),
        Ingredient(
            ingredient_id="2",
            name="Salt",
            original_quantity=None,
            unit=None,
            original_spoken_description="thoda sa namak (a little salt)",
            provenance=ProvenanceLabel.SAID_BY_COOK,
            is_scalable=False,
        ),
        Ingredient(
            ingredient_id="3",
            name="Hing",
            original_quantity=None,
            unit=None,
            original_spoken_description="a pinch",
            provenance=ProvenanceLabel.UNCERTAIN,
            is_scalable=False,
        ),
    ]

    scaled = scale_ingredients(ingredients, original_servings=4, target_servings=6)
    assert scaled[0].is_scaled is True
    assert scaled[0].scaled_quantity == 1.5
    assert scaled[1].is_scaled is False
    assert scaled[1].scaled_quantity is None
    assert "not scaled" in (scaled[1].scaling_note or "").lower()
    assert scaled[2].is_scaled is False
    assert scaled[2].original_spoken_description == "a pinch"


def test_serving_scaling_unknown_original_servings():
    ingredients = [
        Ingredient(
            ingredient_id="1",
            name="Ghee",
            original_quantity=2.0,
            unit="tbsp",
            original_spoken_description="2 tbsp ghee",
            provenance=ProvenanceLabel.SAID_BY_COOK,
            is_scalable=True,
        )
    ]
    scaled = scale_ingredients(ingredients, original_servings=None, target_servings=8)
    assert scaled[0].is_scaled is False
    assert scaled[0].scaled_quantity is None
    assert "unknown" in (scaled[0].scaling_note or "").lower()


def test_merge_passes_keeps_original_evidence_separate_from_ai_suggestions():
    settings = Settings(app_env="test")
    evidence = EvidencePassOutput(
        recipe_name="Aloo Jeera",
        original_servings=None,
        servings_provenance=ProvenanceLabel.UNCERTAIN,
        ingredients=[
            EvidencePassIngredient(
                name="Salt",
                original_quantity=None,
                unit=None,
                original_spoken_description="thoda sa namak",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.HIGH,
            ),
            EvidencePassIngredient(
                name="Mystery garnish",
                original_quantity=None,
                unit=None,
                original_spoken_description="sprinkled briefly off-focus",
                # Even if Pass 1 wrongly tries ai_suggestion, pipeline clamps it to uncertain
                provenance=ProvenanceLabel.AI_SUGGESTION,
                confidence=ConfidenceLevel.LOW,
            ),
        ],
        steps=[
            EvidencePassStep(
                step_number=1,
                title="Toast cumin",
                original_instruction="Jeera daalo jab tak chatakne lage",
                start_timestamp_sec=5.0,
                end_timestamp_sec=12.0,
                frame_index=0,
                visual_observations=["Cumin seeds sizzling in pan"],
                cooking_cues=["Crackling sound and light browning"],
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.HIGH,
            )
        ],
    )
    explanation = ExplanationPassOutput(
        beginner_overview="Simple dry potato stir-fry.",
        estimated_cook_time_minutes=20,
        ingredient_suggestions=[
            ExplanationPassIngredientTip(
                ingredient_name="Salt",
                suggestion_text="Try ~1/2 tsp to start.",
                estimated_quantity=0.5,
                estimated_unit="tsp",
            )
        ],
        steps=[
            ExplanationPassStep(
                step_number=1,
                beginner_instruction="Heat oil on medium-low and let cumin sizzle for 10 seconds.",
                expected_stage_description="Fragrant sizzling seeds, not dark brown.",
                beginner_tips=["Keep heat low so cumin does not burn."],
                recovery_guidance=[
                    RecoveryTip(issue="Burning cumin", suggestion="Remove pan from heat immediately.")
                ],
            )
        ],
    )

    frame = ExtractedFrame(index=0, timestamp_sec=5.2, path=Path("f0.jpg"), filename="frame_00.jpg")
    recipe = merge_passes_into_recipe(
        recipe_id="rec_test1",
        existing_recipe=None,
        evidence=evidence,
        explanation=explanation,
        uploaded_frames=[(frame, "frames/rec_test1/frame_00.jpg")],
        source_video=SourceVideoInfo(
            object_key="uploads/rec_test1/demo.mp4",
            original_filename="demo.mp4",
            content_type="video/mp4",
            frame_count_extracted=1,
        ),
        settings=settings,
    )

    salt = recipe.ingredients[0]
    assert salt.original_quantity is None
    assert salt.original_spoken_description == "thoda sa namak"
    assert salt.provenance == ProvenanceLabel.SAID_BY_COOK
    assert salt.beginner_suggestion is not None
    assert salt.beginner_suggestion.estimated_quantity == 0.5
    assert "estimate" in salt.beginner_suggestion.label.lower()

    # Pass 1 wrongly labeled AI_SUGGESTION must be downgraded to UNCERTAIN
    assert recipe.ingredients[1].provenance == ProvenanceLabel.UNCERTAIN

    # Cook time from Pass 2 must be labeled AI_SUGGESTION
    assert recipe.cooking_time.provenance == ProvenanceLabel.AI_SUGGESTION
    assert recipe.cooking_time.minutes == 20

    # Frame association preserved with real timestamp
    assert recipe.steps[0].frame_key == "frames/rec_test1/frame_00.jpg"
    assert recipe.steps[0].frame_timestamp_sec == 5.2
    assert recipe.steps[0].original_instruction == "Jeera daalo jab tak chatakne lage"
    assert recipe.steps[0].beginner_instruction is not None


def test_merge_attaches_only_exact_targeted_ingredient_action_frame():
    settings = Settings(app_env="test")
    evidence = EvidencePassOutput(
        recipe_name="Pyaaz ka Paratha",
        ingredients=[
            EvidencePassIngredient(
                name="Oil",
                original_spoken_description="thoda sa tel",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.HIGH,
                step_number=1,
                audio_timestamp_sec=5.5,
                visual_timestamp_sec=6.2,
            ),
            EvidencePassIngredient(
                name="Salt",
                original_spoken_description="namak",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.HIGH,
                step_number=1,
                visual_timestamp_sec=7.0,
            ),
        ],
        steps=[
            EvidencePassStep(
                step_number=1,
                title="Add oil",
                original_instruction="Thoda sa tel daalo",
                start_timestamp_sec=5.0,
                end_timestamp_sec=8.0,
                frame_index=0,
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.HIGH,
            )
        ],
    )
    explanation = ExplanationPassOutput(
        steps=[
            ExplanationPassStep(
                step_number=1,
                beginner_instruction="Add a small amount of oil.",
            )
        ]
    )
    representative = ExtractedFrame(
        index=0,
        timestamp_sec=5.0,
        path=Path("representative.jpg"),
        filename="representative.jpg",
    )
    action_frame = ExtractedFrame(
        index=0,
        timestamp_sec=6.2,
        path=Path("action.jpg"),
        filename="action.jpg",
    )
    analysis = IngredientVisualAnalysis(
        action_observed=True,
        action_description="Oil poured from a small bowl into the pan.",
        container_description="Small steel bowl",
        utensil_description="Spoon",
        pan_observation="Pan visible on the stove",
        quantity_assessment="range",
        quantity_range_min=1.0,
        quantity_range_max=2.0,
        quantity_unit="tbsp",
        confidence=ConfidenceLevel.MEDIUM,
        uncertainty_note="The fill level is approximate.",
        best_frame_index=0,
    )

    recipe = merge_passes_into_recipe(
        recipe_id="rec_test_action",
        existing_recipe=None,
        evidence=evidence,
        explanation=explanation,
        uploaded_frames=[(representative, "frames/rec_test_action/representative.jpg")],
        source_video=SourceVideoInfo(
            object_key="uploads/rec_test_action/demo.mp4",
            original_filename="demo.mp4",
            content_type="video/mp4",
            frame_count_extracted=1,
        ),
        settings=settings,
        ingredient_visual_analyses={0: analysis, 1: analysis},
        ingredient_action_frames={0: (action_frame, "frames/rec_test_action/action.jpg")},
    )

    oil = recipe.ingredients[0]
    assert oil.step_number == 1
    assert oil.audio_timestamp_sec == 5.5
    assert oil.visual_timestamp_sec == 6.2
    assert oil.action_frame_key == "frames/rec_test_action/action.jpg"
    assert oil.action_frame_timestamp_sec == 6.2
    assert oil.visual_quantity_assessment == "range"
    assert oil.visual_quantity_range_min == 1.0
    assert oil.visual_quantity_range_max == 2.0

    # A visual analysis without a targeted actual frame must not be trusted.
    salt = recipe.ingredients[1]
    assert salt.action_frame_key is None
    assert salt.visual_quantity_assessment == "not_measurable"
    assert salt.visual_quantity_uncertainty == "Not measurable from video."


def test_merge_preserves_multiple_ingredient_actions():
    settings = Settings(app_env="test")
    evidence = EvidencePassOutput(
        recipe_name="Pyaaz ka Paratha",
        ingredients=[
            EvidencePassIngredient(
                name="Oil",
                original_spoken_description="thoda sa tel",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.HIGH,
                actions=[
                    EvidencePassIngredientAction(
                        step_number=1,
                        original_spoken_description="thoda sa tel daalenge",
                        audio_timestamp_sec=10.0,
                    ),
                    EvidencePassIngredientAction(
                        step_number=4,
                        original_spoken_description="thoda sa tel lagayenge",
                        audio_timestamp_sec=59.0,
                    ),
                ],
            )
        ],
        steps=[
            EvidencePassStep(
                step_number=1,
                title="Knead",
                original_instruction="Aata goothen",
                provenance=ProvenanceLabel.SAID_BY_COOK,
            ),
            EvidencePassStep(
                step_number=4,
                title="Oil tawa",
                original_instruction="Tel lagayenge",
                provenance=ProvenanceLabel.SAID_BY_COOK,
            ),
        ],
    )
    explanation = ExplanationPassOutput(
        steps=[
            ExplanationPassStep(step_number=1, beginner_instruction="Knead."),
            ExplanationPassStep(step_number=4, beginner_instruction="Oil the tawa."),
        ]
    )
    action_frame = ExtractedFrame(
        index=0,
        timestamp_sec=59.2,
        path=Path("oil_tawa.jpg"),
        filename="oil_tawa.jpg",
    )
    analysis = IngredientVisualAnalysis(
        action_observed=True,
        action_description="Oil is spread on the paratha with a spoon.",
        quantity_assessment="not_measurable",
        confidence=ConfidenceLevel.MEDIUM,
        uncertainty_note="Not measurable from video.",
        best_frame_index=0,
    )

    recipe = merge_passes_into_recipe(
        recipe_id="rec_test_actions",
        existing_recipe=None,
        evidence=evidence,
        explanation=explanation,
        uploaded_frames=[],
        source_video=SourceVideoInfo(
            object_key="uploads/rec_test_actions/demo.mp4",
            original_filename="demo.mp4",
            content_type="video/mp4",
        ),
        settings=settings,
        ingredient_action_analyses={(0, 1): analysis},
        targeted_ingredient_action_frames={
            (0, 1): (action_frame, "frames/rec_test_actions/oil_tawa.jpg")
        },
    )

    oil = recipe.ingredients[0]
    assert len(oil.actions) == 2
    assert oil.actions[0].step_number == 1
    assert oil.actions[0].audio_timestamp_sec == 10.0
    assert oil.actions[0].action_frame_key is None
    assert oil.actions[1].step_number == 4
    assert oil.actions[1].audio_timestamp_sec == 59.0
    assert oil.actions[1].action_frame_key == "frames/rec_test_actions/oil_tawa.jpg"
    assert oil.actions[1].visual_timestamp_sec == 59.2
    assert oil.actions[1].visual_quantity_assessment == "not_measurable"
