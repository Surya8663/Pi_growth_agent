
from fastapi import FastAPI

from backend.app.api.routes import router

from backend.app.api.schemas import (
    HealthResponse
)


app = FastAPI(
    title="Pi Growth Agent API",
    description=(
        "Independent Agentic AI prototype for "
        "merchant growth intelligence using "
        "synthetic advertising and payment data."
    ),
    version="0.1.0"
)


app.include_router(router)


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["System"]
)
def health_check():

    return HealthResponse(
        status="ok",
        service="Pi Growth Agent",
        version="0.1.0",
        mode="simulation"
    )
