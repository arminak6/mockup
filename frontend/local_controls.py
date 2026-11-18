"""Local text/color controls and shared proposals, independent of inference."""

from dataclasses import replace

import streamlit as st

from frontend.colors import COLOR_PROPERTIES, apply_color_rules, color_capabilities
from frontend.local_edits import LocalEditError, valid_local_selector
from frontend.texts import MAX_TEXT_LENGTH, apply_text_rules, text_capabilities


PALETTE = [("🔴", "Red", "#DC2626"), ("🟠", "Orange", "#F97316"), ("🟡", "Yellow", "#EAB308"),
           ("🟢", "Green", "#16A34A"), ("🔵", "Blue", "#2563EB"), ("🟣", "Purple", "#9333EA"),
           ("⚫", "Black", "#111827"), ("⚪", "White", "#FFFFFF")]


def reset_local_changes() -> None:
    st.session_state.color_changes = []
    st.session_state.text_changes = []
    st.session_state.pending_kind = None
    st.session_state.local_edit_error = None


def remember_local_selection(selection, colors, text_nodes) -> None:
    supported = selection and valid_local_selector(selection["selector"])
    nodes = text_capabilities(text_nodes) if supported else []
    st.session_state.selection_text_nodes = nodes
    if nodes:
        indices = [node["index"] for node in nodes]
        if st.session_state.get("text_target") != selection["selector"] or st.session_state.get("text_node_index") not in indices:
            st.session_state.text_node_index = indices[0]
        st.session_state.text_target = selection["selector"]
        sync_text_input()
    caps = color_capabilities(colors) if supported else {}
    st.session_state.selection_colors = caps
    if not caps:
        return
    prop = st.session_state.get("color_property")
    text_tags = {"p", "span", "a", "label", "strong", "em", "small", "li", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6"}
    if st.session_state.get("color_target") != selection["selector"] or prop not in caps:
        prop = "color" if selection["tag"] in text_tags and "color" in caps else next(iter(caps))
    st.session_state.color_target = selection["selector"]
    st.session_state.color_property = prop
    sync_picker()


def sync_text_input() -> None:
    selection = st.session_state.get("selection")
    index = st.session_state.get("text_node_index")
    if not selection:
        return
    node = next((node for node in st.session_state.get("selection_text_nodes", []) if node["index"] == index), None)
    if node is None:
        return
    value = node["text"]
    for change in st.session_state.get("text_changes", []):
        if change["selector"] == selection["selector"] and change["index"] == index:
            value = change["value"]
    st.session_state.local_text_value = value


def stage_local_changes(*, colors=None, texts=None) -> None:
    if st.session_state.get("pending_result") is not None and st.session_state.get("pending_kind") not in {"color", "local"}:
        return
    colors = st.session_state.get("color_changes", []) if colors is None else colors
    texts = st.session_state.get("text_changes", []) if texts is None else texts
    try:
        html = st.session_state.result.html
        if colors:
            html = apply_color_rules(html, colors)
        if texts:
            html = apply_text_rules(html, texts)
    except LocalEditError as error:
        st.session_state.local_edit_error = str(error)
        return
    st.session_state.color_changes, st.session_state.text_changes = colors, texts
    # Local edits can fulfill/obsolete a suggestion; no extra inference to refresh it.
    st.session_state.pending_result = replace(st.session_state.result, html=html, suggestions=())
    st.session_state.pending_kind = "local"
    st.session_state.local_edit_error = None


def apply_selected_text() -> None:
    selection = st.session_state.get("selection")
    index = st.session_state.get("text_node_index")
    if not selection or index not in [node["index"] for node in st.session_state.get("selection_text_nodes", [])]:
        return
    changes = [entry for entry in st.session_state.get("text_changes", [])
               if (entry["selector"], entry["index"]) != (selection["selector"], index)]
    changes.append({"selector": selection["selector"], "index": index, "value": st.session_state.get("local_text_value", "")})
    stage_local_changes(texts=changes)


def sync_picker() -> None:
    selection = st.session_state.get("selection")
    prop = st.session_state.get("color_property")
    caps = st.session_state.get("selection_colors", {})
    if not selection or prop not in caps:
        return
    value = caps[prop]
    for change in st.session_state.get("color_changes", []):
        if change["selector"] == selection["selector"] and change["property"] == prop:
            value = change["value"]
    st.session_state.color_value = value


def apply_selected_color(value: str | None = None) -> None:
    selection = st.session_state.get("selection")
    prop = st.session_state.get("color_property")
    if not selection or prop not in st.session_state.get("selection_colors", {}):
        return
    if value is not None:
        st.session_state.color_value = value
    value = st.session_state.get("color_value")
    changes = [entry for entry in st.session_state.get("color_changes", [])
               if (entry["selector"], entry["property"]) != (selection["selector"], prop)]
    changes.append({"selector": selection["selector"], "property": prop, "value": value})
    stage_local_changes(colors=changes)


def render_text_controls() -> None:
    st.subheader("Selected text")
    nodes = st.session_state.get("selection_text_nodes", [])
    if not nodes:
        st.caption("Click a heading, paragraph, label or button text. For nested labels, select the text itself. Form field values and placeholders use the model edit below the preview.")
        return
    if len(nodes) > 1:
        labels = {node["index"]: f"{position + 1}. {node['text'][:60] or '(empty)'}" for position, node in enumerate(nodes)}
        st.selectbox("Text segment", list(labels), format_func=labels.get, key="text_node_index", on_change=sync_text_input)
    st.text_area("Replacement text", key="local_text_value", max_chars=MAX_TEXT_LENGTH, height=110)
    st.button("Preview text", key="preview_text", on_click=apply_selected_text, width="stretch")
    st.caption("Plain text only. Click Preview text to review it; icons, formatting and click actions stay in place. No model request or added cost.")


def render_color_controls() -> None:
    selection = st.session_state.get("selection")
    if not selection:
        return
    caps = st.session_state.get("selection_colors", {})
    st.subheader("Selected colors")
    st.text(selection["text"][:100] or selection["tag"])
    if not caps:
        st.caption("Select text, a box, or an individual SVG shape to change its colors. Photos and canvas pixels cannot be recolored here.")
        return
    st.selectbox("Color property", list(caps), key="color_property", format_func=lambda prop: COLOR_PROPERTIES[prop], on_change=sync_picker)
    for offset in range(0, len(PALETTE), 4):
        for column, (icon, name, color) in zip(st.columns(4), PALETTE[offset:offset + 4]):
            column.button(f"{icon} {name}", key=f"color_preset_{name.lower()}", help=color,
                          on_click=apply_selected_color, args=(color,), width="stretch")
    st.color_picker("Custom color", key="color_value", on_change=apply_selected_color, width="stretch")
    st.caption("Colors preview instantly without a model request. Background changes replace gradients/images with a solid color. Transparent colors start with a white swatch.")


def render_local_controls(on_accept, on_undo) -> None:
    if not st.session_state.get("selection"):
        return
    st.divider()
    render_text_controls()
    st.divider()
    render_color_controls()
    if st.session_state.get("local_edit_error"):
        st.error(st.session_state.local_edit_error)
    pending = st.session_state.get("pending_kind") in {"color", "local"} and st.session_state.get("pending_result") is not None
    st.caption("Accept or undo all proposed text and color changes together.")
    accept, undo = st.columns(2)
    accept.button("Accept local changes", key="accept_local", on_click=on_accept, disabled=not pending, width="stretch")
    undo.button("Undo local preview", key="undo_local", on_click=on_undo, disabled=not pending, width="stretch")
