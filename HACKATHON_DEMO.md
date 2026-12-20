# Andaaz Se — Hackathon Demo Guide

> **Preserve the recipe. Understand the process. Cook with confidence.**

---

## 1. The Problem

Traditional Indian home cooking is passed down through sensory intuition (*andaaz*):
- *"Thoda sa namak"* (a little salt)
- *"Cook until the onions look right"*
- *"Add spices when the oil starts separating (tel alag hone tak)"*
- *"Simmer until the smell changes"*

That knowledge is priceless, but beginners struggle to reproduce it because exact quantities, visual cooking stages, timestamps, and recovery cues are missing. Generic AI recipe generators make the problem worse by **hallucinating exact grams, teaspoons, and timings** and presenting them as the original cook's recipe.

---

## 2. What Makes Andaaz Se Different

1. **Evidence & Provenance First:** Every ingredient and step carries a clear label:
   - **Said by the cook** (explicitly spoken in audio/transcript)
   - **Seen in the video** (observed in real FFmpeg-extracted frames)
   - **AI suggestion** (clearly separated beginner estimate — never overwrites the cook)
   - **Not specified / uncertain** (honest admission when the video lacks evidence)
2. **Two-Pass Gemini Reasoning:**
   - **Pass 1 (Evidence Extraction):** Extracts only facts supported by extracted frames and audio, preserving Hindi/Hinglish phrases and timestamps.
   - **Pass 2 (Beginner Explanation):** Adds beginner-friendly translations, glossary terms, visual cues, common mistakes, and recovery tips as a strictly separate layer.
3. **Real Source-Video Frames Only:** Steps display actual JPEG frames extracted from the uploaded video via FFmpeg, linked to their source timestamps — never AI-generated images disguised as video evidence.
4. **Cautious Live Cooking Assistant:** Uses browser camera snapshots (never continuous video streaming), checks visibility before judging, requires **repeated reliable confirmation or manual user confirmation** before advancing, and scales only deterministic numeric quantities.

---

## 3. Main Features

| Feature | What It Does |
| --- | --- |
| **AI Recipe Book Generator** | Upload a Hindi, Hinglish, or English cooking video → FFmpeg samples frames & audio → Gemini Pass 1 + Pass 2 produce a structured, visual recipe book with provenance and real frame timestamps. Ingredient actions are re-searched around their spoken timestamps, and only a Gemini-confirmed source frame is attached. |
| **Interactive Recipe Detail Book** | Cover frame, ingredient checklist, deterministic serving scaler, original wording vs beginner explanation, clickable frame lightbox, visual cues, Hindi term glossary, common mistakes, recovery tips, and explicit uncertainty notes. |
| **Live AI Cooking Assistant** | Step-by-step mobile-first mode with serving scaling, browser camera preview, compressed snapshot capture, Gemini visual stage comparison (against original reference frame when present), deterministic state machine, manual navigation, and quick recovery help. |

---

## 4. AWS Services Used (and Exactly What Each Does)

- **Amazon S3 (Private Bucket):** Stores uploaded raw videos (`uploads/`), FFmpeg-extracted JPEG frames (`frames/`), and generated structured recipe JSON (`recipes/`). Enforces private access via Block Public Access; browser uploads use short-lived **S3 presigned PUT URLs** and displays use short-lived **presigned GET URLs**.
- **AWS Lambda (HTTP API Function):** Wraps the FastAPI backend via Mangum to handle presigned upload URLs, recipe job creation, listing/fetching recipes, status polling, safe retries, and live cooking visual checks.
- **AWS Lambda Function URL:** Exposes the HTTP API Lambda over HTTPS with CORS restricted to the configured frontend origin.
- **AWS Lambda (Async Video Processor Container Image):** Triggered automatically by S3 `ObjectCreated` events under `uploads/`. Runs FFmpeg + Gemini Pass 1 + Pass 2 asynchronously, saves extracted frames and recipe JSON to S3, and enforces idempotency so duplicate S3 events are safely skipped.
- **Amazon DynamoDB:** Stores recipe metadata, processing status transitions (`uploading` → `queued` → `processing_video` → `extracting_steps` → `generating_recipe` → `ready` / `failed`), error details, and event idempotency keys (`last_event_id`) with conditional writes.

*(AI inference uses the **Google Gemini API** — Amazon Bedrock is intentionally not used.)*

---

## 5. Gemini's Role

Configurable independently via environment variables:
- `GEMINI_MODEL_EVIDENCE` (default `gemini-3.5-flash-lite`) — **Pass 1:** Multimodal analysis of sampled frames + extracted audio to produce validated `EvidencePassOutput` JSON, then targeted frame inspection for ingredient actions and cautious visual quantity assessment.
- `GEMINI_MODEL_EXPLANATION` (default `gemini-3.5-flash-lite`) — **Pass 2:** Generates separate `ExplanationPassOutput` beginner guidance JSON without altering Pass 1 facts.
- `GEMINI_MODEL_LIVE_COOKING` (default `gemini-3.5-flash-lite`) — **Live Assistant:** Compares a user's live camera snapshot against the expected cooking stage (and original video reference frame) to return validated `CookingVisualAnalysis` JSON, plus cautious recovery feedback.

---

## 6. Suggested 3-Minute Demo Flow

**0:00 – 0:30 | Hook & Landing Page**
- Open Andaaz Se. Show the *"Thoda sa namak"* provenance comparison card and explain why hallucinating exact measurements breaks traditional recipes.

**0:30 – 1:15 | Feature A: AI Recipe Book Generator**
- Open **Create Recipe Book** (`/upload`), drag in a short cooking clip (30–90 seconds, Hindi/Hinglish/English), fill optional title/servings, and click **Upload & Generate Recipe Book**.
- Show the **real upload progress bar** (presigned PUT), then live **Processing Pipeline** stage progression (`Processing video` → `Extracting steps` → `Generating recipe` → `Ready`).

**1:15 – 2:05 | Visual Recipe Book & Provenance**
- Walk through the generated Recipe Detail Page (or open the clearly labeled sample **Dadi's Yellow Dal Tadka** while explaining the difference).
- Click a step image to open the lightbox showing the **real source timestamp**.
- Point out **Original Cook's Wording** vs **Beginner-Friendly Explanation (AI Suggestion)**.
- Adjust **Servings** from 4 → 6: show `1 cup dal` scales to `1.5 cups`, while `thoda sa namak` stays qualitative and **never invents a scaled number**.

**2:05 – 2:50 | Feature B: Live AI Cooking Assistant**
- Click **Start Cooking**. Enable camera (or upload a test pan photo).
- Click **Check My Cooking**. Show structured Gemini feedback: visibility check, assessment badge, observations, concise action, and ready counter (`1/2`) demonstrating we **never auto-advance on one check**.
- Click **Need quick recovery help?** → **Onions browning fast** to show safe, cautious recovery tips.

**2:50 – 3:00 | Architecture Close**
- Summarize S3 presigned uploads → S3-triggered FFmpeg Lambda → DynamoDB status tracking → Two-pass Gemini → React cooking companion.

---

## 7. Known Limitations & Future Scope

- **Single-user MVP:** No authentication, user accounts, or social sharing yet (out of scope for hackathon deadline).
- **Sampling strategy:** Long videos (>15 min) are sampled evenly up to `MAX_FRAME_SAMPLES` frames (default 12) and inline audio is capped at 7 minutes to stay fast and Lambda-friendly. Scene-change-based keyframe detection is a strong next upgrade.
- **No continuous video streaming:** Uses on-demand and optional 20-second periodic snapshots to keep latency, privacy, and cost low.
- **AWS deployment unverified locally:** This workspace does not have `aws`, `sam`, or `docker` CLIs installed; the SAM template (`infra/template.yaml`), container Dockerfile (`backend/Dockerfile.lambda`), and deploy scripts are included and ready for deployment once AWS credentials and Docker are available.
- **Future scope:** Regional language voice-out guidance (hands-free kitchen mode), multi-cook household recipe collections, and scene-change frame selection.
