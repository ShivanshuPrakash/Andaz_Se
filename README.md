# Andaaz Se

**Preserve the recipe. Understand the process. Cook with confidence.**

Andaaz Se converts traditional Indian home-cooking videos (Hindi, Hinglish, and English) into structured, evidence-backed visual recipe books — preserving informal cook wisdom (*"thoda sa namak"*, *"tel alag hone tak"*) without inventing measurements — and includes a live camera-guided cooking assistant.

---

## Architecture

```mermaid
flowchart LR
    Browser["React + Vite Frontend\n(Tailwind + Lucide)"]
    APILambda["FastAPI HTTP API\n(Local uvicorn / AWS Lambda Function URL)"]
    S3[("Amazon S3\n(Private: uploads/, frames/, recipes/)")]
    DDB[("Amazon DynamoDB\n(Metadata, Status, Idempotency)")]
    ProcLambda["Video Processor Lambda\n(Container Image + FFmpeg)"]
    Gemini["Google Gemini API\n(Pass 1, Pass 2, Live Visual Check)"]

    Browser -- "1. POST /api/upload/presign" --> APILambda
    APILambda -- "2. Presigned PUT URL" --> Browser
    Browser -- "3. Direct video PUT" --> S3
    Browser -- "4. POST /api/recipes & poll /status" --> APILambda
    APILambda -- "Read/Write status & metadata" --> DDB
    S3 -- "5. ObjectCreated (uploads/)" --> ProcLambda
    ProcLambda -- "Conditional claim & status" --> DDB
    ProcLambda -- "6. FFmpeg frames + audio" --> S3
    ProcLambda -- "7. Pass 1 Evidence + Pass 2 Explanation" --> Gemini
    ProcLambda -- "8. Save recipe.json" --> S3
    APILambda -- "Short-lived presigned GET URLs" --> S3
    Browser -- "9. Live camera snapshot /api/cooking/check" --> APILambda
    APILambda -- "Visual stage comparison" --> Gemini
```

> **Local Development Mode:** When `STORAGE_BACKEND=local` and `REPOSITORY_BACKEND=local` (the defaults in `.env.example`), the FastAPI app stores videos, extracted frames, and recipe JSON under `backend/data/` and tracks metadata in a thread-safe local JSON file — so the full app works immediately with just a `GEMINI_API_KEY` and FFmpeg.

---

## Project Structure

```
d:\Andaz_Sa\
├── backend\
│   ├── app\
│   │   ├── main.py                      # FastAPI routes, rate limit, CORS, local media/upload endpoints
│   │   ├── config.py                    # Pydantic Settings (local vs AWS mode, Gemini models)
│   │   ├── schemas.py                   # Strict Pydantic models (provenance, recipes, live checks)
│   │   ├── sample_data.py               # Clearly labeled sample Dal Tadka recipe
│   │   ├── lambdas\
│   │   │   ├── api_handler.py           # Mangum Lambda handler for FastAPI Function URL
│   │   │   └── processor_handler.py     # S3-triggered idempotent video processor Lambda
│   │   └── services\
│   │       ├── storage.py               # LocalStorageAdapter & S3StorageAdapter
│   │       ├── repository.py            # LocalJsonRepository & DynamoDBRepository
│   │       ├── video_processor.py       # FFmpeg probe, frame sampling, audio extraction
│   │       ├── gemini_service.py        # Central Gemini client + JSON schema validation + retry
│   │       ├── pipeline.py              # End-to-end Pass 1 + Pass 2 merge & storage pipeline
│   │       ├── cooking_assistant.py     # Deterministic scaler, state machine, recovery guide
│   │       └── prompts\                 # Separate prompt modules for Pass 1, Pass 2, Live Check
│   ├── tests\                           # 20 unit & integration tests (incl. real FFmpeg test)
│   ├── requirements.txt
│   ├── requirements-lambda.txt
│   ├── pyproject.toml
│   └── Dockerfile.lambda                # Container image with static FFmpeg/FFprobe for Lambda
├── frontend\
│   ├── src\
│   │   ├── App.tsx
│   │   ├── types.ts
│   │   ├── lib\                         # API client (XHR upload progress), scaling, formatting
│   │   ├── components\                  # Navbar, Footer, ProvenanceBadge, StatusBadge, Lightbox
│   │   └── pages\                       # Landing, Library, Upload, Processing, RecipeDetail, CookingAssistant
│   ├── package.json
│   └── vite.config.ts
├── infra\
│   ├── template.yaml                    # AWS SAM template (S3, DynamoDB, API Lambda, Processor Lambda)
│   ├── deploy.ps1                       # Windows PowerShell SAM deploy script
│   └── deploy.sh                        # Bash SAM deploy script
├── .env.example
├── .gitignore
├── HACKATHON_DEMO.md
└── README.md
```

---

## Prerequisites

- **Node.js** 18+ (verified on v24.18.0)
- **Python** 3.11+ (verified on 3.14.6 via `uv`)
- **FFmpeg & FFprobe** on `PATH` (verified on FFmpeg 9.1)
- **Google Gemini API key** (for real video analysis and live camera checks)
- **Optional for AWS deployment:** AWS CLI, AWS SAM CLI, Docker Desktop

---

## Local Setup & Run Commands

### 1. Configure environment variables

Copy `.env.example` to `.env` at the project root and add your Gemini API key:

```powershell
Copy-Item .env.example .env
# Edit .env and set GEMINI_API_KEY=your_real_key
```

> Never commit `.env` or put `GEMINI_API_KEY` inside `frontend/` or any `VITE_*` variable.

### 2. Backend (FastAPI)

The virtual environment has already been created at `backend/.venv`. To recreate or run from scratch:

```powershell
cd d:\Andaz_Sa\backend
uv venv --python 3.14 .venv
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt
```

Start the backend server:

```powershell
cd d:\Andaz_Sa\backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

- Health check: `http://localhost:8000/api/health`
- Interactive OpenAPI docs: `http://localhost:8000/docs`

### 3. Frontend (React + Vite)

```powershell
cd d:\Andaz_Sa\frontend
npm.cmd install
npm.cmd run dev
```

Open `http://localhost:5173`. Vite proxies `/api` requests automatically to `http://127.0.0.1:8000` in development.

*(If you run against a deployed AWS Lambda Function URL, create `frontend/.env` with `VITE_API_BASE_URL=https://<your-function-url>` before building.)*

---

## API Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Runtime backend mode, FFmpeg availability, Gemini config status, models |
| `POST` | `/api/upload/presign` | Validate type/size and issue presigned S3 PUT URL (or local PUT URL) |
| `PUT` | `/api/upload/local/{key}` | Local-mode video upload receiver (disabled in AWS S3 mode) |
| `GET` | `/api/media/{key}` | Local-mode private media server (disabled in AWS S3 mode) |
| `POST` | `/api/recipes` | Validate upload object key and create recipe processing job |
| `GET` | `/api/recipes` | List all recipes with short-lived cover frame URLs |
| `GET` | `/api/recipes/{recipe_id}` | Full recipe JSON with short-lived frame URLs |
| `GET` | `/api/recipes/{recipe_id}/status` | Lightweight processing status for polling |
| `POST` | `/api/recipes/{recipe_id}/retry` | Safe retry for failed jobs (resets status & re-runs pipeline) |
| `DELETE` | `/api/recipes/{recipe_id}` | Remove a recipe record |
| `POST` | `/api/cooking/check` | Analyze a captured camera snapshot against the current step |
| `POST` | `/api/cooking/feedback` | Contextual recovery advice (Gemini or rule-based fallback) |

---

## Running Tests

### Backend tests

```powershell
& "d:\Andaz_Sa\backend\.venv\Scripts\pytest.exe" "d:\Andaz_Sa\backend\tests" -v
```

**Verified test results (local):**
- `20 passed in 4.18s` (0 warnings)
  - API upload validation, presign rejection of invalid types/sizes, traversal key rejection, lifecycle & retry (`test_api.py`)
  - Cooking state machine: single positive check never auto-advances, 2 reliable checks require user confirmation, unclear camera resets counter, overcooked alerts, rule-based recovery matching (`test_cooking_state_machine.py`)
  - Gemini JSON extraction (markdown fence stripping), Pydantic validation, malformed JSON handling (`test_gemini_validation.py`)
  - S3-triggered Lambda event parsing, duplicate event idempotency, wrong-bucket protection (`test_processor_lambda.py`)
  - Deterministic serving scaling (numeric only, qualitative preserved, unknown servings) and Pass 1/Pass 2 provenance isolation (`test_schemas_and_scaling.py`)
  - Real FFmpeg probe & frame extraction on a synthetic MP4 clip (`test_video_processor.py`)

### Frontend production build

```powershell
npm.cmd --prefix "d:\Andaz_Sa\frontend" run build
```

**Verified build result (local):**
- `tsc -b && vite build` succeeded with 0 errors (`dist/assets/index-A0tynmyG.js`, `dist/assets/index-BY_tjXVb.css`, `1596 modules transformed`).

---

## AWS Deployment (SAM + Container Image Lambda)

The AWS infrastructure template is defined in `infra/template.yaml` and includes:
- Private **Amazon S3** bucket (`uploads/`, `frames/`, `recipes/`), AES-256 encryption, Block Public Access, CORS for your frontend origin, 14-day lifecycle expiration on raw `uploads/`.
- **Amazon DynamoDB** table (`PAY_PER_REQUEST`, partition key `recipe_id`).
- **HTTP API Lambda** (`app.lambdas.api_handler.handler`) with a **Lambda Function URL**.
- **Video Processor Lambda** (`app.lambdas.processor_handler.handler`) packaged as a **Docker container image** (`backend/Dockerfile.lambda`) bundling static FFmpeg & FFprobe, triggered automatically by S3 `ObjectCreated` events under `uploads/`.

### Manual steps required to deploy to AWS

> **Note:** AWS CLI, SAM CLI, and Docker are not installed in this local workspace, so AWS deployment was **not executed or verified** here. Follow these steps from a machine with those tools and your AWS credentials configured:

1. **Install prerequisites:** AWS CLI v2, AWS SAM CLI, and Docker Desktop.
2. **Configure credentials:** Run `aws configure` (use an IAM user/role with permissions for S3, DynamoDB, Lambda, ECR, IAM, and CloudFormation).
3. **Review billing/free-tier eligibility:** This stack uses `PAY_PER_REQUEST` DynamoDB, Lambda on demand, and S3 standard storage. Review your AWS account's free-tier allowance before deploying.
4. **Deploy via PowerShell:**
   ```powershell
   .\infra\deploy.ps1 -EnvironmentName dev -Region ap-south-1 -FrontendOrigin "http://localhost:5173" -GeminiApiKey "YOUR_GEMINI_API_KEY"
   ```
   *(Or on macOS/Linux: `GEMINI_API_KEY=... ./infra/deploy.sh dev ap-south-1 http://localhost:5173`)*
5. **Connect frontend:** Copy the `ApiFunctionUrl` stack output into `frontend/.env` as `VITE_API_BASE_URL` (no trailing slash), then rebuild/deploy the frontend (e.g., S3/CloudFront, Amplify, Netlify, or Vercel).
6. **Production hardening recommendation:** Move `GEMINI_API_KEY` from Lambda env parameter to AWS SSM Parameter Store (`SecureString`) or Secrets Manager, and add authentication/API throttling before opening publicly.

---

## Security & Reliability Checklist

- Private S3 bucket (`BlockPublicAcls`, `RestrictPublicBuckets`, etc.); no public video access.
- Short-lived presigned PUT (15 min) and GET (1 hr) URLs.
- Strict file extension, MIME type, and max size validation on both client and server.
- Object key validation prevents path traversal and mismatched `recipe_id` references.
- CORS restricted to configured `CORS_ORIGINS`.
- Per-IP sliding-window rate limiting on upload and AI routes (`RATE_LIMIT_PER_MINUTE`).
- Idempotent S3 event claiming in DynamoDB prevents duplicate Lambda processing.
- API keys and signed URLs are never logged or sent to the frontend.
- Live camera permission requested only on explicit user click; sends single compressed JPEG frames, never continuous video streams.

---

## What Requires Manual Action Before Demo

1. Add your real **`GEMINI_API_KEY`** to `.env` (copy from `.env.example`) to run live video analysis and live camera visual checks.
2. *(Optional for AWS mode)* Install AWS CLI / SAM CLI / Docker and deploy `infra/template.yaml` using `infra/deploy.ps1` or `infra/deploy.sh`.
3. Update `FrontendOrigin` / `CORS_ORIGINS` if hosting the frontend on a domain other than `http://localhost:5173`.
