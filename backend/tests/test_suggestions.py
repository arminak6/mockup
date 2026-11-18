import json

import pytest

from backend.suggestions import extract_suggestions, normalize_suggestions


HTML = '''<!doctype html><html><head><title>Example</title></head><body>
<button onclick="this.textContent='Clicked'">Save</button><script>const closing = "</body>";</script></body></html>'''
SUGGESTIONS = [{"label": "Improve contrast", "instruction": "Improve text contrast while preserving the current layout."},
               {"label": "Clarify navigation", "instruction": "Make the active navigation item easier to identify."}]


def with_metadata(value):
    metadata = '<script type="application/json" data-mockup-suggestions>' + json.dumps(value).replace('<', '\\u003c') + '</script>'
    return HTML.replace('</body></html>', metadata + '</body></html>')


@pytest.mark.parametrize("count", [0, 1, 2])
def test_optional_suggestions_are_separate_from_html_and_keep_handlers(count):
    source, suggestions = extract_suggestions(with_metadata(SUGGESTIONS[:count]))
    assert source == HTML
    assert suggestions == SUGGESTIONS[:count]


@pytest.mark.parametrize("value", [None, {}, "not-an-array", [None, {}, {"label": "x"}],
    [{"label": " ", "instruction": "Do it"}], [{"label": "x" * 81, "instruction": "Do it"}],
    [{"label": "x", "instruction": "x" * 1001}], [{"label": "x", "instruction": "bad\0text"}]])
def test_bad_optional_metadata_does_not_break_good_html(value):
    assert extract_suggestions(with_metadata(value)) == (HTML, [])


def test_bad_json_or_large_optional_metadata_is_removed_without_failing_html():
    for value in ['not json', 'x' * 16001, '[' * 1500]:
        source = HTML.replace('</body></html>', '<script type="application/json" data-mockup-suggestions>' + value + '</script></body></html>')
        assert extract_suggestions(source) == (HTML, [])


def test_absent_metadata_preserves_html_and_limits_are_not_filled_with_defaults():
    assert extract_suggestions(HTML) == (HTML, [])
    assert normalize_suggestions(SUGGESTIONS[:1]) == SUGGESTIONS[:1]


def test_deduplication_and_two_suggestion_limit():
    duplicate_label = {"label": "  Improve  contrast  ", "instruction": "Different command"}
    duplicate_instruction = {"label": "Another label", "instruction": SUGGESTIONS[0]["instruction"].upper()}
    assert normalize_suggestions([SUGGESTIONS[0], duplicate_label, duplicate_instruction, SUGGESTIONS[1],
                                  {"label": "Third", "instruction": "Third command"}]) == SUGGESTIONS


def test_multiple_metadata_blocks_are_removed_without_touching_prototype_json():
    prototype = HTML.replace('</body></html>', '<script type="application/json" id="app-data">{"message":"Keep me"}</script></body></html>')
    first = '<script type="application/json" data-mockup-suggestions>' + json.dumps(SUGGESTIONS[:1]) + '</script>'
    second = '<script type="application/json" data-mockup-suggestions>' + json.dumps(SUGGESTIONS[1:]) + '</script>'
    source, suggestions = extract_suggestions(prototype.replace('</body></html>', first + second + '</body></html>'))
    assert source == prototype
    assert suggestions == SUGGESTIONS
