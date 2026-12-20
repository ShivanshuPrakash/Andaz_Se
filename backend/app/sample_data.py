"""Clearly labeled sample recipe for demonstrating Andaaz Se before uploading a real video."""

from __future__ import annotations

from app.schemas import (
    BeginnerSuggestion,
    ConfidenceLevel,
    GlossaryTerm,
    Ingredient,
    ProcessingStatus,
    ProvenanceLabel,
    Recipe,
    RecipeStep,
    RecoveryTip,
    TimeEstimate,
    VisualCue,
)

SAMPLE_RECIPE_ID = "sample-dadi-dal-tadka"


def build_sample_recipe() -> Recipe:
    """Return a clearly marked sample Dal Tadka recipe showcasing provenance and cues.

    NOTE: This is sample data for demonstration only (is_sample=True). No AI call or
    uploaded video frames are fabricated as coming from a real Gemini request.
    """
    return Recipe(
        recipe_id=SAMPLE_RECIPE_ID,
        title="Dadi's Yellow Dal Tadka (Sample Recipe)",
        description=(
            "A homestyle comforting toor dal tempered with ghee, cumin, garlic, and tomatoes. "
            "Included as a clearly labeled sample so you can explore provenance badges, serving "
            "scaling, and the live cooking assistant before uploading your own family video."
        ),
        beginner_overview=(
            "You boil the yellow dal gently until soft and creamy, mash it lightly, and then finish "
            "it with a hot aromatic tempering (tadka) of ghee, cumin, hing, garlic, onion, and tomato. "
            "Because this is a sample recipe, upload any real cooking video to see actual extracted frames."
        ),
        language="Hinglish",
        original_servings=4,
        servings_provenance=ProvenanceLabel.SAID_BY_COOK,
        preparation_time=TimeEstimate(
            minutes=10,
            display="~10 min (est.)",
            provenance=ProvenanceLabel.AI_SUGGESTION,
            note="Sample AI estimate — not explicitly timed by the cook.",
        ),
        cooking_time=TimeEstimate(
            minutes=25,
            display="~25 min (est.)",
            provenance=ProvenanceLabel.AI_SUGGESTION,
            note="Sample AI estimate — varies by pressure cooker and soaking time.",
        ),
        cover_frame_key=None,
        ingredients=[
            Ingredient(
                ingredient_id="sample-ing-1",
                name="Toor dal (split pigeon peas)",
                original_quantity=1,
                unit="cup",
                original_spoken_description="Ek katori toor dal (1 cup washed split pigeon peas)",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.HIGH,
                is_scalable=True,
                category="Legumes",
            ),
            Ingredient(
                ingredient_id="sample-ing-2",
                name="Water (for boiling dal)",
                original_quantity=3,
                unit="cups",
                original_spoken_description="Teen katori paani (3 cups water)",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.HIGH,
                is_scalable=True,
                category="Liquid",
            ),
            Ingredient(
                ingredient_id="sample-ing-3",
                name="Haldi (turmeric powder)",
                original_quantity=None,
                unit=None,
                original_spoken_description="Thodi si haldi (a little turmeric)",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.MEDIUM,
                is_scalable=False,
                uncertainty_note="Exact spoon size was not stated by the cook.",
                beginner_suggestion=BeginnerSuggestion(
                    text="Try 1/2 teaspoon turmeric as a gentle starting point for 1 cup dal.",
                    estimated_quantity=0.5,
                    estimated_unit="tsp",
                    rationale="Typical homestyle color without bitterness.",
                ),
                category="Spices",
            ),
            Ingredient(
                ingredient_id="sample-ing-4",
                name="Salt",
                original_quantity=None,
                unit=None,
                original_spoken_description="Namak swad anusar (salt to taste)",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.HIGH,
                is_scalable=False,
                uncertainty_note="Qualitative amount — cannot be scaled accurately.",
                beginner_suggestion=BeginnerSuggestion(
                    text="Start with 3/4 to 1 teaspoon before boiling, then adjust after adding tadka.",
                    estimated_quantity=1,
                    estimated_unit="tsp",
                    rationale="Easier to add more salt at the end than to fix oversalting.",
                ),
                category="Seasoning",
            ),
            Ingredient(
                ingredient_id="sample-ing-5",
                name="Desi ghee",
                original_quantity=2,
                unit="tbsp",
                original_spoken_description="Do bade chammach ghee (2 tablespoons ghee)",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.MEDIUM,
                is_scalable=True,
                category="Fat",
            ),
            Ingredient(
                ingredient_id="sample-ing-6",
                name="Jeera (cumin seeds)",
                original_quantity=1,
                unit="tsp",
                original_spoken_description="Ek chhota chammach jeera (1 teaspoon cumin seeds)",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.HIGH,
                is_scalable=True,
                category="Whole Spices",
            ),
            Ingredient(
                ingredient_id="sample-ing-7",
                name="Hing (asafoetida)",
                original_quantity=None,
                unit=None,
                original_spoken_description="Chutki bhar hing (a pinch of hing)",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.MEDIUM,
                is_scalable=False,
                uncertainty_note="Pinch size varies by cook and hing potency.",
                beginner_suggestion=BeginnerSuggestion(
                    text="Roughly 1/8 teaspoon if using standard compounded hing.",
                    rationale="Too much hing can make the dal taste slightly bitter.",
                ),
                category="Whole Spices",
            ),
            Ingredient(
                ingredient_id="sample-ing-8",
                name="Garlic cloves, finely chopped",
                original_quantity=4,
                unit="cloves",
                original_spoken_description="Seen added to the tadka pan (not counted aloud)",
                provenance=ProvenanceLabel.SEEN_IN_VIDEO,
                confidence=ConfidenceLevel.MEDIUM,
                is_scalable=True,
                uncertainty_note="Count estimated from sample visual observation.",
                category="Aromatics",
            ),
            Ingredient(
                ingredient_id="sample-ing-9",
                name="Onion, finely chopped",
                original_quantity=1,
                unit="medium",
                original_spoken_description="Ek pyaaz baarik kata hua (1 medium chopped onion)",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.HIGH,
                is_scalable=True,
                category="Produce",
            ),
            Ingredient(
                ingredient_id="sample-ing-10",
                name="Tomato, chopped",
                original_quantity=1,
                unit="medium",
                original_spoken_description="Ek tamatar (1 medium tomato)",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.HIGH,
                is_scalable=True,
                category="Produce",
            ),
            Ingredient(
                ingredient_id="sample-ing-11",
                name="Fresh coriander leaves",
                original_quantity=None,
                unit=None,
                original_spoken_description="Upar se hara dhaniya (fresh coriander to finish)",
                provenance=ProvenanceLabel.UNCERTAIN,
                confidence=ConfidenceLevel.LOW,
                is_scalable=False,
                uncertainty_note="Exact amount is left to preference.",
                category="Garnish",
            ),
        ],
        steps=[
            RecipeStep(
                step_number=1,
                title="Wash and simmer the dal",
                original_instruction="Dal ko achhe se dho kar teen katori paani, haldi aur namak daal kar naram hone tak paka lo.",
                beginner_instruction=(
                    "Rinse the toor dal under running water until the water looks mostly clear. "
                    "Pressure cook with 3 cups water, turmeric, and salt for about 3 whistles on medium heat "
                    "(or simmer covered in a heavy pot until grains crush effortlessly between two fingers)."
                ),
                start_timestamp_sec=None,
                end_timestamp_sec=None,
                visual_observations=[
                    "Dal grains should soften fully and blend into a golden, slightly thick liquid when stirred."
                ],
                visual_cues=[
                    VisualCue(
                        description="Bright yellow creamy broth with soft, collapsing lentils",
                        provenance=ProvenanceLabel.SEEN_IN_VIDEO,
                        confidence=ConfidenceLevel.MEDIUM,
                    )
                ],
                expected_stage_description="Soft, mashable yellow lentils suspended in a smooth lightly thick broth with no crunchy cores.",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.HIGH,
                beginner_tips=[
                    "Let pressure release naturally for 8–10 minutes so the dal finishes softening.",
                    "A few drops of oil in the cooker help prevent starchy foam from bubbling out.",
                ],
                common_mistakes=[
                    "Opening the cooker too early, leaving the dal gritty.",
                    "Using too little water and scorching the bottom.",
                ],
                recovery_guidance=[
                    RecoveryTip(
                        issue="Dal looks too thick",
                        suggestion="Stir in warm water a splash at a time and simmer 2 minutes until pourable.",
                    )
                ],
                key_terms=[
                    GlossaryTerm(
                        term="Haldi",
                        explanation="Ground turmeric powder, giving dal its golden hue and earthy warmth.",
                    )
                ],
            ),
            RecipeStep(
                step_number=2,
                title="Bloom cumin, hing, and garlic in ghee",
                original_instruction="Ghee garam karo, phir jeera aur hing daalo. Jab khushboo aane lage tab lehsun daal ke halka sunhera hone do.",
                beginner_instruction=(
                    "Warm ghee over medium-low heat in a small pan. Add cumin seeds and listen for gentle sizzling "
                    "(10–15 seconds). Drop in a pinch of hing and immediately add chopped garlic. Stir steadily until "
                    "the garlic edges turn pale golden."
                ),
                start_timestamp_sec=None,
                end_timestamp_sec=None,
                visual_observations=[
                    "Cumin seeds puff and release tiny bubbles immediately in warm ghee.",
                    "Garlic edges shift from stark white to pale straw-gold.",
                ],
                visual_cues=[
                    VisualCue(
                        description="Crackling cumin seeds and lightly golden garlic edges",
                        provenance=ProvenanceLabel.SAID_BY_COOK,
                        confidence=ConfidenceLevel.HIGH,
                    )
                ],
                expected_stage_description="Glossy ghee shimmering with fragrant brown cumin seeds and pale golden garlic — no dark brown or black flecks.",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.HIGH,
                beginner_tips=[
                    "Keep garlic moving — it can go from golden to bitter in under 15 seconds.",
                ],
                common_mistakes=[
                    "Heating ghee until smoking before adding cumin, which burns the spices instantly.",
                ],
                recovery_guidance=[
                    RecoveryTip(
                        issue="Garlic or cumin starts darkening too fast",
                        suggestion="Pull the pan off the heat right away and add the chopped onions immediately to drop the temperature.",
                        safety_note="Be careful of warm ghee splattering when adding moist onions.",
                    )
                ],
                key_terms=[
                    GlossaryTerm(term="Tadka", explanation="Tempering whole spices and aromatics in hot ghee or oil to release deep flavor."),
                    GlossaryTerm(term="Hing", explanation="Asafoetida — an aromatic resinous spice used in tiny amounts."),
                ],
            ),
            RecipeStep(
                step_number=3,
                title="Cook onions until soft and golden",
                original_instruction="Ab pyaaz daal kar achhe se bhoon lo jab tak rang badal jaye.",
                beginner_instruction=(
                    "Add the finely chopped onions to the pan and sauté over medium heat, stirring every 30 seconds, "
                    "until they soften, shrink, and turn evenly light golden brown around the edges."
                ),
                start_timestamp_sec=None,
                end_timestamp_sec=None,
                visual_observations=[
                    "Onions turn translucent first, then glossy golden brown without dark charred edges."
                ],
                visual_cues=[
                    VisualCue(
                        description="Soft, translucent-to-golden onions with glistening edges",
                        provenance=ProvenanceLabel.SEEN_IN_VIDEO,
                        confidence=ConfidenceLevel.HIGH,
                    )
                ],
                expected_stage_description="Softened, translucent-to-light-golden onions evenly coated in ghee.",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.MEDIUM,
                beginner_tips=[
                    "A tiny pinch of salt helps onions release moisture and brown more evenly.",
                ],
                common_mistakes=[
                    "Rushing on high heat, which burns the edges while centers remain raw.",
                ],
                recovery_guidance=[
                    RecoveryTip(
                        issue="Onions browning too fast",
                        suggestion="Drop heat to low and add 1 tablespoon of warm water to slow cooking and lift stuck bits.",
                    )
                ],
                key_terms=[
                    GlossaryTerm(term="Bhoon lo", explanation="Sauté patiently while stirring so raw edges cook out and flavors deepen."),
                ],
            ),
            RecipeStep(
                step_number=4,
                title="Cook tomatoes until ghee separates",
                original_instruction="Tamatar daalo aur tab tak pakaao jab tak tel/ghee alag hone lage.",
                beginner_instruction=(
                    "Add the chopped tomatoes and cook on medium-low heat, gently mashing them with the back of your spoon "
                    "until they break down into a glossy paste and faint pools of ghee appear along the sides."
                ),
                start_timestamp_sec=None,
                end_timestamp_sec=None,
                visual_observations=[
                    "Tomato chunks soften completely into a thick cohesive masala with glistening fat at the rim."
                ],
                visual_cues=[
                    VisualCue(
                        description="Oil/ghee separating gently along the outer edges of the tomato masala",
                        provenance=ProvenanceLabel.SAID_BY_COOK,
                        confidence=ConfidenceLevel.HIGH,
                    )
                ],
                expected_stage_description="Soft, jammy red-orange masala with small shining pools of ghee glistening at the edges.",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.HIGH,
                beginner_tips=[
                    "Mash tomatoes gently as they soften to avoid a watery tadka.",
                ],
                common_mistakes=[
                    "Adding the masala to the dal while raw tomato chunks are still firm and watery.",
                ],
                recovery_guidance=[
                    RecoveryTip(
                        issue="Masala sticking to the pan",
                        suggestion="Lower heat and stir in 1–2 teaspoons of warm water, scraping gently.",
                    )
                ],
                key_terms=[
                    GlossaryTerm(term="Tel / ghee alag hona", explanation="A classic Indian cue showing moisture has cooked down and the masala is well-roasted."),
                ],
            ),
            RecipeStep(
                step_number=5,
                title="Combine tadka with dal and finish",
                original_instruction="Tadka ko ubli hui dal mein milao, ek ubaal aane do, aur upar se hara dhaniya daalo.",
                beginner_instruction=(
                    "Pour the cooked tadka into the warm boiled dal, stir well, and bring to one gentle simmer for "
                    "2–3 minutes so the flavors meld. Taste for salt, switch off heat, and garnish with chopped coriander."
                ),
                start_timestamp_sec=None,
                end_timestamp_sec=None,
                visual_observations=[
                    "Glossy golden streaks swirl through creamy dal before gently bubbling."
                ],
                visual_cues=[
                    VisualCue(
                        description="One gentle rolling boil (ubaal) with glossy amber ghee ribbons on top",
                        provenance=ProvenanceLabel.SAID_BY_COOK,
                        confidence=ConfidenceLevel.HIGH,
                    )
                ],
                expected_stage_description="Cohesive, lightly creamy golden dal with aromatic red-gold tadka ribbons and green coriander flecks.",
                provenance=ProvenanceLabel.SAID_BY_COOK,
                confidence=ConfidenceLevel.HIGH,
                beginner_tips=[
                    "Dal thickens further as it rests, so keep it slightly looser than your ideal serving texture.",
                ],
                common_mistakes=[
                    "Forgetting to taste for salt after combining tadka and dal.",
                ],
                recovery_guidance=[
                    RecoveryTip(
                        issue="Dal turned too thick after resting",
                        suggestion="Warm gently with a splash of hot water while stirring.",
                    )
                ],
                key_terms=[
                    GlossaryTerm(term="Ek ubaal", explanation="Bringing the pot up to a single brief simmer to unify flavors without overcooking."),
                ],
            ),
        ],
        transcript_summary="Sample Hinglish recipe demonstrating how Andaaz Se preserves informal wording alongside structured beginner guidance.",
        transcript_reliability=ConfidenceLevel.HIGH,
        overall_uncertainties=[
            "This is a clearly labeled SAMPLE recipe — no source video frames are attached.",
            "Exact quantities for turmeric, salt, hing, and coriander are qualitative and not scaled numerically.",
        ],
        general_beginner_notes=[
            "Upload your own cooking video from the Upload page to see real FFmpeg-extracted frames and live Gemini Pass 1 + Pass 2 analysis.",
            "In Live Cooking mode, enable your camera or test a photo snapshot against any step above.",
        ],
        processing_status=ProcessingStatus.READY,
        processing_stage_message="Sample recipe ready to explore.",
        processing_progress=100,
        is_sample=True,
        ai_models_used={"mode": "sample_data (no AI request made)"},
    )
