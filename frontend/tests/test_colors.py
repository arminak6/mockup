import json
import re

import pytest

from frontend.colors import ColorEditError, apply_color_rules, color_capabilities, validate_color_rules


HTML = '''<!doctype html><html><head><title>Colors</title></head><body>
<button id="a" onclick="this.textContent='Clicked'" style="background:red!important">A</button><button id="b">B</button>
<script>const closingHead = "</head>"; const closingBody = "</body>";</script></body></html>'''


def read_rules(html):
    return json.loads(re.search(r'<script type="application/json" data-mockup-local-colors="data">(.*?)</script>', html, re.S).group(1))


def test_color_export_preserves_source_handlers_and_only_adds_scoped_runtime():
    edited = apply_color_rules(HTML, [{"selector": "#a", "property": "background-color", "value": "#00aa33"}])
    assert read_rules(edited) == [{"selector": "#a", "property": "background-color", "value": "#00AA33"}]
    assert '<button id="a" onclick="this.textContent=\'Clicked\'" style="background:red!important">A</button><button id="b">B</button>' in edited
    assert 'const closingHead = "</head>"; const closingBody = "</body>";' in edited
    assert edited.endswith('</script></body></html>')


def test_repeated_color_edits_merge_rules_without_duplicate_runtimes():
    first = apply_color_rules(HTML, [{"selector": "#a", "property": "color", "value": "#FFFFFF"}])
    second = apply_color_rules(first, [{"selector": "#a", "property": "color", "value": "#000000"},
                                      {"selector": "#b", "property": "background-color", "value": "#0000FF"}])
    assert read_rules(second) == [{"selector": "#a", "property": "color", "value": "#000000"},
                                  {"selector": "#b", "property": "background-color", "value": "#0000FF"}]
    assert second.count('data-mockup-local-colors="runtime"') == 1
    assert second.count('<script type="application/json" data-mockup-local-colors="data">') == 1


@pytest.mark.parametrize("selector", ["*", "body", "html", "#a, #b", "#a {color:red}", "#a</style><script>x</script>", "[onclick]", ".shared"])
def test_unsafe_or_broad_color_selectors_are_rejected(selector):
    with pytest.raises(ColorEditError):
        apply_color_rules(HTML, [{"selector": selector, "property": "color", "value": "#FFFFFF"}])


@pytest.mark.parametrize("prop,value", [("background-image", "#000000"), ("color", "url(https://example.com)"), ("color", "red"), ("color", "#12345G")])
def test_only_supported_properties_and_hex_colors_are_accepted(prop, value):
    with pytest.raises(ColorEditError):
        validate_color_rules([{"selector": "#a", "property": prop, "value": value}])


def test_capability_metadata_is_bounded_to_supported_colors():
    assert color_capabilities({"color": "#aa0011", "fill": "#123456", "content": "bad", "stroke": "url(x)"}) == {
        "color": "#AA0011", "fill": "#123456",
    }


def test_missing_html_end_and_broken_saved_data_are_safe_errors():
    with pytest.raises(ColorEditError):
        apply_color_rules("<div>fragment</div>", [])
    with pytest.raises(ColorEditError):
        apply_color_rules('<html><body><script type="application/json" data-mockup-local-colors="data">broken</script></body></html>', [])
