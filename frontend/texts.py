"""Plain-text settings target existing text nodes, preserving child markup."""

from pathlib import Path
from frontend.local_edits import LocalEditError, MAX_LOCAL_RULES, apply_settings, valid_local_selector

MAX_TEXT_LENGTH = 4000
MAX_TEXT_NODES = 20
MAX_NODE_INDEX = 2000
TEXT_RUNTIME = (Path(__file__).parent / "assets" / "text_runtime.js").read_text(encoding="utf-8")


def text_capabilities(value) -> list[dict]:
    if not isinstance(value, list) or len(value) > MAX_TEXT_NODES:
        return []
    checked = {}
    for item in value:
        if (not isinstance(item, dict) or type(item.get("index")) is not int
                or not 0 <= item["index"] <= MAX_NODE_INDEX or not isinstance(item.get("text"), str)
                or len(item["text"]) > MAX_TEXT_LENGTH):
            return []
        checked[item["index"]] = {"index": item["index"], "text": item["text"]}
    return list(checked.values())


def validate_text_rules(rules) -> list[dict]:
    if not isinstance(rules, list) or len(rules) > MAX_LOCAL_RULES:
        raise LocalEditError("Too many text changes in this document.")
    checked = {}
    for rule in rules:
        if not isinstance(rule, dict) or not valid_local_selector(rule.get("selector")):
            raise LocalEditError("Select an individual text element first.")
        index, value = rule.get("index"), rule.get("value")
        if (type(index) is not int or not 0 <= index <= MAX_NODE_INDEX
                or not isinstance(value, str) or len(value) > MAX_TEXT_LENGTH or "\x00" in value):
            raise LocalEditError("Enter plain text of up to 4,000 characters for a supported text segment.")
        checked[(rule["selector"], index)] = {"selector": rule["selector"], "index": index, "value": value}
    return list(checked.values())


def apply_text_rules(source: str, changes: list[dict]) -> str:
    return apply_settings(source, changes, attribute="data-mockup-local-text", runtime=TEXT_RUNTIME,
                          validate=validate_text_rules, key=lambda rule: (rule["selector"], rule["index"]))
