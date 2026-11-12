from html.parser import HTMLParser

from frontend.preview import local_navigation, preview_document


class Frames(HTMLParser):
    def __init__(self):
        super().__init__()
        self.frames = []
        self.scripts = 0
        self.policies = []
        self.bases = []

    def handle_starttag(self, tag, attrs):
        if tag == "iframe":
            self.frames.append(dict(attrs))
        if tag == "script":
            self.scripts += 1
        if tag == "base":
            self.bases.append(dict(attrs))
        if tag == "meta":
            attributes = dict(attrs)
            if attributes.get("http-equiv") == "Content-Security-Policy":
                self.policies.append(attributes["content"])


def test_untrusted_html_cannot_break_out_of_nested_sandbox():
    hostile = '\"></iframe><script>parent.document.body.innerHTML="changed"</script><iframe src="https://example.com">'
    parser = Frames()
    parser.feed(preview_document(hostile))
    assert len(parser.frames) == 1
    # Exactly one trusted wrapper script, with the hostile script still escaped.
    assert parser.scripts == 1
    frame = parser.frames[0]
    assert set(frame["sandbox"].split()) == {"allow-scripts", "allow-forms"}
    assert "allow-same-origin" not in frame["sandbox"]
    assert frame["referrerpolicy"] == "no-referrer"
    assert hostile in frame["srcdoc"]
    inner = Frames()
    inner.feed(frame["srcdoc"])
    assert "default-src 'none'" in inner.policies[0]
    assert "script-src 'unsafe-inline'" in inner.policies[0]
    assert inner.bases == [{"href": "about:srcdoc", "target": "_self"}]
    assert "frame-src about:" in parser.policies[0]


def test_fragments_are_local_and_relative_routes_are_disabled():
    html = '<a href="#inbox" target="_top">Inbox</a><a href="#">Top</a><a href="/profile">Profile</a><a href="https://example.com">External</a>'
    result = local_navigation(html)
    assert 'href="#inbox"' in result
    assert 'href="#"' in result
    assert "_top" not in result
    assert 'href="/profile"' not in result
    assert 'href="https://example.com"' not in result
    assert result.count('aria-disabled="true"') == 2


def test_navigation_rewrite_preserves_svg_css_and_entities():
    html = '<!doctype html><style>.icon { fill: red; }</style><svg viewBox="0 0 10 10"><path d="M0 0L10 10" /></svg><p>Maps &amp; weather &#x2600;</p><a href="#map" data-note="A &amp; B">Map</a>'
    result = local_navigation(html)
    assert '<svg viewBox="0 0 10 10">' in result
    assert '<path d="M0 0L10 10" />' in result
    assert '<style>.icon { fill: red; }</style>' in result
    assert 'Maps &amp; weather &#x2600;' in result
    assert 'data-note="A &amp; B"' in result


def test_script_source_and_fragment_selectors_survive_preview_processing():
    html = '''<base href="https://example.com"><a href="#inbox">Inbox</a><script>document.querySelector('a[href="#inbox"]').addEventListener('click', event => { event.preventDefault(); document.getElementById('inbox').hidden = false; });</script>'''
    result = local_navigation(html)
    assert "<base" not in result
    assert 'href="#inbox"' in result
    assert html[html.index("<script>"):] in result
