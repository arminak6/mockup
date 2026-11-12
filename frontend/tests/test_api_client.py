import json
from decimal import Decimal

import pytest

from frontend.api_client import ApiError, MAX_RESPONSE_BYTES, generate_mockup, edit_mockup


def test_single_prompt_contract_over_http(backend):
    result = generate_mockup("  Build a café homepage  ")
    assert backend["requests"] == [("/api/mockups", {"prompt": "Build a café homepage", "model": "sonnet-5.5"})]
    assert result.html == "<h1>Hello</h1>"
    assert result.title == "Test design"
    assert result.cost.total_usd == Decimal("0.02420000")


def test_edit_contract_over_http_preserves_context_and_cost(backend):
    html = '<!doctype html><html><body><button id="go">Go</button></body></html>'
    selection = {"selector": "#go", "tag": "button", "text": "Go", "html": '<button id="go">Go</button>'}
    result = edit_mockup(html, selection, "  Make it green  ", "sonnet-5.5")
    assert backend["requests"] == [("/api/mockups/edits", {
        "source_html": html, "selection": selection, "instruction": "Make it green", "model": "sonnet-5.5",
    })]
    assert result.cost.total_usd == Decimal("0.02420000")


@pytest.mark.parametrize("model", ["sonnet-5.5", "opus-5.5", "haiku-5.5", "fable-5.2"])
def test_whole_edit_contract_omits_selection_and_preserves_model_cost(backend, model):
    payload = json.loads(backend["body"])
    payload["model"] = model
    backend["body"] = json.dumps(payload).encode()
    html = '<!doctype html><html><body><h1>Keep this app</h1></body></html>'
    result = edit_mockup(html, None, "  Make the whole app dark  ", model, scope="whole")
    assert backend["requests"] == [("/api/mockups/edits", {
        "source_html": html, "scope": "whole", "instruction": "Make the whole app dark", "model": model,
    })]
    assert result.model == model and result.cost.total_usd == Decimal("0.02420000")


@pytest.mark.parametrize("scope,selection,instruction", [("unknown", None, "Change it"), ("whole", {}, "Change it"), ("whole", None, " ")])
def test_invalid_whole_edit_is_not_sent(backend, scope, selection, instruction):
    with pytest.raises(ApiError):
        edit_mockup("<html></html>", selection, instruction, "sonnet-5.5", scope=scope)
    assert not backend["requests"]


@pytest.mark.parametrize("selection,instruction", [(None, "Change it"), ({}, "Change it"),
    ({"selector": "x", "tag": "<script>", "text": "", "html": "x"}, "Change it"),
    ({"selector": "x", "tag": "p", "text": "", "html": "x"}, " ")])
def test_invalid_edit_is_not_sent(backend, selection, instruction):
    with pytest.raises(ApiError):
        edit_mockup("<html></html>", selection, instruction, "sonnet-5.5")
    assert not backend["requests"]


@pytest.mark.parametrize("prompt", ["", " \n ", "x" * 8001])
def test_invalid_prompt_never_calls_backend(backend, prompt):
    with pytest.raises(ApiError):
        generate_mockup(prompt)
    assert backend["requests"] == []


@pytest.mark.parametrize("body", [b"not json", b"[]", b"null", b"{}", b'{"format":"image"}', b'{"format":"html","html":" "}'])
def test_invalid_response_is_actionable(backend, body):
    backend["body"] = body
    with pytest.raises(ApiError):
        generate_mockup("Make a homepage")


def test_throttling_is_not_retried_or_leaked(backend):
    backend["status"] = 429
    backend["body"] = b'{"detail":"private-provider-details"}'
    with pytest.raises(ApiError, match="Too many requests") as error:
        generate_mockup("Make a homepage")
    assert "private-provider-details" not in str(error.value)
    assert len(backend["requests"]) == 1


def test_large_response_is_rejected(backend):
    backend["body"] = b" " * (MAX_RESPONSE_BYTES + 1)
    with pytest.raises(ApiError, match="too large"):
        generate_mockup("Make a homepage")


@pytest.mark.parametrize("timeout", ["zero", "0", "-1", "nan", "inf"])
def test_invalid_timeout_never_calls_backend(backend, monkeypatch, timeout):
    monkeypatch.setenv("BACKEND_TIMEOUT_SECONDS", timeout)
    with pytest.raises(ApiError, match="positive number"):
        generate_mockup("Make a homepage")
    assert backend["requests"] == []


def test_title_is_optional(backend):
    backend["body"] = json.dumps({"format": "html", "html": "<h1>Hello</h1>", "model": "sonnet-5.5"}).encode()
    assert generate_mockup("Make a homepage").title == "Your mockup"


def test_wrong_model_result_is_rejected(backend):
    with pytest.raises(ApiError, match="different"):
        generate_mockup("Make a homepage", "haiku-5.5")


def test_model_access_error_shows_safe_actionable_message(backend):
    backend["status"] = 403
    backend["body"] = json.dumps({"error": {"code": "model_access_denied", "message": "private details"}}).encode()
    with pytest.raises(ApiError, match="Sonnet 5.5.*activation") as error:
        generate_mockup("Make a homepage")
    assert "private details" not in str(error.value)


def test_aws_capacity_error_is_specific_and_not_retried(backend):
    backend["status"] = 503
    backend["body"] = json.dumps({"error": {"code": "service_unavailable", "message": "private provider details"}}).encode()
    with pytest.raises(ApiError, match=r"Fable 5.2.*temporarily unavailable \(503\)") as error:
        generate_mockup("Make a homepage", "fable-5.2")
    assert "private provider details" not in str(error.value)
    assert len(backend["requests"]) == 1


def test_unsupported_model_never_calls_backend(backend):
    with pytest.raises(ApiError, match="supported"):
        generate_mockup("Make a homepage", "arbitrary-model")
    assert not backend["requests"]


@pytest.mark.parametrize("cost", [None, {}, {"currency": "EUR"}, {"currency": "USD", "is_estimate": True, "total_usd": "NaN", "input_usd": "0", "output_usd": "0"}])
def test_missing_or_invalid_cost_does_not_discard_successful_html(backend, cost):
    payload = json.loads(backend["body"])
    payload["cost"] = cost
    backend["body"] = json.dumps(payload).encode()
    result = generate_mockup("Make a homepage")
    assert result.html == "<h1>Hello</h1>"
    assert result.cost is None
