"""Tests for the deterministic Live Cooking Assistant state machine and recovery guide."""

from app.schemas import ConfidenceLevel, CookingState, CookingVisualAnalysis
from app.services.cooking_assistant import evaluate_cooking_state, match_rule_based_recovery


def test_single_ready_check_does_not_recommend_advancing():
    analysis = CookingVisualAnalysis(
        cooking_area_visible=True,
        stage_can_be_assessed=True,
        detected_observations=["Onions look light golden"],
        matches_expected_step=True,
        assessment="ready",
        recommended_next_action="Looks ready; check once more to confirm.",
        confidence=ConfidenceLevel.HIGH,
        needs_another_image=False,
    )
    state, count, rec = evaluate_cooking_state(
        current_state=CookingState.IN_PROGRESS,
        consecutive_ready_count=0,
        analysis=analysis,
    )
    assert state == CookingState.IN_PROGRESS
    assert count == 1
    assert rec == "stay"


def test_two_reliable_ready_checks_suggest_confirmation():
    analysis = CookingVisualAnalysis(
        cooking_area_visible=True,
        stage_can_be_assessed=True,
        detected_observations=["Edges golden and soft"],
        matches_expected_step=True,
        assessment="ready",
        recommended_next_action="Looks ready for the next step.",
        confidence=ConfidenceLevel.MEDIUM,
        needs_another_image=False,
    )
    state, count, rec = evaluate_cooking_state(
        current_state=CookingState.IN_PROGRESS,
        consecutive_ready_count=1,
        analysis=analysis,
    )
    assert state == CookingState.READY_FOR_NEXT_STEP
    assert count == 2
    assert rec == "confirm_before_advancing"


def test_unclear_camera_view_resets_ready_counter():
    analysis = CookingVisualAnalysis(
        cooking_area_visible=False,
        stage_can_be_assessed=False,
        detected_observations=[],
        assessment="uncertain",
        recommended_next_action="Move the camera closer to the pan.",
        confidence=ConfidenceLevel.LOW,
        needs_another_image=True,
    )
    state, count, rec = evaluate_cooking_state(
        current_state=CookingState.IN_PROGRESS,
        consecutive_ready_count=1,
        analysis=analysis,
    )
    assert state == CookingState.IN_PROGRESS
    assert count == 0
    assert rec == "stay"


def test_overcooked_moves_to_needs_attention():
    analysis = CookingVisualAnalysis(
        cooking_area_visible=True,
        stage_can_be_assessed=True,
        detected_observations=["Darkening edges around onions"],
        assessment="overcooked",
        recommended_next_action="Lower heat and add a splash of water.",
        confidence=ConfidenceLevel.HIGH,
        needs_another_image=True,
    )
    state, count, rec = evaluate_cooking_state(
        current_state=CookingState.IN_PROGRESS,
        consecutive_ready_count=1,
        analysis=analysis,
    )
    assert state == CookingState.NEEDS_ATTENTION
    assert count == 0
    assert rec == "address_issue"


def test_rule_based_recovery_matches_common_issues():
    assert match_rule_based_recovery("spices_burning", "spices look dark") is not None
    assert match_rule_based_recovery(None, "my pyaz is browning too fast") is not None
    assert match_rule_based_recovery(None, "gravy became too thick") is not None
    assert match_rule_based_recovery(None, "sabzi is sticking to bottom") is not None
    assert match_rule_based_recovery(None, "excess liquid in kadhai") is not None
