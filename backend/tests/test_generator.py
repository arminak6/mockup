from unittest.mock import Mock
import json

from botocore.exceptions import ClientError, ReadTimeoutError
import pytest

from backend.generator import GenerationError, MockupGenerator, parse_document
from backend.config import ConfigurationError


HTML = '<!doctype html><html lang="it"><head><title>BEALERT</title></head><body><h1>Mappa</h1></body></html>'


def response(stop="end_turn", html=HTML):
    return {
        "stopReason": stop,
        "output": {"message": {"content": [
            {"reasoningContent": {"reasoningText": {"text": "private reasoning", "signature": "private"}}},
            {"text": html},
        ]}},
        "usage": {"inputTokens": 10, "outputTokens": 20},
    }


@pytest.fixture
def generator(monkeypatch):
    instance = MockupGenerator()
    runtime = Mock()
    runtime.converse.return_value = response()
    monkeypatch.setattr(instance, "runtime", Mock(return_value=runtime))
    return instance, runtime


@pytest.mark.parametrize("model,profile", [
    ("sonnet-5.5", "eu.anthropic.claude-sonnet-5-5"),
    ("opus-5.5", "eu.anthropic.claude-opus-5-5"),
    ("haiku-5.5", "eu.anthropic.claude-haiku-5-5"),
    ("fable-5.2", "global.anthropic.claude-fable-5-2"),
])
def test_each_model_routes_once_and_discards_reasoning(generator, model, profile):
    service, runtime = generator
    result = service.generate("Crea un mockup BEALERT", model)
    runtime.converse.assert_called_once()
    request = runtime.converse.call_args.kwargs
    assert request["modelId"] == profile
    assert request["messages"] == [{"role": "user", "content": [{"text": "Crea un mockup BEALERT"}]}]
    assert result["model"] == model
    assert result["html"] == HTML
    assert result["title"] == "BEALERT"
    assert "private reasoning" not in str(result)
    assert result["usage"] == {"input_tokens": 10, "output_tokens": 20}
    assert result["cost"]["currency"] == "USD"
    assert result["cost"]["is_estimate"] is True


@pytest.mark.parametrize("stop,code", [("max_tokens", "output_truncated"), ("refusal", "model_refused"), ("tool_use", "invalid_output")])
def test_incomplete_or_refused_output_is_not_shown_as_success(generator, stop, code):
    service, runtime = generator
    runtime.converse.return_value = response(stop)
    with pytest.raises(GenerationError) as error:
        service.generate("Make a mockup", "sonnet-5.5")
    assert error.value.code == code


@pytest.mark.parametrize("configured,expected", [(None, 64000), ("32000", 32000)])
def test_output_budget_default_and_explicit_override_reach_aws(monkeypatch, configured, expected):
    if configured is None:
        monkeypatch.delenv("BEDROCK_MAX_TOKENS")
    else:
        monkeypatch.setenv("BEDROCK_MAX_TOKENS", configured)
    service = MockupGenerator()
    runtime = Mock()
    runtime.converse.return_value = response()
    monkeypatch.setattr(service, "runtime", Mock(return_value=runtime))
    service.generate("Make a mockup", "haiku-5.5")
    runtime.converse.assert_called_once()
    assert runtime.converse.call_args.kwargs["inferenceConfig"]["maxTokens"] == expected


def test_truncation_logs_counts_without_content_and_never_retries(generator, caplog):
    service, runtime = generator
    runtime.converse.return_value = response("max_tokens", html="private-generated-html")
    with pytest.raises(GenerationError) as error:
        service.generate("private-design-brief", "haiku-5.5")
    assert error.value.code == "output_truncated"
    runtime.converse.assert_called_once()
    assert "haiku-5.5" in caplog.text
    assert "max_tokens=16000" in caplog.text
    assert "output_tokens=20" in caplog.text
    assert "text_chars=22" in caplog.text
    for secret in ("private-generated-html", "private-design-brief", "private reasoning"):
        assert secret not in caplog.text
    # The failed request releases its concurrency slot.
    runtime.converse.return_value = response()
    assert service.generate("Another mockup", "haiku-5.5")["html"] == HTML


@pytest.mark.parametrize("aws_code,message,expected", [
    ("AccessDeniedException", "private account details", "model_access_denied"),
    ("AccessDeniedException", "Data retention opt-in required: private", "retention_required"),
    ("ExpiredTokenException", "secret-token", "credentials_invalid"),
    ("ThrottlingException", "private quota", "rate_limited"),
    ("ValidationException", "private configuration", "model_configuration"),
    ("ServiceUnavailableException", "private provider capacity details", "service_unavailable"),
])
def test_provider_errors_are_safe_and_never_retried(generator, aws_code, message, expected):
    service, runtime = generator
    runtime.converse.side_effect = ClientError({"Error": {"Code": aws_code, "Message": message}}, "Converse")
    with pytest.raises(GenerationError) as error:
        service.generate("Make a mockup", "sonnet-5.5")
    assert error.value.code == expected
    assert message not in error.value.message
    runtime.converse.assert_called_once()


def test_timeout_releases_generation_slot(generator):
    service, runtime = generator
    runtime.converse.side_effect = ReadTimeoutError(endpoint_url="https://example.invalid")
    for _ in range(3):
        with pytest.raises(GenerationError) as error:
            service.generate("Make a mockup", "sonnet-5.5")
        assert error.value.code == "generation_timeout"


def test_server_config_can_route_same_model_to_another_region(generator, monkeypatch):
    service, runtime = generator
    monkeypatch.setenv("BEDROCK_SONNET_REGION", "us-east-1")
    result = service.generate("Make a mockup", "sonnet-5.5")
    service.runtime.assert_called_once_with("us-east-1")
    assert result["model_id"] == "us.anthropic.claude-sonnet-5-5"


def test_fenced_html_is_normalized_and_partial_html_rejected():
    assert parse_document(f"```html\n{HTML}\n```") == (HTML, "BEALERT")
    with pytest.raises(GenerationError, match="complete HTML"):
        parse_document("<h1>unfinished")


def test_interactive_document_keeps_its_script_source():
    html = HTML.replace("</body>", "<script>const messages = [1, 2].filter(value => value < 2); document.querySelector('h1').onclick = () => document.body.dataset.clicked = 'yes';</script></body>")
    document, title = parse_document(html)
    assert document == html
    assert title == "BEALERT"


def test_profile_override_cannot_switch_the_selected_model(generator, monkeypatch):
    service, runtime = generator
    monkeypatch.setenv("BEDROCK_SONNET_PROFILE_ID", "eu.anthropic.claude-opus-5-5")
    with pytest.raises(ConfigurationError, match="same model"):
        service.generate("Make a mockup", "sonnet-5.5")
    runtime.converse.assert_not_called()


@pytest.mark.parametrize("model", ["sonnet-5.5", "opus-5.5", "haiku-5.5", "fable-5.2"])
def test_edit_sends_full_context_once_with_preservation_instructions(generator, model):
    service, runtime = generator
    selection = {"selector": "h1", "tag": "h1", "text": "Mappa", "html": "<h1>Mappa</h1>"}
    result = service.edit(HTML, selection, "Rename this heading to Map", model)
    runtime.converse.assert_called_once()
    request = runtime.converse.call_args.kwargs
    assert json.loads(request["messages"][0]["content"][0]["text"]) == {
        "source_html": HTML, "selection": selection, "instruction": "Rename this heading to Map",
    }
    assert "Preserve unrelated content" in request["system"][0]["text"]
    assert "ENTIRE updated standalone HTML" in request["system"][0]["text"]
    assert result["model"] == model
    assert result["html"] == HTML
    assert result["cost"] is not None


def test_truncated_edit_is_never_returned_or_retried(generator):
    service, runtime = generator
    runtime.converse.return_value = response("max_tokens")
    with pytest.raises(GenerationError) as error:
        service.edit(HTML, {"selector": "h1"}, "Change it", "haiku-5.5")
    assert error.value.code == "output_truncated"
    runtime.converse.assert_called_once()


@pytest.mark.parametrize("model", ["sonnet-5.5", "opus-5.5", "haiku-5.5", "fable-5.2"])
def test_whole_edit_sends_current_html_and_explicit_scope_in_one_model_call(generator, model):
    service, runtime = generator
    result = service.edit(HTML, None, "Use a dark theme throughout", model, scope="whole")
    runtime.converse.assert_called_once()
    request = runtime.converse.call_args.kwargs
    assert json.loads(request["messages"][0]["content"][0]["text"]) == {
        "source_html": HTML, "scope": "whole", "instruction": "Use a dark theme throughout",
    }
    system = request["system"][0]["text"]
    assert "Scope: whole mockup" in system and "Scope: selected part" not in system
    assert result["html"] == HTML
    assert result["model"] == model and result["cost"] is not None


@pytest.mark.parametrize("scope,selection", [("selected", None), ("whole", {}), ("unknown", None)])
def test_invalid_generator_edit_scope_never_invokes_aws(generator, scope, selection):
    service, runtime = generator
    with pytest.raises(GenerationError) as error:
        service.edit(HTML, selection, "Change the theme", "sonnet-5.5", scope=scope)
    assert error.value.code == "invalid_request"
    runtime.converse.assert_not_called()


@pytest.mark.parametrize("model", ["sonnet-5.5", "opus-5.5", "haiku-5.5", "fable-5.2"])
@pytest.mark.parametrize("operation", ["generate", "selected", "whole"])
def test_suggestions_and_html_share_one_model_call_and_report_total_usage(generator, model, operation):
    service, runtime = generator
    suggestions = [{"label": "Migliora contrasto", "instruction": "Migliora il contrasto del testo mantenendo il layout."}]
    metadata = '<script type="application/json" data-mockup-suggestions>' + json.dumps(suggestions) + '</script>'
    runtime.converse.return_value = response(html=HTML.replace('</body>', metadata + '</body>'))
    if operation == "generate":
        result = service.generate("Crea BEALERT", model)
    else:
        selection = {"selector": "h1", "tag": "h1", "text": "Mappa", "html": "<h1>Mappa</h1>"} if operation == "selected" else None
        result = service.edit(HTML, selection, "Aggiorna il tema", model, scope="selected" if operation == "selected" else "whole")
    runtime.converse.assert_called_once()
    assert result["suggestions"] == suggestions
    assert result["html"] == HTML
    assert result["usage"] == {"input_tokens": 10, "output_tokens": 20}
    assert result["cost"] is not None
    assert "private reasoning" not in str(result)
