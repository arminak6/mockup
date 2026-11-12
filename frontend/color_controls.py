"""Local color property controls and proposal state, independent of inference."""

from dataclasses import replace

import streamlit as st

from frontend.colors import COLOR_PROPERTIES, ColorEditError, apply_color_rules, color_capabilities, valid_color_selector


PALETTE = [("🔴", "Red", "#DC2626"), ("🟠", "Orange", "#F97316"), ("🟡", "Yellow", "#EAB308"),
           ("🟢", "Green", "#16A34A"), ("🔵", "Blue", "#2563EB"), ("🟣", "Purple", "#9333EA"),
           ("⚫", "Black", "#111827"), ("⚪", "White", "#FFFFFF")]


def reset_color_changes() -> None:
    st.session_state.color_changes = []
    st.session_state.pending_kind = None
    st.session_state.color_error = None


def remember_color_selection(selection, colors) -> None:
    caps = color_capabilities(colors) if selection and valid_color_selector(selection["selector"]) else {}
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
    if st.session_state.get("pending_result") is not None and st.session_state.get("pending_kind") != "color":
        return
    if value is not None:
        st.session_state.color_value = value
    value = st.session_state.get("color_value")
    changes = [entry for entry in st.session_state.get("color_changes", [])
               if (entry["selector"], entry["property"]) != (selection["selector"], prop)]
    changes.append({"selector": selection["selector"], "property": prop, "value": value})
    try:
        html = apply_color_rules(st.session_state.result.html, changes)
    except ColorEditError as error:
        st.session_state.color_error = str(error)
        return
    st.session_state.color_changes = changes
    st.session_state.pending_result = replace(st.session_state.result, html=html)
    st.session_state.pending_kind = "color"
    st.session_state.color_error = None


def render_color_controls(on_accept, on_undo) -> None:
    selection = st.session_state.get("selection")
    if not selection:
        return
    caps = st.session_state.get("selection_colors", {})
    st.divider()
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
    if st.session_state.get("color_error"):
        st.error(st.session_state.color_error)
    pending = st.session_state.get("pending_kind") == "color" and st.session_state.get("pending_result") is not None
    accept, undo = st.columns(2)
    accept.button("Accept color changes", key="accept_colors", on_click=on_accept, disabled=not pending, width="stretch")
    undo.button("Undo color preview", key="undo_colors", on_click=on_undo, disabled=not pending, width="stretch")
