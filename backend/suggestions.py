"""Extract optional improvement metadata from the same HTML model response."""

from html.parser import HTMLParser
import json
import re

MAX_LABEL = 80
MAX_INSTRUCTION = 1000
MAX_METADATA = 16000


def normalize_suggestions(value) -> list[dict[str, str]]:
    if not isinstance(value, list):
        return []
    result, labels, instructions = [], set(), set()
    for item in value[:8]:
        if not isinstance(item, dict):
            continue
        label, instruction = item.get("label"), item.get("instruction")
        if not isinstance(label, str) or not isinstance(instruction, str):
            continue
        label, instruction = " ".join(label.split()), instruction.strip()
        if not 1 <= len(label) <= MAX_LABEL or not 1 <= len(instruction) <= MAX_INSTRUCTION:
            continue
        if "\x00" in label or "\x00" in instruction:
            continue
        instruction_key = " ".join(instruction.split()).casefold()
        if label.casefold() in labels or instruction_key in instructions:
            continue
        result.append({"label": label, "instruction": instruction})
        labels.add(label.casefold())
        instructions.add(instruction_key)
        if len(result) == 2:
            break
    return result


class SuggestionMetadata(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.source = source
        self.lines = [0] + [match.end() for match in re.finditer("\n", source)]
        self.start = None
        self.blocks, self.items = [], []

    def position(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag, attrs):
        if tag == "script" and "data-mockup-suggestions" in dict(attrs):
            self.start = self.position()
            self.content_start = self.start + len(self.get_starttag_text())

    def handle_endtag(self, tag):
        if tag != "script" or self.start is None:
            return
        end = self.position()
        self.blocks.append((self.start, self.source.index(">", end) + 1))
        raw = self.source[self.content_start:end]
        if len(raw) <= MAX_METADATA and len(self.items) < 2:
            try:
                self.items = normalize_suggestions(self.items + normalize_suggestions(json.loads(raw)))
            except (ValueError, RecursionError):
                pass  # Optional metadata never causes a valid mockup to fail.
        self.start = None


def extract_suggestions(source: str) -> tuple[str, list[dict[str, str]]]:
    parser = SuggestionMetadata(source)
    parser.feed(source)
    parts, cursor = [], 0
    for start, end in parser.blocks:
        parts.append(source[cursor:start])
        cursor = end
    parts.append(source[cursor:])
    return "".join(parts), parser.items
