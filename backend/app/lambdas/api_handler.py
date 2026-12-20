"""HTTP API AWS Lambda handler wrapping the FastAPI app via Mangum.

Used behind a Lambda Function URL (or API Gateway HTTP API).
"""

from __future__ import annotations

from mangum import Mangum

from app.main import app

handler = Mangum(app, lifespan="auto")
