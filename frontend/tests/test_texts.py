import json
import re

import pytest

from frontend.colors import apply_color_rules
from frontend.local_edits import LocalEditError
from frontend.texts import apply_text_rules, text_capabilities, validate_text_rules

HTML = '''<!doctype html><html><body><button id="a" onclick="this.dataset.clicked='yes'"><svg><circle r="5"/></svg> Save </button>
<p id="b">One <strong>bold</strong> two</p><script>const close = "</body>";</script></body></html>'''


def read_rules(source):
    return json.loads(re.search(r'<script type="application/json" data-mockup-local-text="data">(.*?)</script>', source, re.S).group(1))


def test_text_export_preserves_handlers_markup_and_treats_html_as_plain_text():
    value = 'Continua 🚀 </script><script>window.injected=true</script> & "quotes"'
    edited = apply_text_rules(HTML, [{"selector": "#a", "index": 1, "value": value}])
    assert read_rules(edited) == [{"selector": "#a", "index": 1, "value": value}]
    assert HTML.removesuffix('</body></html>') in edited
    assert '<script>window.injected=true</script>' not in edited
    assert edited.endswith('</script></body></html>')


def test_repeated_text_edits_merge_with_saved_colors_without_duplicate_blocks():
    first = apply_color_rules(HTML, [{"selector": "#a", "property": "color", "value": "#FFFFFF"}])
    second = apply_text_rules(first, [{"selector": "#a", "index": 1, "value": "Next"}])
    third = apply_text_rules(second, [{"selector": "#a", "index": 1, "value": "Done"}, {"selector": "#b", "index": 2, "value": "end"}])
    assert read_rules(third) == [{"selector": "#a", "index": 1, "value": "Done"}, {"selector": "#b", "index": 2, "value": "end"}]
    assert third.count('<script data-mockup-local-text="runtime">') == 1
    assert third.count('<script data-mockup-local-colors="runtime">') == 1


@pytest.mark.parametrize("change", [
    {"selector": ".shared", "index": 0, "value": "x"},
    {"selector": "body", "index": 0, "value": "x"},
    {"selector": "#a", "index": True, "value": "x"},
    {"selector": "#a", "index": -1, "value": "x"},
    {"selector": "#a", "index": 2001, "value": "x"},
    {"selector": "#a", "index": 0, "value": "x" * 4001},
    {"selector": "#a", "index": 0, "value": "nul\0text"},
])
def test_text_rules_reject_broad_targets_and_unbounded_values(change):
    with pytest.raises(LocalEditError):
        validate_text_rules([change])


def test_text_metadata_empty_text_unicode_and_bounds():
    assert text_capabilities([{"index": 1, "text": "Città 🚀"}, {"index": 2, "text": ""}]) == [{"index": 1, "text": "Città 🚀"}, {"index": 2, "text": ""}]
    assert text_capabilities([{"index": False, "text": "x"}]) == []
    assert text_capabilities([{"index": 0, "text": "x"}] * 21) == []
    assert text_capabilities([{"index": 0, "text": "x" * 4001}]) == []


def test_text_document_size_and_incomplete_settings_fail_safely():
    with pytest.raises(LocalEditError, match="size limit"):
        apply_text_rules('<html><body>' + 'x' * (2 * 1024 * 1024) + '</body></html>', [{"selector": "#a", "index": 0, "value": "x"}])
    with pytest.raises(LocalEditError):
        apply_text_rules('<html><body><script data-mockup-local-text="data">[', [])
