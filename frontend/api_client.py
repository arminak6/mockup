"""HTTP boundary: the frontend never reads AWS credentials or calls AWS."""

from base64 import b64encode
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from http.client import HTTPException
import json
import math
import os
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


MAX_PROMPT_CHARS = 8_000
MAX_RESPONSE_BYTES = 5 * 1024 * 1024
HIGH_EFFORT_HTTP_TIMEOUT = 630
MAX_DOCUMENT_BYTES = 4 * 1024 * 1024
MAX_DOCUMENTS = 5
MAX_BRIEF_CHARS = 36_000
DOCUMENT_FORMATS = ("pdf", "docx", "txt")
READER_NAMES = {"nova-lite": "Amazon Nova Lite", "haiku-5.5": "Claude Haiku 5.5"}
MODEL_NAMES = {
    "sonnet-5.5": "Sonnet 5.5",
    "opus-5.5": "Opus 5.5",
    "haiku-5.5": "Haiku 5.5",
    "fable-5.2": "Fable 5.2",
}
EFFORT_NAMES = {
    "default": "App default",
    "adaptive": "Adaptive (model default)",
    "low": "Low",
    "medium": "Medium",
    "high": "High",
}
ERROR_MESSAGES = {
    "model_access_denied": "This model is not accessible in AWS. Check model activation, Marketplace permissions, and inference-profile access.",
    "retention_required": "This model requires an AWS data retention setting. Ask the AWS administrator to configure it.",
    "credentials_invalid": "AWS credentials are invalid or expired. Update the backend credential file and restart the backend.",
    "backend_configuration": "The backend's AWS configuration is invalid. Check its credential file and environment settings.",
    "template_unavailable": "The backend couldn't load the Sinergia template. Check the files in backend/template.",
    "model_configuration": "AWS rejected this model's configuration. Check its region, profile, and access prerequisites.",
    "rate_limited": "AWS throttled this model or its quota was exceeded. Wait, then try again.",
    "generation_timeout": "The model request timed out while waiting for Bedrock.",
    "output_truncated": "The model exhausted its token budget (reasoning plus HTML) before finishing. Ask for a more compact prototype with fewer sample items, or choose another model.",
    "model_refused": "The model could not generate this mockup. Try revising your brief.",
    "invalid_output": "The model did not return a complete HTML mockup. Please try again.",
    "provider_unavailable": "AWS could not complete generation. Please try again later.",
    "service_unavailable": "AWS reports this model is temporarily unavailable (503). Wait a moment and try again, or choose another model.",
    "backend_busy": "Two generations are already running. Try again shortly.",
    "document_read_failed": "The reader could not finish a usable project brief. Try fewer documents or choose the other reader.",
}


class ApiError(Exception):
    """A connection or response problem safe to display to the user."""

    def __init__(self, message: str, *, cost: "CostEstimate | None" = None, no_charge: bool = False):
        self.cost = cost
        self.no_charge = no_charge
        super().__init__(message)


@dataclass(frozen=True)
class CostEstimate:
    total_usd: Decimal
    input_usd: Decimal
    output_usd: Decimal
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class DocumentBrief:
    brief: str
    cost: CostEstimate | None


@dataclass(frozen=True)
class ImprovementSuggestion:
    label: str
    instruction: str


@dataclass(frozen=True)
class MockupResult:
    html: str
    title: str = "Your mockup"
    model: str = ""
    elapsed_seconds: float = 0
    cost: CostEstimate | None = None
    suggestions: tuple[ImprovementSuggestion, ...] = ()


def parse_suggestions(value) -> tuple[ImprovementSuggestion, ...]:
    if not isinstance(value, list):
        return ()
    result, labels, instructions = [], set(), set()
    for item in value[:8]:
        if not isinstance(item, dict):
            continue
        label, instruction = item.get("label"), item.get("instruction")
        if not isinstance(label, str) or not isinstance(instruction, str):
            continue
        label, instruction = " ".join(label.split()), instruction.strip()
        if not 1 <= len(label) <= 80 or not 1 <= len(instruction) <= 1000 or "\x00" in label + instruction:
            continue
        instruction_key = " ".join(instruction.split()).casefold()
        if label.casefold() in labels or instruction_key in instructions:
            continue
        result.append(ImprovementSuggestion(label, instruction))
        labels.add(label.casefold())
        instructions.add(instruction_key)
        if len(result) == 2:
            break
    return tuple(result)


def parse_cost(payload: dict) -> CostEstimate | None:
    cost, usage = payload.get("cost"), payload.get("usage")
    if not isinstance(cost, dict) or not isinstance(usage, dict):
        return None
    if cost.get("currency") != "USD" or cost.get("is_estimate") is not True:
        return None
    tokens = [usage.get("input_tokens"), usage.get("output_tokens")]
    if any(type(count) is not int or count < 0 for count in tokens):
        return None
    try:
        total, input_cost, output_cost = (Decimal(str(cost[name])) for name in ("total_usd", "input_usd", "output_usd"))
        if any(not amount.is_finite() or amount < 0 for amount in (total, input_cost, output_cost)):
            return None
        if abs(total - input_cost - output_cost) > Decimal("0.00000001"):
            return None
    except (KeyError, InvalidOperation, ValueError):
        return None
    return CostEstimate(total, input_cost, output_cost, tokens[0], tokens[1])


def validate_prompt(prompt: str) -> str:
    cleaned = prompt.strip()
    if not cleaned:
        raise ApiError("Describe your mockup before generating a preview.")
    if len(cleaned) > MAX_PROMPT_CHARS:
        raise ApiError(f"Keep your prompt under {MAX_PROMPT_CHARS:,} characters.")
    return cleaned


def generate_mockup(prompt: str, model: str = "sonnet-5.5", *, document_brief: str | None = None,
                    effort: str = "default") -> MockupResult:
    """Make exactly one request using configuration from the server environment."""
    body = {"prompt": validate_prompt(prompt), "model": model}
    if document_brief is not None:
        body["document_brief"] = document_brief
    return _request_mockup("/api/mockups", body, model, effort=effort)


def read_documents(files: list[tuple[str, bytes]], model: str, *, extended_thinking: bool = False) -> DocumentBrief:
    if model not in READER_NAMES:
        raise ApiError("Choose one of the supported document readers.")
    documents = [{"format": extension, "data": b64encode(data).decode("ascii")} for extension, data in files]
    body = {"model": model, "documents": documents}
    if extended_thinking:
        body["extended_thinking"] = True
    payload = _request("/api/mockups/document-brief", body, READER_NAMES[model])
    brief, cost = payload.get("brief"), parse_cost(payload)
    if payload.get("model") != model or not isinstance(brief, str) or not 1 <= len(brief.strip()) <= MAX_BRIEF_CHARS:
        raise ApiError("The backend returned an invalid project brief.", cost=cost)
    return DocumentBrief(brief.strip(), cost)


def valid_selection(value) -> dict | None:
    if not isinstance(value, dict):
        return None
    limits = {"selector": 2000, "tag": 80, "text": 500, "html": 16000}
    if any(not isinstance(value.get(key), str) or len(value[key]) > limit for key, limit in limits.items()):
        return None
    if any(not value[key].strip() for key in ("selector", "tag", "html")):
        return None
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9:_-]*", value["tag"]):
        return None
    return {key: value[key] for key in limits}


def edit_mockup(source_html: str, selection: dict | None, instruction: str, model: str, *,
                scope: str = "selected", effort: str = "default",
                project_context: dict | None = None) -> MockupResult:
    instruction = instruction.strip()
    if not instruction or len(instruction) > 4000:
        raise ApiError("Describe the change in 1–4,000 characters.")
    if scope not in {"selected", "whole"}:
        raise ApiError("Choose whether to edit a selected part or the whole mockup.")
    if scope == "selected":
        selection = valid_selection(selection)
        if selection is None:
            raise ApiError("Select an element in the current preview before requesting a change.")
    elif selection is not None:
        raise ApiError("Whole-mockup edits do not use an element selection.")
    if not isinstance(source_html, str) or not source_html.strip() or len(source_html.encode("utf-8")) > 2 * 1024 * 1024:
        raise ApiError("The current HTML is missing or too large to edit.")
    body = {"source_html": source_html, "instruction": instruction, "model": model}
    if scope == "whole":
        body["scope"] = "whole"
    else:
        body["selection"] = selection
    if project_context is not None:
        body["project_context"] = project_context
    return _request_mockup("/api/mockups/edits", body, model, effort=effort)


def _request_mockup(path: str, body: dict, model: str, *, effort: str) -> MockupResult:
    if model not in MODEL_NAMES:
        raise ApiError("Choose one of the supported Claude models.")
    if effort not in EFFORT_NAMES:
        raise ApiError("Choose a supported effort level.")
    if effort != "default":
        body["effort"] = effort
    # Either default may resolve to High on the backend.
    minimum_timeout = HIGH_EFFORT_HTTP_TIMEOUT if effort in {"default", "adaptive", "high"} else 0
    payload = _request(path, body, MODEL_NAMES[model], minimum_timeout=minimum_timeout)
    cost = parse_cost(payload)
    if payload.get("format") != "html":
        raise ApiError("The backend must return a mockup in HTML format.", cost=cost)
    if payload.get("model") != model:
        raise ApiError("The backend returned a result for a different or unspecified model.", cost=cost)
    html = payload.get("html")
    if not isinstance(html, str) or not html.strip():
        raise ApiError("The backend returned an empty or invalid HTML mockup.", cost=cost)
    title = payload.get("title", "Your mockup")
    if not isinstance(title, str) or not title.strip():
        title = "Your mockup"
    elapsed = payload.get("elapsed_seconds", 0)
    if not isinstance(elapsed, (int, float)) or not math.isfinite(elapsed) or elapsed < 0:
        elapsed = 0
    return MockupResult(html=html, title=title.strip()[:160], model=model, elapsed_seconds=elapsed,
                        cost=cost, suggestions=parse_suggestions(payload.get("suggestions")))


def _request(path: str, body: dict, model_name: str, *, minimum_timeout: int = 0) -> dict:
    base_url = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")
    try:
        parsed = urlsplit(base_url)
        valid_url = (
            parsed.scheme in {"http", "https"}
            and parsed.hostname
            and not parsed.username
            and not parsed.password
            and not parsed.query
            and not parsed.fragment
        )
    except ValueError:
        valid_url = False
    if not valid_url:
        raise ApiError("The backend address is invalid. Check BACKEND_URL.")

    try:
        timeout = float(os.getenv("BACKEND_TIMEOUT_SECONDS", "330"))
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError
    except ValueError:
        raise ApiError("BACKEND_TIMEOUT_SECONDS must be a positive number.") from None
    timeout = max(timeout, minimum_timeout)

    request = Request(
        f"{base_url}{path}",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        cost = None
        try:
            error_payload = json.loads(exc.read(16 * 1024))
            error = error_payload.get("error", {})
            error_code = error.get("code")
            if isinstance(error_code, str):
                cost = parse_cost(error_payload)
        except (ValueError, AttributeError, OSError):
            error_code = None
        if error_code == "invalid_documents":
            message = error.get("message")
            if isinstance(message, str) and 0 < len(message) <= 250:
                raise ApiError(message, no_charge=True) from None
        if isinstance(error_code, str) and error_code in ERROR_MESSAGES:
            raise ApiError(f"{model_name}: {ERROR_MESSAGES[error_code]}", cost=cost) from None
        messages = {
            400: "The backend could not accept this prompt. Try rephrasing it.",
            401: "The backend requires authentication. Check its configuration.",
            403: "The backend denied this request. Check its access configuration.",
            404: "The mockup endpoint is unavailable. Check the backend address.",
            422: "The backend rejected this prompt. Try a different description.",
            429: "Too many requests. Wait a moment, then try again.",
            503: "The generation service is temporarily unavailable. Try again shortly.",
            504: "Generation took too long. Try a shorter prompt.",
        }
        raise ApiError(messages.get(exc.code, "The model request failed. Please try again."), cost=cost) from None
    except (TimeoutError, URLError, OSError, HTTPException):
        raise ApiError(
            "Could not reach the backend, or the request timed out. "
            "Check that it is running, then try again."
        ) from None

    if len(raw) > MAX_RESPONSE_BYTES:
        raise ApiError("The backend response is too large to preview.")
    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        raise ApiError("The backend returned an invalid JSON response.") from None
    if not isinstance(payload, dict):
        raise ApiError("The backend returned an invalid JSON response.")
    return payload
