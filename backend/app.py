"""Run from the repository root: python -m uvicorn backend.app:app --port 8000."""

from typing import Annotated, Literal
from decimal import Decimal

from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.config import ConfigurationError
from backend.documents import DocumentUpload, MAX_BRIEF_CHARS, MAX_FILES
from backend.generator import GenerationError, MockupGenerator, get_generator, parse_document
from backend.models import DOCUMENT_READERS, MODELS, EffortChoice, ModelKey, ReaderKey


app = FastAPI(title="Mockup Studio API", version="1.0.0")


class ProjectContext(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt: str = Field(min_length=1, max_length=8000, strict=True)
    document_brief: str | None = Field(default=None, min_length=1, max_length=MAX_BRIEF_CHARS, strict=True)

    @field_validator("prompt", "document_brief", mode="before")
    @classmethod
    def trim_prompt(cls, value):
        return value.strip() if isinstance(value, str) else value


class MockupRequest(ProjectContext):
    model: ModelKey = "sonnet-5.5"
    effort: EffortChoice | None = None


class DocumentBriefRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: ReaderKey
    documents: list[DocumentUpload] = Field(min_length=1, max_length=MAX_FILES)
    extended_thinking: bool = Field(default=False, strict=True)


class SelectedElement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    selector: str = Field(min_length=1, max_length=2000, strict=True)
    tag: str = Field(min_length=1, max_length=80, pattern=r"^[a-zA-Z][a-zA-Z0-9:_-]*$", strict=True)
    text: str = Field(max_length=500, strict=True)
    html: str = Field(min_length=1, max_length=16000, strict=True)


class MockupEditRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_html: str = Field(min_length=1, max_length=2 * 1024 * 1024, strict=True)
    scope: Literal["selected", "whole"] = "selected"
    selection: SelectedElement | None = None
    instruction: str = Field(min_length=1, max_length=4000, strict=True)
    model: ModelKey = "sonnet-5.5"
    effort: EffortChoice | None = None
    project_context: ProjectContext | None = None

    @model_validator(mode="after")
    def selection_matches_scope(self):
        if (self.scope == "selected") != (self.selection is not None):
            raise ValueError("Selected-part edits require a selection; whole-mockup edits must omit it.")
        return self

    @field_validator("instruction", mode="before")
    @classmethod
    def trim_instruction(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("source_html")
    @classmethod
    def complete_document(cls, value):
        try:
            parse_document(value)
        except GenerationError:
            raise ValueError("Provide a complete HTML document within 2 MiB.") from None
        return value


class CostEstimate(BaseModel):
    currency: Literal["USD"]
    is_estimate: Literal[True]
    input_usd: Decimal = Field(ge=0)
    output_usd: Decimal = Field(ge=0)
    total_usd: Decimal = Field(ge=0)
    input_rate_per_million: Decimal = Field(ge=0)
    output_rate_per_million: Decimal = Field(ge=0)
    rates_as_of: str


class DocumentBriefResponse(BaseModel):
    model: ReaderKey
    brief: str
    usage: dict[str, int]
    cost: CostEstimate | None = None


class ImprovementSuggestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(min_length=1, max_length=80, strict=True)
    instruction: str = Field(min_length=1, max_length=1000, strict=True)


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
    suggestions: list[ImprovementSuggestion] = Field(default_factory=list, max_length=2)


@app.exception_handler(GenerationError)
async def generation_error_handler(request, error):
    return JSONResponse(status_code=error.status, content={
        "error": {"code": error.code, "message": error.message},
        **error.billing,
    })


@app.exception_handler(ConfigurationError)
async def configuration_error_handler(request, error):
    return JSONResponse(status_code=503, content={"error": {"code": "backend_configuration", "message": str(error)}})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request, error):
    if request.url.path == "/api/mockups/document-brief":
        return JSONResponse(status_code=422, content={"error": {
            "code": "invalid_documents",
            "message": "Choose a supported reader and upload up to 5 PDF, DOCX or TXT files totaling 4 MiB or less.",
        }})
    if request.url.path == "/api/mockups/edits":
        return JSONResponse(status_code=422, content={"error": {"code": "invalid_request", "message": "Provide complete HTML, a supported model and an instruction of 1–4,000 characters. Selected-part edits require a selection; whole-mockup edits must omit it."}})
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
    ], "document_readers": [
        {"id": spec.key, "name": spec.name} for spec in DOCUMENT_READERS.values()
    ]}


@app.post("/api/mockups", response_model=MockupResponse)
def mockup(body: MockupRequest, generator: Annotated[MockupGenerator, Depends(get_generator)]):
    options = body.model_dump(include={"document_brief", "effort"}, exclude_none=True)
    return generator.generate(body.prompt, body.model, **options)


@app.post("/api/mockups/document-brief", response_model=DocumentBriefResponse)
def document_brief(body: DocumentBriefRequest, generator: Annotated[MockupGenerator, Depends(get_generator)]):
    return generator.read_documents(body.documents, body.model, extended_thinking=body.extended_thinking)


@app.post("/api/mockups/edits", response_model=MockupResponse)
def edit_mockup(body: MockupEditRequest, generator: Annotated[MockupGenerator, Depends(get_generator)]):
    options = body.model_dump(include={"effort", "project_context"}, exclude_none=True)
    if body.scope == "whole":
        return generator.edit(body.source_html, None, body.instruction, body.model, scope="whole", **options)
    return generator.edit(body.source_html, body.selection.model_dump(), body.instruction, body.model, **options)
