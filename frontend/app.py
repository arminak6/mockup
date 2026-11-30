"""Run from the repository root: python -m streamlit run frontend/app.py."""

from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
import os
from pathlib import PurePath

import streamlit as st

from frontend.api_client import (
    ApiError, CostEstimate, DOCUMENT_FORMATS, EFFORT_NAMES, MAX_DOCUMENT_BYTES, MAX_DOCUMENTS, MAX_PROMPT_CHARS,
    MODEL_NAMES, READER_NAMES, edit_mockup, generate_mockup, read_documents, valid_selection, validate_prompt,
)
from frontend.demo import demo_mockup
from frontend.preview import preview_document
from frontend.editor_preview import editable_preview, document_revision
from frontend.local_controls import reset_local_changes, remember_local_selection, render_local_controls


@dataclass(frozen=True)
class RequestCharge:
    stage: str
    model_name: str
    cost: CostEstimate | None
    reused: bool = False


def add_charge(stage: str, model_name: str, cost: CostEstimate | None, *, reused: bool = False) -> None:
    st.session_state.workspace_charges = (
        *st.session_state.workspace_charges, RequestCharge(stage, model_name, cost, reused)
    )


def display_total_cost(charges: tuple[RequestCharge, ...]) -> None:
    known_costs = [charge.cost for charge in charges if charge.cost is not None]
    total = sum((cost.total_usd for cost in known_costs), Decimal(0))
    unknown = any(charge.cost is None and not charge.reused for charge in charges)
    amount = f"${total:.6f}" if total == 0 or total >= Decimal("0.000001") else "<$0.000001"
    st.metric(
        "Known cost subtotal (USD)" if unknown and known_costs else "Estimated total cost (USD)",
        "Unavailable" if unknown and not known_costs else amount,
        help="Document reading, generations, and AI edits in this workspace. Clear everything resets the total.",
    )
    if unknown:
        st.caption("At least one request has no cost estimate. Check AWS billing for the final charge.")
    if charges:
        with st.expander("Cost breakdown"):
            for charge in charges:
                cost = charge.cost
                if charge.reused:
                    stage_amount = "$0.00000000 · Reused project brief"
                elif cost is None:
                    stage_amount = "Unavailable"
                else:
                    stage_amount = f"${cost.total_usd:.8f}"
                st.text(f"{charge.stage} · {charge.model_name} · {stage_amount}")
                if cost is not None:
                    st.text(f"{charge.stage} input ${cost.input_usd:.8f} ({cost.input_tokens:,} tokens) · "
                            f"output ${cost.output_usd:.8f} ({cost.output_tokens:,} tokens)")
            st.caption("The estimate uses Bedrock rates and includes any billed reasoning tokens. Taxes, discounts, and hosting are excluded.")
            if any(charge.stage == "Document reading" for charge in charges):
                st.caption("PDF reading is included in the reader's token cost. Local Word and text extraction has no separate charge.")


def clear_selection() -> None:
    st.session_state.selection = None
    st.session_state.selecting = False
    st.session_state.edit_instruction = ""
    st.session_state.selection_colors = {}
    st.session_state.selection_text_nodes = []
    st.session_state.color_target = None
    st.session_state.text_target = None
    st.session_state.local_edit_error = None


def change_edit_scope() -> None:
    instruction = st.session_state.get("edit_instruction", "")
    clear_selection()
    st.session_state.edit_instruction = instruction
    st.session_state.use_project_context = st.session_state.edit_scope == "whole"


def accept_changes() -> None:
    proposal = st.session_state.get("pending_result")
    if proposal is None:
        return
    st.session_state.undo_stack = (st.session_state.undo_stack + [st.session_state.result])[-10:]
    st.session_state.result = proposal
    st.session_state.pending_result = None
    st.session_state.pending_suggestion = None
    reset_local_changes()
    clear_selection()


def undo_changes() -> None:
    if st.session_state.get("pending_result") is not None:
        st.session_state.pending_result = None
    elif st.session_state.get("undo_stack"):
        history = list(st.session_state.undo_stack)
        st.session_state.result = history.pop()
        st.session_state.undo_stack = history
    st.session_state.pending_suggestion = None
    reset_local_changes()
    clear_selection()


def reset_result() -> None:
    st.session_state.result = None
    st.session_state.result_mode = None
    st.session_state.pending_result = None
    st.session_state.pending_suggestion = None
    st.session_state.undo_stack = []
    st.session_state.editor_identity = None
    st.session_state.edit_scope = "selected"
    st.session_state.edit_effort = "default"
    st.session_state.original_project_context = None
    st.session_state.use_project_context = False
    reset_local_changes()
    clear_selection()


def clear_workspace() -> None:
    reset_result()
    st.session_state.workspace_charges = ()
    st.session_state.prompt = ""
    st.session_state.selected_model = "sonnet-5.5"
    st.session_state.generation_effort = "default"
    st.session_state.reader_model = "nova-lite"
    st.session_state.reader_thinking = False
    st.session_state.upload_version += 1
    st.session_state.cached_document_brief = None
    st.session_state.device = "Personalize"


def propose_edit(source_html, selection, instruction, model, *, scope, effort, project_context, suggestion_label=None) -> None:
    try:
        with st.spinner("Preparing proposed changes…"):
            changed = edit_mockup(source_html, selection, instruction, model, scope=scope, effort=effort,
                                  project_context=project_context)
        st.session_state.pending_result = changed
        st.session_state.pending_kind = "model"
        st.session_state.pending_suggestion = suggestion_label
        add_charge("Mockup edit", MODEL_NAMES[model], changed.cost)
        st.session_state.reset_selection_next = True
        st.rerun()
    except ApiError as exc:
        if not exc.no_charge:
            add_charge("Mockup edit", MODEL_NAMES[model], exc.cost)
        st.error(str(exc))


st.set_page_config(page_title="Mockup Studio", page_icon="✳", layout="wide")
st.html("""<style>
.block-container { max-width: 1440px; padding-top: 2.5rem; padding-bottom: 2rem; }
h1 { letter-spacing: -1.6px; font-size: clamp(2.1rem, 3.6vw, 3.5rem) !important; }
h3 { letter-spacing: -.4px; }
div[data-testid="stForm"] { border: 0; padding: 0; }
div[data-testid="stTextArea"] textarea { line-height: 1.65; }
.studio-brand { font-size: 16px; font-weight: 750; letter-spacing: -.3px; margin-bottom: 28px; }
.studio-brand span { color: #678161; margin-right: 8px; }
.eyebrow { font-size: 10px; letter-spacing: 2px; font-weight: 700; color: #75816d; margin: 0 0 12px; }
.empty-preview { min-height: 470px; display: flex; flex-direction: column; align-items: center;
  justify-content: center; text-align: center; border: 1px dashed #cdd5c7; border-radius: 12px;
  background: linear-gradient(135deg, #f5f7f0, #edf1e6); padding: 35px; }
.empty-preview .symbol { font-size: 40px; color: #7d956e; margin-bottom: 16px; }
.empty-preview strong { font-size: 19px; font-weight: 550; }
.empty-preview p { max-width: 290px; color: #74816a; font-size: 13px; line-height: 1.7; }
@media (max-width: 640px) { .block-container { padding: 1.5rem 1rem; } }
</style>""")

st.session_state.setdefault("result", None)
st.session_state.setdefault("result_mode", None)
st.session_state.setdefault("prompt", "")
st.session_state.setdefault("pending_result", None)
st.session_state.setdefault("pending_suggestion", None)
st.session_state.setdefault("undo_stack", [])
st.session_state.setdefault("selection", None)
st.session_state.setdefault("selecting", False)
st.session_state.setdefault("edit_scope", "selected")
st.session_state.setdefault("original_project_context", None)
st.session_state.setdefault("use_project_context", st.session_state.edit_scope == "whole")
st.session_state.setdefault("workspace_charges", ())
st.session_state.setdefault("upload_version", 0)
st.session_state.setdefault("cached_document_brief", None)
st.session_state.setdefault("pending_kind", None)
st.session_state.setdefault("color_changes", [])
st.session_state.setdefault("text_changes", [])
st.session_state.setdefault("selection_colors", {})
st.session_state.setdefault("selection_text_nodes", [])
if st.session_state.pop("reset_selection_next", False):
    clear_selection()

st.html('<div class="studio-brand"><span>✳</span> Mockup Studio</div>')
st.html('<div class="eyebrow">FROM A FEW WORDS TO A FIRST LOOK</div>')
st.title("Your next idea, made visible.")
st.write("Describe what you have in mind. Preview the design, inspect the HTML, and make it yours.")
st.write("")

configured_mode = os.getenv("UI_MODE", "api").strip().lower()
if configured_mode not in {"demo", "api"}:
    st.warning("Unknown UI_MODE. Using demo mode.")
mode = "Backend API" if configured_mode == "api" else "Demo"

prompt_column, preview_column = st.columns([1, 1.8], gap="large")
with prompt_column:
    st.subheader("01 / Describe")
    st.caption("A good brief includes the page, its content, and a visual style.")
    uploads, reader_model, reader_thinking = [], "nova-lite", False
    if mode == "Backend API":
        with st.expander("Project documents (optional)"):
            uploads = st.file_uploader(
                "Upload project documents", type=DOCUMENT_FORMATS, accept_multiple_files=True,
                max_upload_size=4, key=f"project_documents_{st.session_state.upload_version}",
            )
            st.caption("Up to 5 files totaling 4 MiB. Use PDF for diagrams or scanned pages.")
            if uploads:
                reader_model = st.selectbox("Document reader", list(READER_NAMES), format_func=READER_NAMES.get,
                                            key="reader_model")
                if reader_model == "haiku-5.5":
                    reader_thinking = st.toggle(
                        "Extended thinking", key="reader_thinking",
                        help="Lets Haiku spend some of its 9,000-token output budget on reasoning. It may take longer and cost more.",
                    )
    with st.form("mockup_prompt", clear_on_submit=False):
        selected_model = st.selectbox(
            "Mockup model",
            list(MODEL_NAMES),
            format_func=lambda key: MODEL_NAMES[key] + (" — Recommended" if key == "sonnet-5.5" else ""),
            key="selected_model",
            disabled=mode == "Demo",
        )
        generation_effort = "default"
        if mode != "Demo":
            generation_effort = st.selectbox(
                "Generation effort", list(EFFORT_NAMES), format_func=EFFORT_NAMES.get, key="generation_effort",
                help="App default uses the server's configured effort. Adaptive uses the selected model's default effort.",
            )
            st.caption("Fable uses global routing and requires AWS review with up to 30-day retention.")
        prompt = st.text_area(
            "What would you like to create?",
            key="prompt",
            placeholder=(
                "A landing page for a project planning app. Warm ivory, forest "
                "green, a bold headline, and a clear call to action…"
            ),
            height=235,
            max_chars=MAX_PROMPT_CHARS,
        )
        submitted = st.form_submit_button(
            "Show demo preview" if mode == "Demo" else "Generate mockup",
            type="primary",
            width="stretch",
        )
    st.button("Clear everything", key="clear_workspace", on_click=clear_workspace, width="stretch")
    if mode == "Demo":
        st.caption("Demo always shows the same example, regardless of your prompt.")

    if submitted:
        stage = None
        try:
            cleaned = validate_prompt(prompt)
            if len(uploads) > MAX_DOCUMENTS or sum(file.size for file in uploads) > MAX_DOCUMENT_BYTES:
                raise ApiError("Upload up to 5 project documents totaling 4 MiB or less.")
            files = [(PurePath(file.name).suffix.lower().removeprefix("."), file.getvalue()) for file in uploads]
            reset_result()
            brief = None
            if files:
                cache_key = (reader_model, reader_thinking, tuple((kind, sha256(data).digest()) for kind, data in files))
                cached = st.session_state.cached_document_brief
                stage = ("Document reading", READER_NAMES[reader_model])
                if cached is not None and cached[0] == cache_key:
                    brief = cached[1]
                    add_charge(*stage, None, reused=True)
                else:
                    with st.spinner("Reading project documents…"):
                        reading = read_documents(files, reader_model, extended_thinking=reader_thinking)
                    brief = reading.brief
                    st.session_state.cached_document_brief = (cache_key, brief)
                    add_charge(*stage, reading.cost)
            if mode == "Demo":
                with st.spinner("Loading example…"):
                    result = demo_mockup()
            else:
                stage = ("Mockup generation", MODEL_NAMES[selected_model])
                with st.spinner("Creating your mockup…"):
                    result = generate_mockup(cleaned, selected_model, document_brief=brief, effort=generation_effort)
                add_charge(*stage, result.cost)
                original_context = {"prompt": cleaned}
                if brief is not None:
                    original_context["document_brief"] = brief
                st.session_state.original_project_context = original_context
            st.session_state.result = result
            st.session_state.result_mode = mode
            st.session_state.edit_model = result.model if result.model in MODEL_NAMES else "sonnet-5.5"
        except ApiError as exc:
            if stage is not None and not exc.no_charge:
                add_charge(*stage, exc.cost)
            st.error(str(exc))

with preview_column:
    st.subheader("02 / Preview")
    accepted = st.session_state.result
    proposal = st.session_state.pending_result
    result = proposal or accepted
    local_proposal = proposal is not None and st.session_state.pending_kind in {"color", "local"}
    model_proposal = proposal is not None and not local_proposal
    if result is None:
        st.caption("A first look at what's possible.")
        st.html("""<div class="empty-preview"><div class="symbol">✳</div>
<strong>A little direction. A new possibility.</strong>
<p>Write a brief on the left and your mockup will appear here.</p></div>""")
    else:
        if st.session_state.result_mode == "Demo":
            st.info("Example preview · This is a fixed demo, not an AI-generated result.")
        st.text(result.title)
        if result.model:
            st.caption(f"Generated with {MODEL_NAMES[result.model]} · {result.elapsed_seconds:.1f} seconds")
        # Migrate sessions that were open before Desktop was renamed.
        if st.session_state.get("device") == "Desktop":
            st.session_state.device = "Personalize"
        device = st.radio("Preview size", ["Personalize", "Mobile"], horizontal=True, key="device", on_change=clear_selection)
        can_edit = st.session_state.result_mode == "Backend API"
        edit_context = None
        if can_edit:
            st.session_state.setdefault("edit_model", accepted.model if accepted.model in MODEL_NAMES else "sonnet-5.5")
            # Keep the component's layout position stable when a local proposal
            # appears, so Streamlit preserves its running iframe and app state.
            with st.container():
                if local_proposal:
                    st.info("Local edit preview: no model request or additional inference cost. Accept changes or Undo. Downloads keep the accepted version until you accept.")
                elif proposal is not None:
                    st.info("Proposed changes: review the preview, then Accept changes or Undo. Downloads keep the accepted version until you accept.")
                    if st.session_state.pending_suggestion:
                        st.text(f"Suggested change: {st.session_state.pending_suggestion}")
            accept_column, undo_column = st.columns(2)
            accept_column.button("Accept changes", key="accept_changes", disabled=proposal is None,
                                 on_click=accept_changes, width="stretch")
            undo_column.button("Undo", key="undo_changes", disabled=proposal is None and not st.session_state.undo_stack,
                               on_click=undo_changes, width="stretch",
                               help="Discard the proposal, or restore the previous accepted version. Up to 10 accepted edits can be undone.")
            st.radio("Edit scope", ["selected", "whole"], horizontal=True, key="edit_scope",
                     format_func=lambda value: "Edit whole mockup" if value == "whole" else "Edit selected part",
                     on_change=change_edit_scope, disabled=proposal is not None)
            # Suggestions use the visible model and effort outside the buffered instruction form.
            model_column, effort_column = st.columns(2)
            edit_model = model_column.selectbox("Edit model", list(MODEL_NAMES), key="edit_model",
                                               format_func=MODEL_NAMES.get, disabled=proposal is not None)
            edit_effort = effort_column.selectbox(
                "Edit effort", list(EFFORT_NAMES), format_func=EFFORT_NAMES.get, key="edit_effort",
                disabled=proposal is not None, help="Applies to manual edits and suggested improvements.",
            )
            original_context = st.session_state.original_project_context
            if original_context is not None and st.checkbox(
                "Use original project context", key="use_project_context", disabled=proposal is not None,
                help="Include the original prompt and any document brief in edits and suggested improvements.",
            ):
                edit_context = original_context
        whole_edit = st.session_state.edit_scope == "whole"
        if can_edit and device == "Personalize":
            st.toggle("Select and edit", key="selecting", disabled=model_proposal or whole_edit)
            st.caption("Describe a general change below the preview; no element selection is needed." if whole_edit else
                       "Enable to select a part of the app. Its available text and color controls appear on the left. Use Select parent for a larger section; turn off to interact normally.")
        preview_tab, source_tab = st.tabs(["Preview", "HTML source"])
        with preview_tab:
            if can_edit and device == "Personalize":
                render_html = accepted.html if local_proposal else result.html
                event = editable_preview(render_html, selecting=st.session_state.selecting and not model_proposal and not whole_edit,
                                         color_preview=st.session_state.color_changes if local_proposal else [],
                                         text_preview=st.session_state.text_changes if local_proposal else [])
                if st.session_state.selecting and not model_proposal and not whole_edit and isinstance(event, dict) and event.get("revision") == document_revision(render_html):
                    st.session_state.selection = valid_selection(event.get("selection"))
                    remember_local_selection(st.session_state.selection, event.get("colors"), event.get("textNodes"))
            else:
                st.iframe(
                    preview_document(result.html, mobile=device == "Mobile"),
                    height="content",
                    alt="Mockup preview with isolated JavaScript interactions",
                )
        with source_tab:
            st.code(result.html, language="html", line_numbers=True)
        st.download_button(
            "Download accepted HTML" if proposal is not None else "Download HTML",
            data=accepted.html,
            file_name="mockup-demo.html" if st.session_state.result_mode == "Demo" else "mockup.html",
            mime="text/html",
            on_click="ignore",
        )
        st.caption("JavaScript-enabled preview: interactions use sample data. External network requests and access to the parent app are blocked. Downloads contain the accepted HTML, including accepted text and color changes.")

        if can_edit and (device == "Personalize" or whole_edit) and not model_proposal:
            selection = None if whole_edit else st.session_state.selection
            if whole_edit:
                st.caption("Edit the whole mockup: describe a theme, layout, navigation or content change. The model will revise the current HTML and preserve unrelated content.")
            elif selection is not None:
                st.text(f"Selected <{selection['tag']}>: {selection['text'][:180]}")
                with st.expander("Selected element"):
                    st.text(selection["selector"])
            else:
                st.caption("Select an element in the preview to describe a change.")
            if local_proposal:
                st.caption("Accept or undo the local preview before asking a model for another change.")
            with st.form("edit_mockup"):
                instruction = st.text_area("Describe your changes", key="edit_instruction", max_chars=4000,
                                           placeholder="Describe what you want to change in the current mockup.")
                st.caption("Example: use a dark theme throughout and add a Settings screen with working navigation." if whole_edit else
                           "Example: make this button green and change its label to Continue.")
                st.caption("Each proposal is a new model request with its usual cost, using the current HTML. Fable uses global routing and up to 30-day retention. Review changes across the affected screens before accepting.")
                edit_submitted = st.form_submit_button("Propose changes", disabled=(selection is None and not whole_edit) or local_proposal, type="primary")
            if edit_submitted and not instruction.strip():
                st.error("Describe the change before requesting a proposal.")
            elif edit_submitted:
                propose_edit(accepted.html, selection, instruction, edit_model,
                             scope=st.session_state.edit_scope, effort=edit_effort, project_context=edit_context)

        if can_edit and result.suggestions:
            st.subheader("Suggested improvements")
            st.caption(f"Optional ideas from this AI result. Each click proposes an edit using {MODEL_NAMES[edit_model]} and has the usual model cost.")
            if proposal is not None:
                st.caption("Accept or undo the current proposal before applying another suggestion.")
            for index, suggestion in enumerate(result.suggestions):
                if st.button(suggestion.label, key=f"suggestion_{index}", help=suggestion.instruction,
                             disabled=proposal is not None, width="stretch"):
                    propose_edit(accepted.html, None, suggestion.instruction, edit_model,
                                 scope="whole", effort=edit_effort, project_context=edit_context,
                                 suggestion_label=suggestion.label)

if st.session_state.result is not None and st.session_state.result_mode == "Backend API" and st.session_state.get("device") == "Personalize" and st.session_state.edit_scope == "selected" and not model_proposal:
    with prompt_column:
        render_local_controls(accept_changes, undo_changes)

display_total_cost(st.session_state.workspace_charges)
