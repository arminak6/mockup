"""Run self-contained prototypes in an isolated JavaScript-enabled preview."""

from html import escape
from html.parser import HTMLParser
from pathlib import Path
import re

from frontend.colors import COLOR_RUNTIME
from frontend.texts import TEXT_RUNTIME


ASSETS = Path(__file__).parent / "assets"
PREVIEW_STYLES = (ASSETS / "preview.css").read_text(encoding="utf-8")
PREVIEW_SCRIPT = (ASSETS / "preview.js").read_text(encoding="utf-8")
SELECTION_SCRIPT = (ASSETS / "selection.js").read_text(encoding="utf-8")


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


def preview_document(html: str, *, mobile: bool = False, editor_channel: str | None = None) -> str:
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
    if editor_channel is not None and not re.fullmatch(r"[0-9a-f]{32}", editor_channel):
        raise ValueError("Invalid preview channel.")
    selection_script = "" if editor_channel is None else (
        '<script>' + COLOR_RUNTIME + '</script><script>' + TEXT_RUNTIME + '</script><script>'
        + SELECTION_SCRIPT.replace("__EDITOR_CHANNEL__", editor_channel) + '</script>'
    )
    document = (
        '<!doctype html><meta charset="utf-8">'
        f'<meta http-equiv="Content-Security-Policy" content="{escape(inner_policy, quote=True)}">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        # Keep href="#..." readable by prototype JS while resolving native
        # fragment navigation locally instead of reloading the Streamlit host.
        '<base href="about:srcdoc" target="_self">'
        + selection_script
        + local_navigation(html)
    )
    handles = "" if mobile else "".join(
        f'<button type="button" class="resize-handle" data-direction="{direction}" '
        f'aria-label="Resize {label}" aria-describedby="resize-hint" '
        'title="Drag to resize, or use arrow keys (Shift for larger steps)"></button>'
        for direction, label in (
            ("n", "top edge"), ("e", "right edge"), ("s", "bottom edge"), ("w", "left edge"),
            ("ne", "top-right corner"), ("se", "bottom-right corner"),
            ("sw", "bottom-left corner"), ("nw", "top-left corner"),
        )
    )
    hint = "Fixed mobile preview" if mobile else "Drag any border or corner to resize"
    reset = "" if mobile else '<button type="button" class="reset" id="reset-size">Reset size</button>'
    parent_button = "" if editor_channel is None else '<button type="button" class="reset" id="select-parent" disabled>Select parent</button>'
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{escape(outer_policy, quote=True)}">
<style>{PREVIEW_STYLES}</style></head><body data-resizable="{str(not mobile).lower()}" data-editor-channel="{editor_channel or ''}">
<div class="toolbar"><span class="hint" id="resize-hint">{hint}</span>
<output class="dimensions" id="viewport-size" aria-label="Preview dimensions"></output>{parent_button}{reset}</div>
<div class="stage" id="preview-stage"><div class="browser" id="preview-window"><div class="surface">
<div class="bar" aria-hidden="true"><i class="dot"></i><i class="dot"></i><i class="dot"></i>
<span class="address">mockup.preview</span></div>
<iframe id="design-frame" title="Mockup design" sandbox="allow-scripts allow-forms" referrerpolicy="no-referrer"
  allow="geolocation 'none'; camera 'none'; microphone 'none'"
  srcdoc="{escape(document, quote=True)}"></iframe>
</div>{handles}</div></div><script id="preview-controls">{PREVIEW_SCRIPT}</script></body></html>"""
