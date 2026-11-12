"""Bounded local settings embedded without rewriting prototype source."""

from html.parser import HTMLParser
import json
import re

MAX_LOCAL_RULES = 200
MAX_HTML_BYTES = 2 * 1024 * 1024
TOKEN = r"(?:#[A-Za-z_][\w-]*|[A-Za-z][\w-]*(?::nth-of-type\([1-9]\d*\))?)"
SELECTOR = re.compile(rf"{TOKEN}(?: > {TOKEN})*", re.ASCII)


class LocalEditError(ValueError):
    pass


def valid_local_selector(selector) -> bool:
    return (isinstance(selector, str) and len(selector) <= 2000
            and SELECTOR.fullmatch(selector) is not None and selector.lower() not in {"body", "html"})


class SettingsBlocks(HTMLParser):
    def __init__(self, source, attribute):
        super().__init__(convert_charrefs=False)
        self.source, self.attribute = source, attribute
        self.lines = [0] + [match.end() for match in re.finditer("\n", source)]
        self.blocks, self.data_parts = [], []
        self.active = self.insert_at = None

    def source_position(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag, attrs):
        marker = dict(attrs).get(self.attribute)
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


def apply_settings(source, changes, *, attribute, runtime, validate, key) -> str:
    changes = validate(changes)
    parser = SettingsBlocks(source, attribute)
    parser.feed(source)
    if parser.active:
        raise LocalEditError("The document contains an incomplete local settings block.")
    try:
        previous = validate(json.loads("".join(parser.data_parts))) if parser.data_parts else []
    except (ValueError, TypeError):
        raise LocalEditError("Existing local settings could not be read. Undo the previous edit first.") from None
    merged = validate(list({key(entry): entry for entry in previous + changes}.values()))
    parts, cursor = [], 0
    for start, end in parser.blocks:
        parts.append(source[cursor:start])
        cursor = end
    parts.append(source[cursor:])
    clean = "".join(parts)
    insertion = SettingsBlocks(clean, attribute)
    insertion.feed(clean)
    if insertion.insert_at is None:
        raise LocalEditError("The document cannot be updated safely.")
    data = json.dumps(merged, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    block = (f'<script type="application/json" {attribute}="data">' + data + '</script>'
             f'<script {attribute}="runtime">' + runtime + '</script>')
    updated = clean[:insertion.insert_at] + block + clean[insertion.insert_at:]
    if len(updated.encode("utf-8")) > MAX_HTML_BYTES:
        raise LocalEditError("The updated HTML would exceed the document size limit.")
    return updated
