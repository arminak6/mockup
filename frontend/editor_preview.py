"""Bounded selection messages from the opaque prototype to Streamlit."""

from hashlib import sha256
import secrets

import streamlit as st
import streamlit.components.v2 as components

from frontend.preview import ASSETS, preview_document


BRIDGE_SCRIPT = (ASSETS / "editor_bridge.js").read_text(encoding="utf-8")


def document_revision(html: str) -> str:
    return sha256(html.encode("utf-8")).hexdigest()


def editable_preview(html: str, *, selecting: bool, color_preview: list | None = None, text_preview: list | None = None):
    # Register in the current Streamlit runtime, rather than a cached module's
    # earlier runtime (also matters for isolated AppTest sessions).
    editor_component = components.component(
        "mockup_element_editor",
        html='<iframe title="Mockup preview with isolated JavaScript interactions" sandbox="allow-scripts allow-same-origin" referrerpolicy="no-referrer" style="display:block;width:100%;height:700px;border:0"></iframe>',
        js=BRIDGE_SCRIPT,
    )
    revision = document_revision(html)
    identity = st.session_state.get("editor_identity")
    if not identity or identity[0] != revision:
        identity = (revision, secrets.token_hex(16))
        st.session_state.editor_identity = identity
    result = editor_component(
        key="editable_preview", height="content",
        data={"revision": revision, "token": identity[1], "selecting": selecting, "colorPreview": color_preview or [],
              "textPreview": text_preview or [],
              "document": preview_document(html, editor_channel=identity[1])},
        on_selected_change=lambda: None,
    )
    return result.get("selected")
