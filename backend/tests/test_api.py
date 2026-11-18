from unittest.mock import Mock
from decimal import Decimal

from fastapi.testclient import TestClient
import pytest

from backend.app import app
from backend.generator import GenerationError, get_generator
from backend.models import MODELS
from frontend.api_client import MODEL_NAMES
from frontend.api_client import parse_cost
from backend.pricing import estimate_cost


@pytest.fixture
def api():
    generator = Mock()
    generator.generate.side_effect = lambda prompt, model: {
        "format": "html", "html": "<!doctype html><html><body>Mockup</body></html>", "title": "Mockup",
        "model": model, "model_name": MODELS[model].name, "model_id": "test-profile",
        "region": "eu-central-1", "routing": "geographic", "elapsed_seconds": 1, "usage": {},
    }
    app.dependency_overrides[get_generator] = lambda: generator
    with TestClient(app) as client:
        yield client, generator
    app.dependency_overrides.clear()


def test_health_and_model_catalogue_do_not_invoke_generation(api):
    client, generator = api
    assert client.get("/health").json() == {"status": "ok"}
    catalogue = client.get("/api/models").json()
    assert catalogue["default"] == "sonnet-5.5"
    assert {model["id"] for model in catalogue["models"]} == set(MODEL_NAMES)
    generator.generate.assert_not_called()


@pytest.mark.parametrize("model", list(MODELS))
def test_valid_prompt_and_model_reach_generator(api, model):
    client, generator = api
    result = client.post("/api/mockups", json={"prompt": "  Crea un'app mobile  ", "model": model})
    assert result.status_code == 200
    assert result.json()["model"] == model
    generator.generate.assert_called_once_with("Crea un'app mobile", model)


@pytest.mark.parametrize("body", [
    {"prompt": " "}, {"prompt": "x" * 8001}, {"prompt": 123},
    {"prompt": "hello", "model": "arbitrary-model"}, {"prompt": "hello", "history": []},
])
def test_invalid_input_never_invokes_provider(api, body):
    client, generator = api
    result = client.post("/api/mockups", json=body)
    assert result.status_code == 422
    assert result.json()["error"]["code"] == "invalid_request"
    generator.generate.assert_not_called()


def test_provider_access_failure_is_structured(api):
    client, generator = api
    generator.generate.side_effect = GenerationError("model_access_denied", "Activate this model.", 403)
    result = client.post("/api/mockups", json={"prompt": "Make a design", "model": "fable-5.2"})
    assert result.status_code == 403
    assert result.json() == {"error": {"code": "model_access_denied", "message": "Activate this model."}}


def test_cost_is_preserved_through_api_serialization_and_client_parsing(api):
    client, generator = api
    payload = generator.generate.side_effect("Brief", "sonnet-5.5")
    payload["usage"] = {"input_tokens": 1000, "output_tokens": 2000}
    payload["cost"] = estimate_cost("sonnet-5.5", {"inputTokens": 1000, "outputTokens": 2000}, "eu.anthropic.claude-sonnet-5-5")
    generator.generate.side_effect = None
    generator.generate.return_value = payload
    result = client.post("/api/mockups", json={"prompt": "A mockup"})
    assert result.status_code == 200
    assert result.json()["cost"]["total_usd"] == "0.02420000"
    assert parse_cost(result.json()).total_usd == Decimal("0.02420000")


SOURCE = '<!doctype html><html><body><button id="save">Save</button><p>Keep me</p></body></html>'
SELECTION = {"selector": "#save", "tag": "button", "text": "Save", "html": '<button id="save">Save</button>'}


@pytest.mark.parametrize("model", list(MODELS))
def test_edit_contract_routes_current_document_selection_and_instruction(api, model):
    client, generator = api
    generator.edit.return_value = generator.generate.side_effect("Unused", model)
    result = client.post("/api/mockups/edits", json={
        "source_html": SOURCE, "selection": SELECTION, "instruction": "  Make this button green  ", "model": model,
    })
    assert result.status_code == 200
    assert result.json()["model"] == model
    generator.edit.assert_called_once_with(SOURCE, SELECTION, "Make this button green", model)
    generator.generate.assert_not_called()


@pytest.mark.parametrize("changes", [
    {"source_html": "<h1>Partial</h1>"}, {"instruction": " "}, {"instruction": "x" * 4001},
    {"selection": {**SELECTION, "html": "x" * 16001}}, {"selection": {**SELECTION, "tag": "<script>"}},
    {"selection": {**SELECTION, "extra": "not allowed"}}, {"model": "unknown"}, {"history": []},
])
def test_invalid_edit_never_invokes_models(api, changes):
    client, generator = api
    payload = {"source_html": SOURCE, "selection": SELECTION, "instruction": "Change the button"}
    result = client.post("/api/mockups/edits", json={**payload, **changes})
    assert result.status_code == 422
    assert result.json()["error"]["code"] == "invalid_request"
    generator.edit.assert_not_called()
    generator.generate.assert_not_called()


@pytest.mark.parametrize("model", list(MODELS))
def test_whole_edit_contract_needs_no_selection_and_uses_current_html(api, model):
    client, generator = api
    generator.edit.return_value = generator.generate.side_effect("Unused", model)
    result = client.post("/api/mockups/edits", json={
        "scope": "whole", "source_html": SOURCE, "instruction": "  Use a dark theme throughout  ", "model": model,
    })
    assert result.status_code == 200
    assert result.json()["model"] == model
    generator.edit.assert_called_once_with(SOURCE, None, "Use a dark theme throughout", model, scope="whole")
    generator.generate.assert_not_called()


@pytest.mark.parametrize("scope,selection", [("selected", None), ("whole", SELECTION), ("unknown", None), (None, None)])
def test_edit_scope_and_selection_must_agree_before_inference(api, scope, selection):
    client, generator = api
    response = client.post("/api/mockups/edits", json={
        "source_html": SOURCE, "instruction": "Change the theme", "scope": scope, "selection": selection,
    })
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"
    generator.edit.assert_not_called()
    generator.generate.assert_not_called()


def test_suggestions_survive_response_serialization_for_generation_and_edits(api):
    client, generator = api
    payload = generator.generate.side_effect("Brief", "sonnet-5.5")
    suggestions = [{"label": "Improve contrast", "instruction": "Increase the readability of the smaller text."}]
    payload["suggestions"] = suggestions
    generator.generate.side_effect = None
    generator.generate.return_value = payload
    generator.edit.return_value = payload
    assert client.post('/api/mockups', json={"prompt": "A mockup"}).json()["suggestions"] == suggestions
    assert client.post('/api/mockups/edits', json={"source_html": SOURCE, "scope": "whole", "instruction": "A new theme"}).json()["suggestions"] == suggestions
    assert generator.generate.call_count == generator.edit.call_count == 1
