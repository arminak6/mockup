"""Run self-contained prototypes in an isolated JavaScript-enabled preview."""

from html import escape
from html.parser import HTMLParser


class PreviewNavigation(HTMLParser):
    """Keep same-document links local to srcdoc and disable other destinations."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.parts = []

    def rewrite_tag(self, tag, attrs, *, self_closing=False):
        if tag == "base":
            # The trusted preview prefix supplies the only document base.
            return
        if tag not in {"a", "area"}:
            self.parts.append(self.get_starttag_text())
            return
        destinations = [(name, value or "") for name, value in attrs if name in {"href", "xlink:href"}]
        kept = [(name, value) for name, value in attrs if name not in {"href", "xlink:href", "target", "ping", "download"}]
        disabled = False
        for name, destination in destinations:
            destination = destination.strip()
            if not destination or destination.startswith("#"):
                kept.append((name, destination or "#"))
            elif destination.startswith("about:srcdoc#"):
                kept.append((name, destination.removeprefix("about:srcdoc")))
            else:
                disabled = True
        if disabled:
            kept = [(name, value) for name, value in kept if name not in {"href", "xlink:href", "title", "aria-disabled"}]
            kept.extend([
                ("aria-disabled", "true"),
                ("title", "External pages are unavailable in this preview."),
            ])
        attributes = "".join(
            f" {name}" if value is None else f' {name}="{escape(value, quote=True)}"'
            for name, value in kept
        )
        self.parts.append(f"<{tag}{attributes}{' /' if self_closing else ''}>")

    def handle_starttag(self, tag, attrs):
        self.rewrite_tag(tag, attrs)

    def handle_startendtag(self, tag, attrs):
        self.rewrite_tag(tag, attrs, self_closing=True)

    def handle_endtag(self, tag):
        self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        self.parts.append(data)

    def handle_entityref(self, name):
        self.parts.append(f"&{name};")

    def handle_charref(self, name):
        self.parts.append(f"&#{name};")

    def handle_comment(self, data):
        self.parts.append(f"<!--{data}-->")

    def handle_decl(self, decl):
        self.parts.append(f"<!{decl}>")


def local_navigation(html: str) -> str:
    parser = PreviewNavigation()
    parser.feed(html)
    parser.close()
    return "".join(parser.parts)


def preview_document(html: str, *, mobile: bool = False) -> str:
    # Only the trusted wrapper is passed to Streamlit's iframe. The model output
    # is escaped into a nested sandbox with scripts and local form handling,
    # but no same-origin access, popups, downloads, or parent navigation.
    # The outer CSP also constrains child-frame navigation, preventing scripts
    # from bypassing connect-src via location changes to external pages.
    policy = (
        "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
        "img-src data:; font-src data:; connect-src 'none'; object-src 'none'; "
        "base-uri about:; form-action 'none'; worker-src 'none'; "
    )
    outer_policy = policy + "frame-src about:"
    inner_policy = policy + "frame-src 'none'"
    document = (
        '<!doctype html><meta charset="utf-8">'
        f'<meta http-equiv="Content-Security-Policy" content="{escape(inner_policy, quote=True)}">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        # Keep href="#..." readable by prototype JS while resolving native
        # fragment navigation locally instead of reloading the Streamlit host.
        '<base href="about:srcdoc" target="_self">'
        + local_navigation(html)
    )
    width = "390px" if mobile else "100%"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{escape(outer_policy, quote=True)}">
<style>
* {{ box-sizing: border-box; }}
body {{ margin: 0; padding: 2px; background: transparent; font: 12px system-ui, sans-serif; }}
.browser {{ width: {width}; max-width: 100%; margin: 0 auto; border: 1px solid #dce1d8;
  border-radius: 12px; overflow: hidden; background: #fff; }}
.bar {{ height: 36px; display: flex; align-items: center; gap: 5px;
  padding: 0 12px; background: #f1f3ef; border-bottom: 1px solid #e2e5de; }}
.dot {{ width: 7px; height: 7px; border-radius: 100%; background: #c6cdc1; }}
.address {{ color: #647164; margin-left: 12px; }}
iframe {{ display: block; width: 100%; height: 568px; border: 0; background: white; }}
</style></head><body><div class="browser">
<div class="bar" aria-hidden="true"><i class="dot"></i><i class="dot"></i><i class="dot"></i>
<span class="address">mockup.preview</span></div>
<iframe title="Mockup design" sandbox="allow-scripts allow-forms" referrerpolicy="no-referrer"
  allow="geolocation 'none'; camera 'none'; microphone 'none'"
  srcdoc="{escape(document, quote=True)}"></iframe>
</div></body></html>"""
