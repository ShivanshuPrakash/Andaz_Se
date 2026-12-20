#!/usr/bin/env bash
set -euo pipefail

# Deploy Andaaz Se AWS stack using AWS SAM CLI
# Prerequisites: aws cli (configured), sam cli, docker running.

ENV_NAME="${1:-dev}"
REGION="${2:-ap-south-1}"
FRONTEND_ORIGIN="${3:-http://localhost:5173}"
GEMINI_KEY="${GEMINI_API_KEY:-}"

if [[ -z "$GEMINI_KEY" ]]; then
  echo "ERROR: Set GEMINI_API_KEY environment variable before running."
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Building Andaaz Se SAM application..."
sam build --template-file "${SCRIPT_DIR}/template.yaml"

echo "Deploying Andaaz Se stack (${ENV_NAME}) in ${REGION}..."
sam deploy \
  --stack-name "andaaz-se-${ENV_NAME}" \
  --region "${REGION}" \
  --capabilities CAPABILITY_IAM \
  --resolve-s3 \
  --resolve-image-repos \
  --parameter-overrides \
    "EnvironmentName=${ENV_NAME}" \
    "FrontendOrigin=${FRONTEND_ORIGIN}" \
    "GeminiApiKey=${GEMINI_KEY}"

echo "Deployment complete. Copy ApiFunctionUrl into frontend/.env as VITE_API_BASE_URL."
