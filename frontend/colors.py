"""Local, scoped color changes; never invoke the backend or serialize live DOM."""

from pathlib import Path
import re

from frontend.local_edits import LocalEditError, MAX_LOCAL_RULES, apply_settings, valid_local_selector

COLOR_PROPERTIES = {"background-color": "Background", "color": "Text", "border-color": "Border",
                    "fill": "SVG fill", "stroke": "SVG stroke"}
MAX_COLOR_RULES = MAX_LOCAL_RULES
HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}")
COLOR_RUNTIME = (Path(__file__).parent / "assets" / "color_runtime.js").read_text(encoding="utf-8")


ColorEditError = LocalEditError
valid_color_selector = valid_local_selector


def color_capabilities(value) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    return {prop: value[prop].upper() for prop in COLOR_PROPERTIES
            if isinstance(value.get(prop), str) and HEX_COLOR.fullmatch(value[prop])}


def validate_color_rules(rules) -> list[dict]:
    if not isinstance(rules, list) or len(rules) > MAX_COLOR_RULES:
        raise ColorEditError("Too many color changes in this document.")
    checked = {}
    for rule in rules:
        if not isinstance(rule, dict) or not valid_color_selector(rule.get("selector")):
            raise ColorEditError("Select an individual element with a supported color target.")
        prop, value = rule.get("property"), rule.get("value")
        if prop not in COLOR_PROPERTIES or not isinstance(value, str) or not HEX_COLOR.fullmatch(value):
            raise ColorEditError("Choose a valid color and color property.")
        checked[(rule["selector"], prop)] = {"selector": rule["selector"], "property": prop, "value": value.upper()}
    return list(checked.values())


def apply_color_rules(source: str, changes: list[dict]) -> str:
    return apply_settings(source, changes, attribute="data-mockup-local-colors", runtime=COLOR_RUNTIME,
                          validate=validate_color_rules, key=lambda rule: (rule["selector"], rule["property"]))
