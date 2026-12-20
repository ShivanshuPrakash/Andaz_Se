# Deploy Andaaz Se AWS stack using AWS SAM CLI
# Prerequisites: aws cli (configured), sam cli, docker running.
# NOTE: Review AWS free-tier / billing before deploying. This script does NOT auto-upgrade your account.

param(
    [string]$EnvironmentName = "dev",
    [string]$Region = "ap-south-1",
    [string]$FrontendOrigin = "http://localhost:5173",
    [Parameter(Mandatory=$true)][string]$GeminiApiKey
)

$ErrorActionPreference = "Stop"

Write-Host "Building Andaaz Se SAM application..." -ForegroundColor Cyan
sam build --template-file "$PSScriptRoot\template.yaml"

Write-Host "Deploying Andaaz Se stack to region $Region..." -ForegroundColor Cyan
sam deploy `
    --stack-name "andaaz-se-$EnvironmentName" `
    --region $Region `
    --capabilities CAPABILITY_IAM `
    --resolve-s3 `
    --resolve-image-repos `
    --parameter-overrides `
        "EnvironmentName=$EnvironmentName" `
        "FrontendOrigin=$FrontendOrigin" `
        "GeminiApiKey=$GeminiApiKey"

Write-Host "Deployment complete. Copy ApiFunctionUrl output into frontend/.env as VITE_API_BASE_URL." -ForegroundColor Green
