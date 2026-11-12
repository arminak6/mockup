"""Local, scoped color changes; never invoke the backend or serialize live DOM."""

from html.parser import HTMLParser
import json
from pathlib import Path
import re


COLOR_PROPERTIES = {"background-color": "Background", "color": "Text", "border-color": "Border",
                    "fill": "SVG fill", "stroke": "SVG stroke"}
MAX_COLOR_RULES = 200
MAX_HTML_BYTES = 2 * 1024 * 1024
TOKEN = r"(?:#[A-Za-z_][\w-]*|[A-Za-z][\w-]*(?::nth-of-type\([1-9]\d*\))?)"
SELECTOR = re.compile(rf"{TOKEN}(?: > {TOKEN})*", re.ASCII)
HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}")
COLOR_RUNTIME = (Path(__file__).parent / "assets" / "color_runtime.js").read_text(encoding="utf-8")


class ColorEditError(ValueError):
    pass


def valid_color_selector(selector) -> bool:
    return isinstance(selector, str) and len(selector) <= 2000 and SELECTOR.fullmatch(selector) is not None and selector.lower() not in {"body", "html"}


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


class ColorBlocks(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.source = source
        self.lines = [0]
        for match in re.finditer("\n", source):
            self.lines.append(match.end())
        self.blocks = []
        self.active = None
        self.data_parts = []
        self.insert_at = None

    def source_position(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        marker = attributes.get("data-mockup-local-colors")
        if tag == "script" and marker in {"data", "runtime"}:
            self.active = (self.source_position(), marker)

    def handle_data(self, text):
        if self.active and self.active[1] == "data":
            self.data_parts.append(text)

    def handle_endtag(self, tag):
        position = self.source_position()
        if tag == "script" and self.active:
            self.blocks.append((self.active[0], self.source.index(">", position) + 1))
            self.active = None
        if tag == "body":
            self.insert_at = position
        elif tag == "html" and self.insert_at is None:
            self.insert_at = position


def apply_color_rules(source: str, changes: list[dict]) -> str:
    """Merge persistent rules and append one data/runtime pair, preserving source."""
    changes = validate_color_rules(changes)
    parser = ColorBlocks(source)
    parser.feed(source)
    if parser.active:
        raise ColorEditError("The document contains an incomplete color block.")
    try:
        previous = validate_color_rules(json.loads("".join(parser.data_parts))) if parser.data_parts else []
    except (ValueError, TypeError):
        raise ColorEditError("Existing color settings could not be read. Undo the previous edit first.") from None
    merged = validate_color_rules(previous + changes) if len(previous) + len(changes) <= MAX_COLOR_RULES else None
    if merged is None:
        # Repeated edits to the same targets should not exhaust the rule limit.
        combined = {(entry["selector"], entry["property"]): entry for entry in previous + changes}
        merged = validate_color_rules(list(combined.values()))
    parts, cursor = [], 0
    for start, end in parser.blocks:
        parts.append(source[cursor:start])
        cursor = end
    parts.append(source[cursor:])
    clean = "".join(parts)
    insertion = ColorBlocks(clean)
    insertion.feed(clean)
    if insertion.insert_at is None:
        raise ColorEditError("The document cannot be updated safely.")
    data = json.dumps(merged, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    block = ('<script type="application/json" data-mockup-local-colors="data">' + data + '</script>'
             '<script data-mockup-local-colors="runtime">' + COLOR_RUNTIME + '</script>')
    updated = clean[:insertion.insert_at] + block + clean[insertion.insert_at:]
    if len(updated.encode("utf-8")) > MAX_HTML_BYTES:
        raise ColorEditError("The updated HTML would exceed the document size limit.")
    return updated
