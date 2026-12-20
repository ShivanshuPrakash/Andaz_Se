"""Tests for Gemini structured JSON parsing and Pydantic validation."""

import hashlib

import pytest

from app.schemas import CookingVisualAnalysis, EvidencePassOutput
from app.services.gemini_service import extract_json_object, parse_and_validate_model
from app.services.prompts.evidence_extraction import build_evidence_prompt


def test_extract_json_strips_markdown_fence():
    raw = """Here is the result:
```json
{"recipe_name": "Poha", "ingredients": [], "steps": []}
```"""
    assert extract_json_object(raw) == '{"recipe_name": "Poha", "ingredients": [], "steps": []}'


def test_parse_valid_evidence_output():
    raw = """{
      "recipe_name": "Jeera Rice",
      "detected_language": "Hindi",
      "ingredients": [
        {"name": "Salt", "original_quantity": null, "unit": null, "original_spoken_description": "swad anusar", "provenance": "said_by_cook", "confidence": "high"}
      ],
      "steps": []
    }"""
    parsed = parse_and_validate_model(raw, EvidencePassOutput)
    assert parsed.recipe_name == "Jeera Rice"
    assert parsed.ingredients[0].original_quantity is None


def test_parse_malformed_json_raises():
    with pytest.raises(ValueError):
        parse_and_validate_model("not valid json at all", CookingVisualAnalysis)


def test_evidence_prompt_without_transcript_is_unchanged():
    args = {
        "frame_timestamps": [1.0, 2.0],
        "title_hint": "Dal",
        "language_hint": "Hindi",
        "servings_hint": 4,
        "has_audio": True,
        "audio_attached": True,
        "video_duration_sec": 20.0,
    }
    omitted = build_evidence_prompt(**args)
    explicit_none = build_evidence_prompt(**args, transcript_text=None)

    assert omitted == explicit_none
    assert "AMAZON TRANSCRIBE TRANSCRIPT" not in omitted
    assert hashlib.sha256(omitted.encode("utf-8")).hexdigest() == (
        "5b94648d8a00d58a67cac0706012d24450fa9f6d8873e1e1d09bca26a380eb2e"
    )
