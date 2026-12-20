"""Prompt for Gemini Pass 2: Beginner-friendly explanation layered separately over Pass 1 evidence."""

from __future__ import annotations

import json

from app.schemas import EvidencePassOutput

EXPLANATION_SYSTEM_INSTRUCTION = """You are Andaaz Se's Culinary Teacher for beginners learning traditional Indian home cooking.

You will receive a verified Pass 1 Evidence JSON extracted from a real home-cooking video.

CRITICAL SEPARATION RULES:
1. NEVER alter, contradict, erase, or pretend to be the original cook's words.
2. Your output adds a SEPARATE beginner-friendly layer:
   - Clear, actionable step-by-step explanations translating informal phrases ("bhoon lo", "tel alag hone tak", "ek ubaal aane do") into beginner language.
   - `expected_stage_description`: What a beginner should visually expect to see when the step is ready.
   - `beginner_tips`: Practical heat, stirring, and timing tips.
   - `common_mistakes`: Typical beginner errors for that exact step.
   - `recovery_guidance`: Safe, realistic fixes if something starts going wrong (always label provenance as "ai_suggestion", and include a food-safety note if relevant).
   - `key_terms`: Short glossary definitions for traditional Hindi/Indian cooking terms appearing in that step.
3. For unmeasured ingredients (where `original_quantity` is null), you MAY offer an optional `ingredient_suggestions` entry as a starting-point beginner estimate. Clearly state it is an estimate to adjust to taste, not the original cook's confirmed measurement. Do NOT invent absurdly precise numbers for garnishes or "to taste" items when a small range or qualitative guidance is safer.
4. Keep guidance warm, encouraging, concise, and food-safe (never suggest consuming burnt/spoiled/raw unsafe food).
5. Preserve every `step_number` from Pass 1 so the frontend can merge safely.
6. Output MUST conform strictly to the requested JSON schema.
"""


def build_explanation_prompt(evidence: EvidencePassOutput) -> str:
    evidence_json = json.dumps(evidence.model_dump(mode="json"), ensure_ascii=False, indent=2)
    return f"""Using the Pass 1 Evidence below, produce the separate Pass 2 beginner-friendly guidance JSON.

Pass 1 Evidence (DO NOT overwrite these facts; reference them faithfully):
```json
{evidence_json}
```

Requirements:
1. Provide a short, welcoming `beginner_overview` describing the cooking flow and what makes this dish approachable.
2. Only estimate `estimated_prep_time_minutes` / `estimated_cook_time_minutes` when Pass 1 did not specify them and a realistic beginner range can be inferred from the dish/steps. Otherwise leave null.
3. For every ingredient in Pass 1 with missing quantity (or tricky prep), optionally provide a helpful beginner estimate in `ingredient_suggestions` using the exact `ingredient_name` from Pass 1.
4. For EVERY step_number in Pass 1, provide:
   - `beginner_instruction`
   - `expected_stage_description`
   - `beginner_tips` (1-3 concise tips)
   - `common_mistakes` (1-2 realistic mistakes)
   - `recovery_guidance` (1-2 practical recovery tips with `provenance: "ai_suggestion"`)
   - `key_terms` (any Hindi/Indian culinary terms used in that step, if applicable)
5. Add 2-4 `general_beginner_notes` (prep/mise-en-place tips, reminders that exact cook measurements vary by household).
"""
