# Andaaz Se AWS Architecture

Andaaz Se uses a serverless AWS design for the optional cloud mode. Local development uses filesystem storage and a local JSON repository instead.

## Services and Responsibilities

- **Amazon S3** — Stores private raw uploads under `uploads/`, FFmpeg frames under `frames/`, generated recipe JSON under `recipes/`, optional Transcribe audio under `audio/`, and transcript JSON under `transcripts/`.
- **API Lambda** — Runs the FastAPI application through Mangum. It handles upload presigning, recipe CRUD/status/retry, cooking checks, feedback, and Hindi/English speech.
- **Lambda Function URL** — Exposes the API Lambda over HTTPS. The template currently uses `AuthType: NONE`, so authentication remains a production hardening item.
- **Video Processor Lambda** — Runs as a container image with FFmpeg/FFprobe. It is triggered by `ObjectCreated` events under `uploads/`, processes the video, calls Gemini, writes frames/recipe JSON to S3, and updates status.
- **Amazon DynamoDB** — Stores recipe metadata/status, compact recipe snapshots, and Transcribe/event idempotency state.
- **Amazon Transcribe** — Optional extra evidence for the processor. When enabled, it transcribes uploaded audio and writes timestamped transcript JSON to S3. The pipeline continues if Transcribe fails.

```mermaid
flowchart LR
    Browser[React frontend]
    API[API Lambda + Function URL]
    S3[(Amazon S3)]
    DDB[(Amazon DynamoDB)]
    Processor[Video Processor Lambda\nContainer + FFmpeg]
    Gemini[Google Gemini API]
    Transcribe[Amazon Transcribe]

    Browser -->|presign / recipe / status / camera| API
    API -->|presigned PUT/GET| Browser
    Browser -->|direct video PUT| S3
    S3 -->|ObjectCreated uploads/| Processor
    Processor -->|conditional claim/status| DDB
    Processor -->|download video + upload frames/audio| S3
    Processor -->|Pass 1 / Pass 2 / live evidence| Gemini
    Processor -->|optional audio job| Transcribe
    Transcribe -->|transcript JSON| S3
    Processor -->|recipe JSON + status| S3
    Processor -->|metadata/status| DDB
    API -->|read/write metadata| DDB
    API -->|presigned media URLs| S3
```

## What Has Been Tested

### Tested locally

- SAM template syntax and lint validation with `sam validate --lint`.
- SAM build for both the Python 3.12 API Lambda and container-image processor Lambda.
- Local FastAPI upload/presign flow.
- Local FFmpeg extraction.
- Local Gemini text/vision integration in prior development checks.
- Mocked Transcribe parsing and failure behavior.

### Not tested on real AWS

- S3 presigned upload/read behavior.
- S3 ObjectCreated event triggering.
- DynamoDB repository behavior.
- Lambda Function URL exposure.
- API/processor Lambda execution in AWS.
- IAM permissions for Transcribe.
- Real Amazon Transcribe jobs or transcript output.
- Real AWS deployment.

No AWS deployment was performed for this task.
