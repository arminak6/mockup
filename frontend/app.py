"""Run from the repository root: python -m streamlit run frontend/app.py."""

import os
from decimal import Decimal

import streamlit as st

from frontend.api_client import ApiError, MAX_PROMPT_CHARS, MODEL_NAMES, generate_mockup, validate_prompt
from frontend.demo import demo_mockup
from frontend.preview import preview_document


def reset_result() -> None:
    st.session_state.result = None
    st.session_state.result_mode = None
    st.session_state.generation_failed = False


def clear_workspace() -> None:
    reset_result()
    st.session_state.prompt = ""
    st.session_state.selected_model = "sonnet-5.5"
    st.session_state.device = "Personalize"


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
st.session_state.setdefault("generation_failed", False)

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
    with st.form("mockup_prompt", clear_on_submit=False):
        selected_model = st.selectbox(
            "Model",
            list(MODEL_NAMES),
            format_func=lambda key: MODEL_NAMES[key] + (" — Recommended" if key == "sonnet-5.5" else ""),
            key="selected_model",
            disabled=mode == "Demo",
        )
        if mode != "Demo":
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
        try:
            cleaned = validate_prompt(prompt)
            reset_result()
            with st.spinner("Loading example…" if mode == "Demo" else "Creating your mockup…"):
                result = demo_mockup() if mode == "Demo" else generate_mockup(cleaned, selected_model)
            st.session_state.result = result
            st.session_state.result_mode = mode
        except ApiError as exc:
            st.session_state.generation_failed = mode == "Backend API"
            st.error(str(exc))

with preview_column:
    st.subheader("02 / Preview")
    result = st.session_state.result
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
        device = st.radio("Preview size", ["Personalize", "Mobile"], horizontal=True, key="device")
        preview_tab, source_tab = st.tabs(["Preview", "HTML source"])
        with preview_tab:
            st.iframe(
                preview_document(result.html, mobile=device == "Mobile"),
                height="content",
                alt="Mockup preview with isolated JavaScript interactions",
            )
        with source_tab:
            st.code(result.html, language="html", line_numbers=True)
        st.download_button(
            "Download HTML",
            data=result.html,
            file_name="mockup-demo.html" if st.session_state.result_mode == "Demo" else "mockup.html",
            mime="text/html",
            on_click="ignore",
        )
        st.caption("JavaScript-enabled preview: interactions use sample data. External network requests and access to the parent app are blocked. Downloads contain the original HTML.")

    if result is not None and result.cost is not None:
        cost = result.cost
        amount = f"${cost.total_usd:.6f}" if cost.total_usd == 0 or cost.total_usd >= Decimal("0.000001") else "<$0.000001"
        st.metric("Estimated request cost (USD)", amount)
        st.caption(f"{cost.input_tokens:,} input tokens · {cost.output_tokens:,} output tokens (including reasoning)")
        with st.expander("Cost breakdown"):
            st.write(f"Input: ${cost.input_usd:.8f} · Output: ${cost.output_usd:.8f}")
            st.caption("Estimate from standard model rates and routing. Taxes, discounts, hosting, and unsuccessful requests are excluded; your AWS bill may differ.")
    elif (result is not None and st.session_state.result_mode != "Demo") or st.session_state.generation_failed:
        st.metric("Estimated request cost (USD)", "Unavailable")
        st.caption("An estimate could not be calculated from this response. This does not indicate that the request was free.")
    else:
        st.metric("Estimated request cost (USD)", "$0.000000")
