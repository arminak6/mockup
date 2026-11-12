"""Run from the repository root: python -m uvicorn backend.app:app --port 8000."""

from typing import Annotated, Literal
from decimal import Decimal

from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.config import ConfigurationError
from backend.generator import GenerationError, MockupGenerator, get_generator
from backend.models import MODELS, ModelKey


app = FastAPI(title="Mockup Studio API", version="1.0.0")


class MockupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt: str = Field(min_length=1, max_length=8000, strict=True)
    model: ModelKey = "sonnet-5.5"

    @field_validator("prompt", mode="before")
    @classmethod
    def trim_prompt(cls, value):
        return value.strip() if isinstance(value, str) else value


class CostEstimate(BaseModel):
    currency: Literal["USD"]
    is_estimate: Literal[True]
    input_usd: Decimal = Field(ge=0)
    output_usd: Decimal = Field(ge=0)
    total_usd: Decimal = Field(ge=0)
    input_rate_per_million: Decimal = Field(ge=0)
    output_rate_per_million: Decimal = Field(ge=0)
    rates_as_of: str


class MockupResponse(BaseModel):
    format: Literal["html"]
    html: str
    title: str
    model: ModelKey
    model_name: str
    model_id: str
    region: str
    routing: Literal["global", "geographic"]
    elapsed_seconds: float
    usage: dict[str, int]
    cost: CostEstimate | None = None


@app.exception_handler(GenerationError)
async def generation_error_handler(request, error):
    return JSONResponse(status_code=error.status, content={"error": {"code": error.code, "message": error.message}})


@app.exception_handler(ConfigurationError)
async def configuration_error_handler(request, error):
    return JSONResponse(status_code=503, content={"error": {"code": "backend_configuration", "message": str(error)}})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request, error):
    return JSONResponse(status_code=422, content={"error": {"code": "invalid_request", "message": "Provide a prompt of 1–8,000 characters and a supported model."}})


@app.get("/health")
def health():
    # Liveness check only: never triggers AWS inference or activation.
    return {"status": "ok"}


@app.get("/api/models")
def models():
    return {"default": "sonnet-5.5", "models": [
        {"id": spec.key, "name": spec.name, "global_routing": spec.global_only}
        for spec in MODELS.values()
    ]}


@app.post("/api/mockups", response_model=MockupResponse)
def mockup(body: MockupRequest, generator: Annotated[MockupGenerator, Depends(get_generator)]):
    return generator.generate(body.prompt, body.model)
