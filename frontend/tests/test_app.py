from pathlib import Path
import json

import pytest

from streamlit.testing.v1 import AppTest


APP = Path(__file__).resolve().parents[1] / "app.py"


def submit(app):
    next(button for button in app.button if button.label in {"Show demo preview", "Generate mockup"}).click().run()
    assert not app.exception


def test_initial_state_and_prompt_validation():
    app = AppTest.from_file(str(APP)).run()
    assert not app.exception
    assert app.session_state["result"] is None
    assert app.metric[0].value == "$0.000000"
    submit(app)
    assert "Describe your mockup" in app.error[0].value
    assert app.session_state["result"] is None


def test_demo_prompt_and_mobile_keep_one_latest_result():
    app = AppTest.from_file(str(APP)).run()
    app.text_area(key="prompt").set_value("Design a calm SaaS landing page")
    submit(app)
    assert "fixed demo" in app.info[0].value
    first_html = app.session_state["result"].html
    assert app.session_state["result"].suggestions == ()
    app.radio(key="device").set_value("Mobile").run()
    assert not app.exception
    assert app.session_state["result"].html == first_html
    assert "390px" in app.get("iframe")[0].proto.srcdoc


def test_api_success_rerun_and_failure_do_not_show_stale_result(backend):
    app = AppTest.from_file(str(APP)).run()
    app.text_area(key="prompt").set_value("Build a café homepage")
    submit(app)
    assert not app.error
    assert app.session_state["result"].title == "Test design"
    assert not app.info
    assert app.metric[0].value == "$0.024200"
    app.radio(key="device").set_value("Mobile").run()
    assert len(backend["requests"]) == 1
    backend["status"] = 503
    submit(app)
    assert app.session_state["result"] is None
    assert "unavailable" in app.error[0].value
    assert app.metric[0].value == "Unavailable"
    assert len(backend["requests"]) == 2


@pytest.mark.parametrize("model", ["sonnet-5.5", "opus-5.5", "haiku-5.5", "fable-5.2"])
def test_model_choice_reaches_api_and_is_labelled(backend, model):
    backend["body"] = json.dumps({"format": "html", "html": "<h1>Design</h1>", "model": model}).encode()
    app = AppTest.from_file(str(APP)).run()
    app.selectbox(key="selected_model").select(model)
    app.text_area(key="prompt").set_value("Design a mobile alert app")
    submit(app)
    assert backend["requests"] == [("/api/mockups", {"prompt": "Design a mobile alert app", "model": model})]
    assert app.session_state["result"].model == model
    assert any("Generated with" in caption.value for caption in app.caption)


def test_clear_resets_form_preview_and_cost_without_sending_request(backend):
    app = AppTest.from_file(str(APP)).run()
    app.text_area(key="prompt").set_value("First request")
    submit(app)
    assert app.metric[0].value == "$0.024200"
    app.radio(key="device").set_value("Mobile").run()
    assert app.metric[0].value == "$0.024200"
    app.selectbox(key="selected_model").select("haiku-5.5")
    app.button(key="clear_workspace").click().run()
    assert not app.exception
    assert app.text_area(key="prompt").value == ""
    assert app.selectbox(key="selected_model").value == "sonnet-5.5"
    assert app.session_state["result"] is None
    assert app.metric[0].value == "$0.000000"
    assert len(backend["requests"]) == 1
    app.text_area(key="prompt").set_value("Second request")
    submit(app)
    assert app.metric[0].value == "$0.024200"
    assert app.radio(key="device").value == "Personalize"
    assert len(backend["requests"]) == 2


def test_clear_removes_validation_error_and_unsent_prompt():
    app = AppTest.from_file(str(APP)).run()
    submit(app)
    assert app.error
    app.text_area(key="prompt").set_value("An unsent brief")
    app.button(key="clear_workspace").click().run()
    assert not app.exception
    assert not app.error
    assert app.text_area(key="prompt").value == ""
    assert app.metric[0].value == "$0.000000"


ORIGINAL = '<!doctype html><html><head><title>Test design</title></head><body><button id="save">Save</button><p>Keep me</p></body></html>'
CHANGED = ORIGINAL.replace('id="save"', 'id="save" style="background:green"')
SELECTION = {"selector": "#save", "tag": "button", "text": "Save", "html": '<button id="save">Save</button>'}


def start_editable_app(backend):
    payload = json.loads(backend["body"])
    payload["html"] = ORIGINAL
    backend["body"] = json.dumps(payload).encode()
    app = AppTest.from_file(str(APP)).run()
    app.text_area(key="prompt").set_value("A simple app")
    submit(app)
    app.session_state["selection"] = dict(SELECTION)
    app.run()
    return app, payload


def test_edit_proposal_accept_undo_preserve_cost_and_never_generate_on_review(backend):
    app, payload = start_editable_app(backend)
    payload["html"] = CHANGED
    payload["model"] = "haiku-5.5"
    payload["cost"] = {**payload["cost"], "input_usd": "0.00280000", "output_usd": "0.02800000", "total_usd": "0.03080000"}
    backend["body"] = json.dumps(payload).encode()
    app.selectbox(key="edit_model").select("haiku-5.5")
    app.text_area(key="edit_instruction").set_value("Make it green")
    next(button for button in app.button if button.label == "Propose changes").click().run()
    assert not app.exception
    assert app.session_state["result"].html == ORIGINAL
    assert app.session_state["pending_result"].html == CHANGED
    assert app.metric[0].value == "$0.030800"
    assert backend["requests"][-1] == ("/api/mockups/edits", {
        "source_html": ORIGINAL, "selection": SELECTION, "instruction": "Make it green", "model": "haiku-5.5",
    })
    app.button(key="accept_changes").click().run()
    assert not app.exception
    assert app.session_state["result"].html == CHANGED
    assert app.session_state["pending_result"] is None
    app.button(key="undo_changes").click().run()
    assert not app.exception
    assert app.session_state["result"].html == ORIGINAL
    assert not app.session_state["undo_stack"]
    assert app.metric[0].value == "$0.030800"
    assert len(backend["requests"]) == 2


def test_undo_discards_unaccepted_proposal_and_clear_removes_editor_state(backend):
    app, payload = start_editable_app(backend)
    payload["html"] = CHANGED
    backend["body"] = json.dumps(payload).encode()
    app.text_area(key="edit_instruction").set_value("Make it green")
    next(button for button in app.button if button.label == "Propose changes").click().run()
    assert not app.exception
    app.button(key="undo_changes").click().run()
    assert app.session_state["result"].html == ORIGINAL
    assert app.session_state["pending_result"] is None
    assert not app.session_state["undo_stack"]
    assert len(backend["requests"]) == 2
    app.button(key="clear_workspace").click().run()
    assert not app.exception
    assert app.session_state["result"] is None
    assert app.session_state["selection"] is None
    assert not app.session_state["undo_stack"]
    assert app.metric[0].value == "$0.000000"
    assert len(backend["requests"]) == 2


def test_failed_edit_keeps_accepted_html_and_shows_unknown_request_cost(backend):
    app, _ = start_editable_app(backend)
    backend["status"] = 503
    app.text_area(key="edit_instruction").set_value("Make it green")
    next(button for button in app.button if button.label == "Propose changes").click().run()
    assert not app.exception
    assert app.error
    assert app.session_state["result"].html == ORIGINAL
    assert app.session_state["pending_result"] is None
    assert app.metric[0].value == "Unavailable"
    assert len(backend["requests"]) == 2


def test_local_validation_keeps_latest_cost_and_does_not_send_a_request(backend):
    app, _ = start_editable_app(backend)
    app.text_area(key="edit_instruction").set_value(" ")
    next(button for button in app.button if button.label == "Propose changes").click().run()
    assert not app.exception
    assert app.error
    assert app.metric[0].value == "$0.024200"
    app.text_area(key="prompt").set_value("")
    submit(app)
    assert app.metric[0].value == "$0.024200"
    assert app.session_state["result"].html == ORIGINAL
    assert len(backend["requests"]) == 1


def test_local_color_proposal_accept_and_undo_never_call_model_or_change_cost(backend):
    app, _ = start_editable_app(backend)
    app.session_state["selection_colors"] = {"background-color": "#193E59", "color": "#FFFFFF"}
    app.session_state["color_property"] = "background-color"
    app.session_state["color_value"] = "#193E59"
    app.run()
    app.button(key="color_preset_green").click().run()
    assert not app.exception
    assert app.session_state["pending_kind"] == "local"
    assert app.session_state["result"].html == ORIGINAL
    assert '#16A34A' in app.session_state["pending_result"].html
    assert app.metric[0].value == "$0.024200"
    assert len(backend["requests"]) == 1
    app.selectbox(key="color_property").select("color").run()
    app.color_picker(key="color_value").set_value("#112233").run()
    assert not app.exception
    assert len(app.session_state["color_changes"]) == 2
    app.button(key="accept_local").click().run()
    assert not app.exception
    assert app.session_state["pending_result"] is None
    assert '#112233' in app.session_state["result"].html
    app.button(key="undo_changes").click().run()
    assert app.session_state["result"].html == ORIGINAL
    assert app.metric[0].value == "$0.024200"
    assert len(backend["requests"]) == 1


def test_discard_color_preview_and_clear_reset_color_state_without_inference(backend):
    app, _ = start_editable_app(backend)
    app.session_state["selection_colors"] = {"background-color": "#193E59"}
    app.session_state["color_property"] = "background-color"
    app.session_state["color_value"] = "#193E59"
    app.run()
    app.button(key="color_preset_red").click().run()
    app.button(key="undo_local").click().run()
    assert not app.exception
    assert app.session_state["pending_result"] is None
    assert app.session_state["result"].html == ORIGINAL
    assert not app.session_state["color_changes"]
    assert app.metric[0].value == "$0.024200"
    app.button(key="clear_workspace").click().run()
    assert app.session_state["result"] is None
    assert app.metric[0].value == "$0.000000"
    assert not app.session_state["color_changes"]
    assert len(backend["requests"]) == 1


def test_local_text_and_color_review_share_history_without_inference(backend):
    app, _ = start_editable_app(backend)
    app.session_state["selection_text_nodes"] = [{"index": 0, "text": "Save"}]
    app.session_state["text_node_index"] = 0
    app.session_state["local_text_value"] = "Save"
    app.session_state["selection_colors"] = {"background-color": "#193E59"}
    app.session_state["color_property"] = "background-color"
    app.session_state["color_value"] = "#193E59"
    app.run()
    app.text_area(key="local_text_value").set_value("Continua <b>ora</b> 🚀")
    app.button(key="preview_text").click().run()
    assert not app.exception
    assert app.session_state["result"].html == ORIGINAL
    assert app.session_state["text_changes"] == [{"selector": "#save", "index": 0, "value": "Continua <b>ora</b> 🚀"}]
    assert next(button for button in app.button if button.label == "Propose changes").disabled
    app.button(key="color_preset_green").click().run()
    assert not app.exception
    app.button(key="accept_local").click().run()
    assert not app.exception
    html = app.session_state["result"].html
    assert 'data-mockup-local-text="data"' in html and 'data-mockup-local-colors="data"' in html
    assert not app.session_state["text_changes"] and not app.session_state["color_changes"]
    app.button(key="undo_changes").click().run()
    assert app.session_state["result"].html == ORIGINAL
    assert app.metric[0].value == "$0.024200"
    assert len(backend["requests"]) == 1


def test_text_segment_selection_preview_undo_and_clear(backend):
    app, _ = start_editable_app(backend)
    app.session_state["selection_text_nodes"] = [{"index": 0, "text": "First"}, {"index": 2, "text": "Last"}]
    app.session_state["text_node_index"] = 0
    app.session_state["local_text_value"] = "First"
    app.run()
    app.selectbox(key="text_node_index").select(2).run()
    assert app.text_area(key="local_text_value").value == "Last"
    app.text_area(key="local_text_value").set_value("")
    app.button(key="preview_text").click().run()
    assert not app.exception
    assert app.session_state["text_changes"] == [{"selector": "#save", "index": 2, "value": ""}]
    app.button(key="undo_local").click().run()
    assert app.session_state["result"].html == ORIGINAL
    assert app.session_state["pending_result"] is None
    assert not app.session_state["text_changes"]
    app.button(key="clear_workspace").click().run()
    assert not app.session_state["selection_text_nodes"]
    assert app.metric[0].value == "$0.000000"
    assert len(backend["requests"]) == 1


def test_whole_mockup_edit_without_selection_accept_undo_and_latest_cost(backend):
    app, payload = start_editable_app(backend)
    app.session_state["selecting"] = True
    app.radio(key="edit_scope").set_value("whole").run()
    assert not app.exception
    assert app.session_state["selection"] is None
    assert not app.session_state["selecting"] and app.toggle(key="selecting").disabled
    assert next(button for button in app.button if button.label == "Propose changes").disabled is False
    # Empty instructions remain local validation, with the previous cost intact.
    next(button for button in app.button if button.label == "Propose changes").click().run()
    assert app.error and app.metric[0].value == "$0.024200"
    assert len(backend["requests"]) == 1
    payload["html"] = CHANGED
    payload["model"] = "opus-5.5"
    payload["cost"] = {**payload["cost"], "input_usd": "0.00440000", "output_usd": "0.04400000", "total_usd": "0.04840000"}
    backend["body"] = json.dumps(payload).encode()
    app.selectbox(key="edit_model").select("opus-5.5")
    app.text_area(key="edit_instruction").set_value("Use a dark theme throughout")
    next(button for button in app.button if button.label == "Propose changes").click().run()
    assert not app.exception
    assert backend["requests"][-1] == ("/api/mockups/edits", {
        "source_html": ORIGINAL, "scope": "whole", "instruction": "Use a dark theme throughout", "model": "opus-5.5",
    })
    assert app.session_state["result"].html == ORIGINAL
    assert app.session_state["pending_result"].html == CHANGED
    assert app.radio(key="edit_scope").disabled
    app.button(key="accept_changes").click().run()
    assert app.session_state["result"].html == CHANGED
    assert app.session_state["edit_scope"] == "whole"
    app.button(key="undo_changes").click().run()
    assert app.session_state["result"].html == ORIGINAL
    assert app.metric[0].value == "$0.048400"
    assert len(backend["requests"]) == 2
    app.button(key="clear_workspace").click().run()
    assert app.session_state["edit_scope"] == "selected"
    assert app.metric[0].value == "$0.000000"


def test_whole_edit_works_in_mobile_and_failed_request_keeps_accepted_html(backend):
    app, _ = start_editable_app(backend)
    app.radio(key="edit_scope").set_value("whole").run()
    app.radio(key="device").set_value("Mobile").run()
    assert not app.exception
    app.text_area(key="edit_instruction").set_value("Add a Settings screen")
    backend["status"] = 503
    next(button for button in app.button if button.label == "Propose changes").click().run()
    assert not app.exception
    assert app.error and app.session_state["result"].html == ORIGINAL
    assert app.session_state["pending_result"] is None
    assert app.metric[0].value == "Unavailable"
    assert len(backend["requests"]) == 2
    assert backend["requests"][-1][1]["scope"] == "whole"


def test_scope_switch_preserves_draft_and_pending_local_edits_block_model_requests(backend):
    app, _ = start_editable_app(backend)
    # AppTest does not submit buffered form input on an unrelated widget event;
    # preserve the stored draft here, and cover browser-buffered drafts in QA.
    app.session_state["edit_instruction"] = "Change the app theme"
    app.run()
    assert app.text_area(key="edit_instruction").value == "Change the app theme"
    app.radio(key="edit_scope").set_value("whole").run()
    assert app.text_area(key="edit_instruction").value == "Change the app theme"
    app.radio(key="edit_scope").set_value("selected").run()
    assert app.session_state["selection"] is None
    assert next(button for button in app.button if button.label == "Propose changes").disabled
    app.session_state["selection"] = dict(SELECTION)
    app.session_state["selection_colors"] = {"color": "#FFFFFF"}
    app.session_state["color_property"] = "color"
    app.session_state["color_value"] = "#FFFFFF"
    app.run()
    app.button(key="color_preset_green").click().run()
    assert not app.exception
    assert app.radio(key="edit_scope").disabled
    assert next(button for button in app.button if button.label == "Propose changes").disabled
    assert len(backend["requests"]) == 1


SUGGESTIONS = [{"label": "Improve contrast", "instruction": "Improve text contrast throughout the current app."},
               {"label": "Clarify navigation", "instruction": "Make the active navigation item clearer."}]


def app_with_suggestions(backend, suggestions):
    payload = json.loads(backend["body"])
    payload["suggestions"] = suggestions
    backend["body"] = json.dumps(payload).encode()
    return start_editable_app(backend)


@pytest.mark.parametrize("count", [0, 1, 2])
def test_optional_suggestions_render_without_extra_model_request(backend, count):
    app, _ = app_with_suggestions(backend, SUGGESTIONS[:count])
    buttons = [button for button in app.button if button.key and button.key.startswith("suggestion_")]
    assert len(buttons) == count
    assert all(not button.disabled for button in buttons)
    assert len(backend["requests"]) == 1
    app.run()
    assert len(backend["requests"]) == 1


def test_suggestion_click_uses_current_html_and_visible_model_then_reviews_fresh_suggestions(backend):
    app, payload = app_with_suggestions(backend, SUGGESTIONS)
    app.selectbox(key="edit_model").select("haiku-5.5").run()
    assert len(backend["requests"]) == 1
    payload["html"] = CHANGED
    payload["model"] = "haiku-5.5"
    payload["suggestions"] = [{"label": "Improve spacing", "instruction": "Increase spacing between controls."}]
    payload["cost"] = {**payload["cost"], "input_usd": "0.00280000", "output_usd": "0.02800000", "total_usd": "0.03080000"}
    backend["body"] = json.dumps(payload).encode()
    app.button(key="suggestion_0").click().run()
    assert not app.exception
    assert backend["requests"][-1] == ("/api/mockups/edits", {
        "source_html": ORIGINAL, "scope": "whole", "instruction": SUGGESTIONS[0]["instruction"], "model": "haiku-5.5",
    })
    assert app.session_state["result"].html == ORIGINAL
    assert app.session_state["pending_result"].html == CHANGED
    assert app.session_state["pending_suggestion"] == "Improve contrast"
    assert app.button(key="suggestion_0").label == "Improve spacing"
    assert app.button(key="suggestion_0").disabled
    assert app.selectbox(key="edit_model").disabled
    assert app.metric[0].value == "$0.030800"
    app.run()
    assert len(backend["requests"]) == 2
    app.button(key="accept_changes").click().run()
    assert app.button(key="suggestion_0").label == "Improve spacing"
    assert not app.button(key="suggestion_0").disabled
    assert app.selectbox(key="edit_model").value == "haiku-5.5"
    app.button(key="undo_changes").click().run()
    assert app.session_state["result"].html == ORIGINAL
    assert app.button(key="suggestion_0").label == "Improve contrast"
    assert app.metric[0].value == "$0.030800"
    assert len(backend["requests"]) == 2


def test_failed_suggestion_preserves_html_and_local_edits_retire_stale_suggestions(backend):
    app, _ = app_with_suggestions(backend, SUGGESTIONS)
    backend["status"] = 503
    app.radio(key="device").set_value("Mobile").run()
    app.button(key="suggestion_1").click().run()
    assert not app.exception
    assert app.error and app.session_state["result"].html == ORIGINAL
    assert app.session_state["pending_result"] is None
    assert not app.button(key="suggestion_1").disabled
    assert app.metric[0].value == "Unavailable"
    assert len(backend["requests"]) == 2
    app.radio(key="device").set_value("Personalize").run()
    app.session_state["selection"] = dict(SELECTION)
    app.session_state["selection_colors"] = {"color": "#FFFFFF"}
    app.session_state["color_property"] = "color"
    app.session_state["color_value"] = "#FFFFFF"
    app.run()
    app.button(key="color_preset_green").click().run()
    assert not app.exception
    assert not app.session_state["pending_result"].suggestions
    app.button(key="accept_local").click().run()
    assert not app.session_state["result"].suggestions
    assert not [button for button in app.button if button.key and button.key.startswith("suggestion_")]
    app.button(key="undo_changes").click().run()
    assert app.button(key="suggestion_0").label == "Improve contrast"
    assert len(backend["requests"]) == 2
    app.button(key="clear_workspace").click().run()
    assert app.session_state["pending_suggestion"] is None
    assert app.session_state["result"] is None
    assert app.metric[0].value == "$0.000000"


def test_manual_edit_also_replaces_suggestions(backend):
    app, payload = app_with_suggestions(backend, SUGGESTIONS)
    payload["html"] = CHANGED
    payload["suggestions"] = []
    backend["body"] = json.dumps(payload).encode()
    app.text_area(key="edit_instruction").set_value("Make the selected button green")
    next(button for button in app.button if button.label == "Propose changes").click().run()
    assert not app.exception
    assert app.session_state["pending_result"].suggestions == ()
    assert not [button for button in app.button if button.key and button.key.startswith("suggestion_")]
    assert len(backend["requests"]) == 2
