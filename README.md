<div align="center">

# 🍛 Andaaz Se — The Family Recipe Archive

**Turn a home-cooking video into a recipe a first-timer can actually follow, with the evidence attached.**

*Built for the WeMakeDevs × AWS Winter Hacks — "Andaaz Se" challenge*

[![AWS](https://img.shields.io/badge/AWS-S3%20%7C%20Lambda%20%7C%20DynamoDB-orange)](#-aws-architecture)
[![Frontend](https://img.shields.io/badge/Frontend-React%20%2B%20Vite%20%2B%20TypeScript-blue)](#-tech-stack)
[![Backend](https://img.shields.io/badge/Backend-FastAPI%20on%20Lambda-green)](#-tech-stack)
[![AI](https://img.shields.io/badge/AI-Google%20Gemini-purple)](#-how-the-ai-pipeline-works)

**🎥 Demo video:** `PASTE_YOUR_YOUTUBE_LINK_HERE`

</div>

---

## 📌 The Problem

Home cooks teach in phrases, not measurements:

> *"Thoda sa namak."* · *"Tel alag hone tak bhoon lo."* · *"Jab smell change ho jaye."*

A beginner can't follow that. And AI recipe tools make it worse: they turn vague words into **confident, invented grams and teaspoons**. The hard part of the challenge is **lining up what the cook says with what the cook does**, especially when "thoda sa" comes with a hand gesture the microphone cannot capture.

## 💡 Our Idea

Andaaz Se turns a cooking video into a **visual recipe book** and refuses to invent facts. Every ingredient and step carries a label that says where the information came from:

| Label | Meaning |
|---|---|
| 🗣️ **Said by cook** | The cook said it in the video |
| 👁️ **Seen in video** | Visible in a real frame extracted from the video |
| 🤖 **AI suggestion** | A beginner-friendly estimate, always kept separate and clearly labeled |
| ❓ **Uncertain / not measurable** | The video doesn't support a number, so we say so |

Steps link to **real timestamps and real extracted frames**, so a beginner can see what "light brown onions" actually looked like in the original video.

---

## ✨ Features

| Feature | Status |
|---|---|
| Upload a cooking video (MP4, MOV, WebM, MKV, M4V, AVI) with progress bar | ✅ Working |
| Private S3 upload with presigned URLs | ✅ Working, deployed on AWS |
| FFmpeg frame and audio extraction in an S3-triggered Lambda | ✅ Working, deployed on AWS |
| Two-pass Gemini analysis: evidence first, beginner explanation second | ✅ Working |
| Provenance labels (said / seen / AI suggestion / uncertain) | ✅ Working |
| Spoken ingredient → timestamp → targeted frame → confirmed source frame | ✅ Working (when the action is visible) |
| Honest "not precisely measured" for vague amounts, plus separate AI estimate | ✅ Working |
| Deterministic serving scaling (only exact numeric amounts) | ✅ Working, unit-tested |
| Recipe library, status polling, retry and delete | ✅ Working |
| Live Cooking Assistant: camera snapshot, stage feedback, safety note | ✅ Implemented, snapshot-based |
| English browser voice and Hindi server voice | ✅ Implemented |
| Amazon Transcribe for timestamped transcripts | 🟡 Integrated and unit-tested, **disabled in the deployed run** (account access) |
| Video link (YouTube) input | 🔜 Roadmap |
| Continuous live video guidance | 🔜 Roadmap (today: a snapshot every 20 seconds) |
| Spoon-and-heap quantity measurement | 🔜 Roadmap |
| AI-generated reference images | 🔜 Roadmap |
| Authentication and user accounts | 🔜 Roadmap |

---

## 🖼️ Screenshots

> Replace each `docs/images/...` path with your real screenshot, and add a one-line caption.

| | |
|---|---|
| ![Landing page](docs/images/01-landing.png)<br/>**Landing page**: `ADD_CAPTION` | ![Upload page](docs/images/02-upload.png)<br/>**Upload**: `ADD_CAPTION` |
| ![Processing](docs/images/03-processing.png)<br/>**Processing status**: `ADD_CAPTION` | ![Recipe book](docs/images/04-recipe-book.png)<br/>**Recipe book with provenance labels**: `ADD_CAPTION` |
| ![Source frame](docs/images/05-frame.png)<br/>**Real source frame for a step**: `ADD_CAPTION` | ![Cooking assistant](docs/images/06-cooking-assistant.png)<br/>**Live Cooking Assistant**: `ADD_CAPTION` |
| ![S3](docs/images/07-aws-s3.png)<br/>**AWS S3 bucket**: `ADD_CAPTION` | ![DynamoDB](docs/images/08-aws-dynamodb.png)<br/>**AWS DynamoDB table**: `ADD_CAPTION` |

---

## 🏗️ System Architecture

```mermaid
flowchart LR
    U["👤 User<br/>React + Vite app"]

    subgraph AWS["☁️ AWS (ap-south-1)"]
        API["⚡ API Lambda<br/>FastAPI + Mangum<br/>Function URL"]
        S3[("🪣 Private S3 bucket<br/>uploads/ frames/ recipes/")]
        PROC["⚡ Processor Lambda<br/>container image<br/>FFmpeg + pipeline"]
        DDB[("🗄️ DynamoDB<br/>recipes + status")]
    end

    G["🧠 Google Gemini API"]

    U -->|"1. POST /api/upload/presign"| API
    API -->|"presigned PUT URL"| U
    U -->|"2. PUT video bytes"| S3
    U -->|"3. POST /api/recipes"| API
    API -->|"queued record"| DDB
    S3 -->|"4. ObjectCreated event"| PROC
    PROC -->|"download video"| S3
    PROC -->|"frames + audio"| G
    G -->|"evidence + explanation JSON"| PROC
    PROC -->|"frames + recipe.json"| S3
    PROC -->|"status updates"| DDB
    U -->|"5. poll status, read recipe"| API
    API -->|"read"| DDB
    API -->|"presigned GET URLs"| U
    U -->|"6. camera snapshot"| API
    API -->|"live visual check"| G
```

---

## 🔄 Workflow 1: Video → Recipe Book

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant FE as React frontend
    participant API as API Lambda (FastAPI)
    participant S3 as Amazon S3
    participant DDB as DynamoDB
    participant P as Processor Lambda
    participant G as Gemini

    User->>FE: Choose video, name, language, servings
    FE->>API: POST /api/upload/presign
    API-->>FE: Presigned PUT URL + object key
    FE->>S3: PUT video (real upload progress)
    FE->>API: POST /api/recipes (object key)
    API->>DDB: Save recipe as "queued"
    API-->>FE: 202 Accepted
    S3-)P: ObjectCreated event (uploads/)
    P->>DDB: Conditional claim (idempotent)
    P->>S3: Download video
    P->>P: ffprobe, extract frames and mono audio
    P->>S3: Save frames/
    P->>G: Pass 1 evidence (frames + audio)
    G-->>P: Ingredients, steps, timestamps, cues
    P->>G: Targeted frames around each ingredient action
    G-->>P: Action confirmed? best frame? quantity or "not measurable"
    P->>G: Pass 2 beginner explanation
    G-->>P: Tips, expected stage, mistakes, recovery
    P->>S3: Save recipe.json
    P->>DDB: Status "ready"
    loop Poll every few seconds
        FE->>API: GET /api/recipes/{id}/status
    end
    FE->>API: GET /api/recipes/{id}
    API-->>FE: Recipe + presigned frame URLs
```

## 🔎 Workflow 2: Spoken Ingredient → Timestamp → Frame → Provenance

```mermaid
flowchart TD
    A["🎞️ Sampled frames + 🎧 audio"] --> B["Gemini Pass 1<br/>exact spoken phrase + timestamp"]
    B --> C{"Ingredient action<br/>has a timestamp?"}
    C -->|"yes"| D["FFmpeg extracts frames<br/>at t-1s, t, t+1s"]
    C -->|"no"| U["Label: uncertain"]
    D --> E["Gemini targeted vision<br/>is the ingredient really being added?"]
    E --> F{"Action visible?"}
    F -->|"yes"| G["Attach confirmed source frame<br/>Label: seen in video"]
    F -->|"no"| U
    G --> H{"Spoon or bowl supports<br/>a quantity?"}
    H -->|"yes"| I["Visual estimate or range"]
    H -->|"no"| J["Quantity: not measurable"]
    B --> K["Said by cook<br/>original wording kept as-is"]
    I --> L["Pass 2 adds separate<br/>AI suggestion, never overwrites"]
    J --> L
    K --> L
    U --> L
    L --> M["📖 Recipe book<br/>every line has a provenance label"]
```

## 📷 Workflow 3: Live Cooking Assistant

```mermaid
sequenceDiagram
    autonumber
    actor Cook
    participant FE as Cooking Assistant page
    participant API as API Lambda
    participant G as Gemini

    Cook->>FE: Start camera (getUserMedia)
    loop Immediately, then every 20 seconds
        FE->>FE: Capture compressed JPEG snapshot
        FE->>API: POST /api/cooking/check (snapshot + step)
        API->>G: Snapshot + step cues + reference frame
        G-->>API: Visibility, stage, observations, action, safety note
        API->>API: Deterministic state machine
        API-->>FE: Feedback JSON
        FE-->>Cook: Action and safety note (optional voice)
    end
    Note over FE,API: One positive "ready" check never advances.<br/>Two reliable checks only suggest it.<br/>The cook presses Next.
    Cook->>FE: Describe a problem
    FE->>API: POST /api/cooking/feedback
    API-->>FE: Recovery guidance (Gemini, rule-based fallback)
```

---

## ☁️ AWS Architecture

| AWS service | What it does in Andaaz Se |
|---|---|
| **Amazon S3** | Private bucket for uploaded videos (`uploads/`), extracted frames (`frames/`) and recipe JSON (`recipes/`). Block Public Access is on. Browsers upload with short-lived presigned PUT URLs and read with presigned GET URLs. |
| **AWS Lambda: API** | The FastAPI backend wrapped with Mangum. Handles presigning, recipe jobs, status polling, retries and live cooking checks. |
| **Lambda Function URL** | The public HTTPS endpoint for the API Lambda. CORS is handled by the FastAPI app. |
| **AWS Lambda: Processor (container image)** | Triggered by S3 `ObjectCreated` events. Runs FFmpeg and the Gemini passes, then writes frames and `recipe.json` to S3. |
| **Amazon DynamoDB** | Recipe metadata and processing status, with a conditional write so each upload is processed once. |
| **Amazon ECR** | Stores the processor container image. |
| **AWS SAM / CloudFormation** | One template (`infra/template.yaml`) deploys the whole stack. |
| **Amazon Transcribe** | Integrated behind `USE_TRANSCRIBE` and unit-tested with mocks, but **not active in the deployed run** because the account did not have access yet. When off, Gemini listens to the audio directly. |

See [`docs/AWS_ARCHITECTURE.md`](docs/AWS_ARCHITECTURE.md) for more detail.

---

## 🧠 How the AI Pipeline Works

1. **Pass 1: Evidence.** Gemini sees sampled frames and the extracted audio. It returns only facts the video supports: spoken phrases (Hindi/Hinglish preserved), ingredients, steps, timestamps and visual cues. It is **not** allowed to add suggestions.
2. **Targeted ingredient-action check.** For each ingredient, FFmpeg pulls frames around its timestamp. Gemini confirms whether the action is really visible and picks the clearest frame. If a quantity can't be supported by what's visible, it says **not measurable**.
3. **Pass 2: Beginner layer.** Gemini adds plain-language instructions, what the step should look like, tips, common mistakes and recovery advice, **as a separate layer** that never edits Pass 1.
4. **Validation.** Every response is parsed against Pydantic schemas. Any Pass 1 "AI suggestion" is downgraded to "uncertain".

---

## 🛠️ Tech Stack

**Frontend (`frontend/`)**

| Technology | Version | Why |
|---|---|---|
| React | 18 | UI |
| Vite | 6 | Dev server and bundler |
| TypeScript | 5.7 | Type safety |
| React Router | 6 | Client-side routing |
| Tailwind CSS | 3.4 | Styling |
| lucide-react | 0.468 | Icons |

**Backend (`backend/`)**

| Technology | Why |
|---|---|
| Python 3.12 + FastAPI | REST API |
| Pydantic v2 | Schema validation for all AI output |
| Mangum | Runs FastAPI on AWS Lambda |
| boto3 | S3, DynamoDB, Transcribe |
| google-genai | Gemini client |
| FFmpeg / ffprobe | Frame and audio extraction |
| pytest | 26 backend tests |

**External services:** Google Gemini API.

---

## 🔌 API Reference

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/health` | Backend mode and status |
| POST | `/api/upload/presign` | Validate file, return upload URL |
| PUT | `/api/upload/local/{key}` | Local-mode upload |
| GET | `/api/media/{key}` | Local-mode media serving |
| POST | `/api/recipes` | Create a recipe job (202) |
| GET | `/api/recipes` | List recipes |
| GET | `/api/recipes/{id}` | Get one recipe |
| GET | `/api/recipes/{id}/status` | Poll processing status |
| POST | `/api/recipes/{id}/retry` | Retry processing |
| DELETE | `/api/recipes/{id}` | Delete a recipe |
| POST | `/api/cooking/check` | Live camera snapshot analysis |
| POST | `/api/cooking/feedback` | Recovery guidance |
| POST | `/api/cooking/speak` | Hindi voice output |

Recipe status moves through: `queued` → `processing_video` → `extracting_steps` → `generating_recipe` → `ready` or `failed`.

---

## 📁 Project Structure

```text
Andaz_Se/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI routes
│   │   ├── config.py                # Settings from environment variables
│   │   ├── schemas.py               # Pydantic models (recipes, evidence, provenance)
│   │   ├── sample_data.py           # Clearly marked sample recipe
│   │   ├── lambdas/
│   │   │   ├── api_handler.py       # API Lambda entry (Mangum)
│   │   │   └── processor_handler.py # S3-triggered processor Lambda
│   │   └── services/
│   │       ├── pipeline.py          # End-to-end processing pipeline
│   │       ├── video_processor.py   # ffprobe, frames, audio
│   │       ├── gemini_service.py    # Gemini client + structured output
│   │       ├── transcribe_service.py# Optional Amazon Transcribe step
│   │       ├── cooking_assistant.py # Scaling, state machine, recovery
│   │       ├── storage.py           # Local filesystem + S3 adapters
│   │       ├── repository.py        # Local JSON + DynamoDB repositories
│   │       └── prompts/             # Pass 1, Pass 2, ingredient, live prompts
│   ├── tests/                       # 26 pytest tests
│   ├── Dockerfile.lambda            # Processor container (FFmpeg included)
│   ├── requirements.txt
│   └── requirements-lambda.txt
├── frontend/
│   └── src/
│       ├── pages/                   # Landing, Upload, Processing, Library,
│       │                            # RecipeDetail, CookingAssistant
│       ├── components/              # Navbar, ProvenanceBadge, FrameLightbox, ...
│       └── lib/                     # api.ts, scaling.ts, format.ts
├── infra/
│   ├── template.yaml                # AWS SAM template
│   ├── deploy.ps1 / deploy.sh
├── docs/
│   ├── AWS_ARCHITECTURE.md
│   └── images/                      # Screenshots for this README
├── .env.example                     # Placeholders only, never real keys
└── README.md
```

---

## 🚀 Getting Started (Local)

**Prerequisites:** Python 3.12, Node.js 18+, FFmpeg on your PATH, a [Gemini API key](https://aistudio.google.com/).

```bash
# 1. Clone
git clone https://github.com/ShivanshuPrakash/Andaz_Se.git
cd Andaz_Se

# 2. Environment (never commit .env)
cp .env.example .env            # then set GEMINI_API_KEY in .env

# 3. Backend
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 4. Frontend (new terminal)
cd frontend
npm install
npm run dev                     # http://localhost:5173
```

Run the tests:

```bash
cd backend && pytest tests -v
```

> **Note:** if `VITE_API_BASE_URL` is set in your shell, it overrides `frontend/.env`. For local mode use `http://localhost:8000`.

## ☁️ Deploy to AWS

**Prerequisites:** AWS CLI, AWS SAM CLI, Docker Desktop, configured credentials (`aws configure`, region `ap-south-1`).

```bash
sam build --template-file infra/template.yaml --use-container

sam deploy --stack-name andaaz-se-dev --region ap-south-1 \
  --capabilities CAPABILITY_IAM --resolve-s3 --resolve-image-repos \
  --parameter-overrides "EnvironmentName=dev FrontendOrigin=http://localhost:5173 GeminiApiKey=YOUR_KEY"
```

Then copy the `ApiFunctionUrl` output into `frontend/.env`:

```bash
VITE_API_BASE_URL=https://YOUR-FUNCTION-URL.lambda-url.ap-south-1.on.aws
```

> For production, store the Gemini key in AWS Secrets Manager or SSM Parameter Store instead of a Lambda environment variable.

### Environment variables

| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | Gemini access (**secret**, never commit) |
| `GEMINI_MODEL_EVIDENCE` / `_EXPLANATION` / `_LIVE_COOKING` | Model per stage |
| `STORAGE_BACKEND` | `local` or `s3` |
| `REPOSITORY_BACKEND` | `local` or `dynamodb` |
| `AWS_S3_BUCKET`, `AWS_DYNAMODB_TABLE`, `AWS_REGION` | AWS resources |
| `USE_TRANSCRIBE` | Enable the optional Transcribe step |
| `VITE_API_BASE_URL` | Frontend → backend address |

---

## ✅ Testing and Verification

- **26 backend tests passing** (schemas, scaling, cooking state machine, Gemini output validation, processor Lambda, video processing, Transcribe parsing with mocks).
- **Frontend production build** passes.
- **Verified on AWS:** a real cooking video uploaded to S3, processed by the container Lambda, and a recipe with real source frames stored in S3 and DynamoDB.
- **Not verified:** Amazon Transcribe against real AWS (mocked only), long-video behavior, a physical webcam on many devices.

<!-- TODO: add your real measured results here, for example:
- Processing time for the demo video: ___ seconds
- Frames extracted: ___
- Ingredients found: ___ (manually checked: ___ correct)
-->

---

<!-- ## ⚠️ Honest Limitations

- Upload only; video links (YouTube) are not supported yet.
- The camera assistant checks **snapshots every 20 seconds**; it is not continuous video.
- Quantity estimates are rough ranges when the spoon or bowl is visible; otherwise the app says "not measurable".
- The public API Function URL has no authentication (hackathon scope).
- Hindi voice uses external translation/TTS endpoints. -->

## 🗺️ Roadmap

Amazon Transcribe in the live pipeline · Strands Agents for ingredient-action reasoning · spoon-and-heap quantity measurement · "is this amount reasonable for N servings" checks · AI-generated reference images (clearly labeled) · video link input · continuous live guidance · authentication and accounts.

---

## 🤖 AI Tools, Credits and Licenses

- **AI in the product:** Google Gemini API.
- **AI coding tools used to build this project:** Google Antigravity, GitHub Copilot and Claude.
- **Open source:** FastAPI, React, Vite, Tailwind CSS, Pydantic, FFmpeg, boto3, Mangum, lucide-react.
- **Images:** stock culinary photos on the landing, upload, library and recipe-hero surfaces come from external stock sources; fonts are from Google Fonts.

## 👤 Author

**`YOUR NAME`** · [GitHub](https://github.com/ShivanshuPrakash) · Built for WeMakeDevs × AWS Winter Hacks, December 2026.
