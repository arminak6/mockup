"""Browser regression checks; use an installed browser, never a user profile."""

from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import threading

import pytest

from frontend.preview import preview_document
from frontend.colors import apply_color_rules
from frontend.texts import apply_text_rules


@pytest.fixture
def browser():
    sync_api = pytest.importorskip("playwright.sync_api")
    candidates = [
        os.getenv("PREVIEW_BROWSER_EXECUTABLE"),
        shutil.which("chromium"), shutil.which("google-chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    executable = next((candidate for candidate in candidates if candidate and Path(candidate).is_file()), None)
    if executable is None:
        pytest.skip("Set PREVIEW_BROWSER_EXECUTABLE to an installed Chromium browser.")
    with sync_api.sync_playwright() as playwright:
        instance = playwright.chromium.launch(executable_path=executable, headless=True)
        yield instance
        instance.close()


@pytest.fixture
def preview_host():
    state = {"html": "", "requests": 0, "mobile": False, "editor_channel": None, "standalone": False}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return
            state["requests"] += 1
            # Like Streamlit, the host needs JS to build its UI. The prototype
            # must never navigate to that host, even with scripts enabled.
            content = (
                '<!doctype html><html><body><noscript>You need to enable JavaScript to run this app.</noscript>'
                '<button id="toggle-preview" onclick="const frame = document.getElementById(\'preview\'); frame.hidden = !frame.hidden;">Toggle preview</button>'
                '<script>window.selections = []; window.addEventListener("message", event => { if (event.source === document.getElementById("preview").contentWindow && event.data.type === "mockup-selection") window.selections.push(event.data); }); document.body.insertAdjacentHTML("beforeend", '
                + json.dumps('<iframe id="preview" style="width:100%;height:1000px;border:0" srcdoc="' + escape(preview_document(state["html"], mobile=state["mobile"], editor_channel=state["editor_channel"]), quote=True) + '"></iframe>')
                + ');</script></body></html>'
            ).encode()
            if state["standalone"]:
                content = state["html"].encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/", state
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_fragment_clicks_stay_in_mockup_without_reloading_host(browser, preview_host):
    url, state = preview_host
    state["html"] = '<!doctype html><html><body><h1>Mockup</h1><a id="jump" href="#details">Details</a><a id="placeholder" href="#">Action</a><section id="details">Design details</section></body></html>'
    page = browser.new_page()
    try:
        page.goto(url)
        design = page.frame_locator("#preview").frame_locator('iframe[title="Mockup design"]')
        design.locator("#jump").click()
        assert "You need to enable JavaScript" not in design.locator("body").inner_text()
        design.locator("#placeholder").click()
        assert design.locator("h1").inner_text() == "Mockup"
        assert state["requests"] == 1
    finally:
        page.close()


def test_external_routes_stay_disabled_and_inline_handlers_work(browser, preview_host):
    url, state = preview_host
    state["html"] = '<!doctype html><html><body><h1>Mockup</h1><a id="route" href="/inbox">Inbox</a><a id="external" href="https://example.com" target="_top">External</a><button id="scripted" onclick="document.body.innerHTML=\'changed\'">Action</button></body></html>'
    page = browser.new_page()
    try:
        page.goto(url)
        design = page.frame_locator("#preview").frame_locator('iframe[title="Mockup design"]')
        assert design.locator("#route").get_attribute("href") is None
        assert design.locator("#external").get_attribute("href") is None
        design.locator("#route").click()
        design.locator("#scripted").click()
        assert design.locator("body").inner_text() == "changed"
        assert state["requests"] == 1
    finally:
        page.close()


def test_toggles_filters_navigation_markers_and_local_forms_work(browser, preview_host):
    url, state = preview_host
    state["html"] = '''<!doctype html><html lang="it"><body>
<h1>BEALERT demo</h1><a id="navigation" href="#inbox">Inbox</a>
<input id="layer" type="checkbox" checked aria-label="Risk layer"><div id="risk">Risk area</div>
<button id="marker" data-name="Shelter A">Shelter marker</button><div id="detail" hidden></div>
<section id="inbox" hidden><select id="filter" aria-label="Message filter"><option value="all">All</option><option value="alert">Alerts</option></select>
<div data-kind="alert">Flood alert</div><div data-kind="update">Road update</div></section>
<form id="search"><input id="territory" required aria-label="Territory"><button>Choose territory</button></form><output id="chosen"></output>
<script>
document.getElementById('layer').addEventListener('change', e => document.getElementById('risk').hidden = !e.target.checked);
document.getElementById('marker').addEventListener('click', e => { const d = document.getElementById('detail'); d.hidden = false; d.textContent = e.target.dataset.name; });
document.querySelector('a[href="#inbox"]').addEventListener('click', e => { e.preventDefault(); document.querySelector(e.currentTarget.getAttribute('href')).hidden = false; });
document.getElementById('filter').addEventListener('change', e => document.querySelectorAll('[data-kind]').forEach(row => row.hidden = e.target.value !== 'all' && row.dataset.kind !== e.target.value));
document.getElementById('search').addEventListener('submit', e => { e.preventDefault(); document.getElementById('chosen').textContent = document.getElementById('territory').value; });
</script></body></html>'''
    page = browser.new_page()
    try:
        page.goto(url)
        design = page.frame_locator("#preview").frame_locator('iframe[title="Mockup design"]')
        design.locator("#layer").uncheck()
        assert design.locator("#risk").is_hidden()
        design.locator("#layer").check()
        assert design.locator("#risk").is_visible()
        design.locator("#marker").click()
        assert design.locator("#detail").inner_text() == "Shelter A"
        design.locator("#navigation").click()
        assert design.locator("#inbox").is_visible()
        design.locator("#filter").select_option("alert")
        assert design.locator('[data-kind="alert"]').is_visible()
        assert design.locator('[data-kind="update"]').is_hidden()
        design.locator("#territory").fill("Lucca")
        design.get_by_role("button", name="Choose territory").click()
        assert design.locator("#chosen").inner_text() == "Lucca"
        assert state["requests"] == 1
    finally:
        page.close()


def test_scripts_cannot_access_parent_or_make_network_requests(browser, preview_host):
    url, state = preview_host
    state["html"] = f'''<!doctype html><html><body><h1>Isolated prototype</h1>
<output id="parent"></output><output id="network"></output><output id="image"></output>
<script>
try {{ parent.document.body.dataset.changed = 'yes'; document.getElementById('parent').textContent = 'accessible'; }}
catch {{ document.getElementById('parent').textContent = 'blocked'; }}
fetch('{url}fetch').then(() => document.getElementById('network').textContent = 'accessible').catch(() => document.getElementById('network').textContent = 'blocked');
const image = new Image(); image.onerror = () => document.getElementById('image').textContent = 'blocked'; image.src = '{url}image';
</script></body></html>'''
    page = browser.new_page()
    try:
        page.goto(url)
        design = page.frame_locator("#preview").frame_locator('iframe[title="Mockup design"]')
        design.locator('#network:text-is("blocked")').wait_for()
        design.locator('#image:text-is("blocked")').wait_for()
        assert design.locator("#parent").inner_text() == "blocked"
        assert page.locator("body").get_attribute("data-changed") is None
        assert state["requests"] == 1
    finally:
        page.close()


def test_script_navigation_cannot_bypass_network_restrictions(browser, preview_host):
    url, state = preview_host
    state["html"] = f'''<!doctype html><html><body><button id="leave" onclick="location.href='{url}leave'">Leave</button></body></html>'''
    page = browser.new_page()
    try:
        page.goto(url)
        design = page.frame_locator("#preview").frame_locator('iframe[title="Mockup design"]')
        with page.expect_console_message(predicate=lambda message: "frame-src" in message.text):
            design.locator("#leave").click()
        assert state["requests"] == 1
        assert page.url == url
    finally:
        page.close()


def test_personalize_edges_corners_and_reset_preserve_the_running_app(browser, preview_host):
    url, state = preview_host
    state["html"] = '''<!doctype html><html><head><style>
#layout { color: rgb(0, 0, 255); } @media (max-width: 480px) { #layout { color: rgb(255, 0, 0); } }
</style></head><body><p id="layout">Responsive layout</p>
<button id="counter" onclick="this.textContent = Number(this.textContent) + 1">0</button></body></html>'''
    page = browser.new_page(viewport={"width": 1280, "height": 1100})
    try:
        page.goto(url)
        controls = page.frame_locator("#preview")
        design = controls.frame_locator('iframe[title="Mockup design"]')
        design.locator("#counter").click()

        def viewport():
            return design.locator("body").evaluate("() => ({width: innerWidth, height: innerHeight})")

        def drag(direction, dx, dy):
            handle = controls.locator(f'[data-direction="{direction}"]')
            bounds = handle.bounding_box()
            assert bounds is not None
            x, y = bounds["x"] + bounds["width"] / 2, bounds["y"] + bounds["height"] / 2
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(x + dx, y + dy, steps=8)
            page.mouse.up()

        initial = viewport()
        for direction, dx, dy in (("n", 0, 40), ("e", -80, 0), ("s", 0, 80), ("w", 80, 0),
                                  ("ne", -80, 40), ("se", -80, 80), ("sw", 80, 80), ("nw", 80, 40)):
            controls.get_by_role("button", name="Reset size", exact=True).click()
            drag(direction, dx, dy)
            updated = viewport()
            expected_width = initial["width"] - (80 if dx else 0)
            expected_height = initial["height"] + (80 if "s" in direction else -40 if dy else 0)
            assert updated == {"width": expected_width, "height": expected_height}, (direction, updated)
            assert design.locator("#counter").inner_text() == "1"

        controls.get_by_role("button", name="Reset size", exact=True).click()
        drag("se", 420 - initial["width"], 120)
        assert viewport() == {"width": 420, "height": initial["height"] + 120}
        assert design.locator("#layout").evaluate("e => getComputedStyle(e).color") == "rgb(255, 0, 0)"
        assert controls.locator("#viewport-size").inner_text() == f"420 × {initial['height'] + 120} px"
        controls.get_by_role("button", name="Resize right edge", exact=True).focus()
        controls.get_by_role("button", name="Resize right edge", exact=True).press("ArrowRight")
        assert viewport()["width"] == 430
        # Hiding a tab must not collapse the saved viewport to zero width.
        page.get_by_role("button", name="Toggle preview", exact=True).click()
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        page.get_by_role("button", name="Toggle preview", exact=True).click()
        assert viewport() == {"width": 430, "height": initial["height"] + 120}
        controls.get_by_role("button", name="Reset size", exact=True).click()
        assert viewport() == initial
        assert design.locator("#counter").inner_text() == "1"
        assert state["requests"] == 1
    finally:
        page.close()


def test_mobile_preset_is_fixed_without_resize_handles(browser, preview_host):
    url, state = preview_host
    state["mobile"] = True
    state["html"] = '<!doctype html><html><body><h1>Mobile app</h1></body></html>'
    page = browser.new_page(viewport={"width": 1280, "height": 1100})
    try:
        page.goto(url)
        controls = page.frame_locator("#preview")
        design = controls.frame_locator('iframe[title="Mockup design"]')
        assert design.locator("body").evaluate("() => [innerWidth, innerHeight]") == [390, 568]
        assert controls.locator(".resize-handle").count() == 0
        assert controls.get_by_role("button", name="Reset size", exact=True).count() == 0
        page.set_viewport_size({"width": 900, "height": 1100})
        assert design.locator("body").evaluate("() => [innerWidth, innerHeight]") == [390, 568]
        assert state["requests"] == 1
    finally:
        page.close()


def test_selection_highlights_without_clicking_app_and_parent_selection_works(browser, preview_host):
    url, state = preview_host
    channel = "a" * 32
    state["editor_channel"] = channel
    state["html"] = '<!doctype html><html><body><section id="card"><h1>Example</h1><button id="save" onclick="this.textContent=\'Clicked\'">Save</button></section></body></html>'
    page = browser.new_page(viewport={"width": 1280, "height": 1100})
    try:
        page.goto(url)
        controls = page.frame_locator("#preview")
        design = controls.frame_locator('iframe[title="Mockup design"]')
        design.locator("#save").wait_for()
        page.locator("#preview").evaluate("(frame, channel) => frame.contentWindow.postMessage({type:'mockup-select-mode', channel, enabled:true}, '*')", channel)
        controls.get_by_role("button", name="Select parent", exact=True).wait_for(state="visible")
        design.locator("#save").click()
        page.wait_for_function("() => window.selections.length === 1")
        selected = page.evaluate("window.selections[0].selection")
        assert selected == {"selector": "#save", "tag": "button", "text": "Save", "html": '<button id="save" onclick="this.textContent=\'Clicked\'">Save</button>'}
        assert design.locator("#save").inner_text() == "Save"
        assert design.locator('[data-mockup-editor="overlay"]').is_visible()
        controls.get_by_role("button", name="Select parent", exact=True).click()
        page.wait_for_function("() => window.selections.length === 2")
        assert page.evaluate("window.selections[1].selection.selector") == "#card"
        assert "data-mockup-editor" not in page.evaluate("window.selections[1].selection.html")
        page.locator("#preview").evaluate("(frame, channel) => frame.contentWindow.postMessage({type:'mockup-select-mode', channel, enabled:false}, '*')", channel)
        design.locator("#save").click()
        assert design.locator("#save").inner_text() == "Clicked"
        assert state["requests"] == 1
    finally:
        page.close()


def test_selection_bridge_rejects_wrong_sources_channels_and_oversized_messages(browser, preview_host):
    url, state = preview_host
    channel = "b" * 32
    state["editor_channel"] = channel
    state["html"] = '<!doctype html><html><body><button id="save">Save</button></body></html>'
    page = browser.new_page()
    try:
        page.goto(url)
        controls = page.frame_locator("#preview")
        design = controls.frame_locator('iframe[title="Mockup design"]')
        design.locator("#save").wait_for()
        page.locator("#preview").evaluate("(frame, channel) => frame.contentWindow.postMessage({type:'mockup-select-mode', channel, enabled:true}, '*')", channel)
        # These attempt to cross the relay boundary, rather than selecting UI.
        controls.locator("body").evaluate("(body, channel) => window.postMessage({type:'mockup-selection',channel,selection:null}, '*')", channel)
        design.locator("body").evaluate("() => parent.postMessage({type:'mockup-selection',channel:'wrong',selection:null}, '*')")
        design.locator("body").evaluate("(body, channel) => parent.postMessage({type:'mockup-selection',channel,selection:{selector:'x'.repeat(2001),tag:'p',text:'',html:'<p>x</p>'}}, '*')", channel)
        # A subsequent valid click provides an ordered marker after the rejected packets.
        design.locator("#save").click()
        page.wait_for_function("() => window.selections.length >= 1")
        assert page.evaluate("window.selections.length") == 1
        assert page.evaluate("window.selections[0].selection.selector") == "#save"
        assert state["requests"] == 1
    finally:
        page.close()


def test_local_color_preview_scopes_restores_and_keeps_running_app(browser, preview_host):
    from playwright.sync_api import expect
    url, state = preview_host
    channel = "c" * 32
    state["editor_channel"] = channel
    state["html"] = '''<!doctype html><html><head><style>
.shared{background:#193e59;color:white;border:2px solid #334455;background-image:linear-gradient(red,blue)}
</style></head><body><button id="a" class="shared" style="background-color:#193e59!important" onclick="document.getElementById('count').textContent++">A</button>
<button id="b" class="shared">B</button><output id="count">0</output></body></html>'''
    page = browser.new_page(viewport={"width": 1280, "height": 1100})
    try:
        page.goto(url)
        controls = page.frame_locator("#preview")
        design = controls.frame_locator('iframe[title="Mockup design"]')
        design.locator("#a").click()
        assert design.locator("#count").inner_text() == "1"

        def send(packet):
            page.locator("#preview").evaluate("(frame, packet) => frame.contentWindow.postMessage(packet, '*')", {"channel": channel, **packet})

        send({"type": "mockup-select-mode", "enabled": True})
        design.locator("#a").click()
        page.wait_for_function("() => window.selections.length === 1")
        assert page.evaluate("window.selections[0].colors") == {"background-color": "#193E59", "color": "#FFFFFF", "border-color": "#334455"}
        send({"type": "mockup-color-preview", "changes": [{"selector": "#a", "property": "background-color", "value": "#16A34A"}]})
        expect(design.locator("#a")).to_have_css("background-color", "rgb(22, 163, 74)")
        assert design.locator("#a").evaluate("e=>getComputedStyle(e).backgroundImage") == "none"
        assert design.locator("#b").evaluate("e=>getComputedStyle(e).backgroundColor") == "rgb(25, 62, 89)"
        assert "linear-gradient" in design.locator("#b").evaluate("e=>getComputedStyle(e).backgroundImage")
        assert design.locator("#count").inner_text() == "1"
        send({"type": "mockup-select-mode", "enabled": False})
        design.locator("#a").click()
        assert design.locator("#count").inner_text() == "2"
        send({"type": "mockup-color-preview", "changes": []})
        expect(design.locator("#a")).to_have_css("background-color", "rgb(25, 62, 89)")
        assert "linear-gradient" in design.locator("#a").evaluate("e=>getComputedStyle(e).backgroundImage")
        assert design.locator("#a").evaluate("e=>e.style.getPropertyPriority('background-color')") == "important"
        assert state["requests"] == 1
    finally:
        page.close()


def test_accepted_color_export_handles_dynamic_svg_and_keeps_other_elements(browser, preview_host):
    from playwright.sync_api import expect
    url, state = preview_host
    source = '''<!doctype html><html><body><svg id="map" viewBox="0 0 200 100" width="200" height="100"><g id="points"></g><circle id="other" cx="150" cy="50" r="15" fill="blue" stroke="orange"/></svg>
<button id="render">Render again</button><output id="count">0</output>
<script>function render(){document.getElementById('points').innerHTML='<circle id="dot" cx="50" cy="50" r="15" fill="blue" stroke="orange" />';document.getElementById('dot').onclick=()=>document.getElementById('count').textContent++;}
document.getElementById('render').onclick=render;render();</script></body></html>'''
    state["html"] = apply_color_rules(source, [
        {"selector": "#dot", "property": "fill", "value": "#DC2626"},
        {"selector": "#dot", "property": "stroke", "value": "#16A34A"},
    ])
    state["standalone"] = True
    page = browser.new_page()
    try:
        page.goto(url)
        expect(page.locator("#dot")).to_have_css("fill", "rgb(220, 38, 38)")
        assert page.locator("#dot").evaluate("e=>getComputedStyle(e).stroke") == "rgb(22, 163, 74)"
        assert page.locator("#other").evaluate("e=>getComputedStyle(e).fill") == "rgb(0, 0, 255)"
        page.locator("#dot").click()
        assert page.locator("#count").inner_text() == "1"
        page.locator("#render").click()
        expect(page.locator("#dot")).to_have_css("fill", "rgb(220, 38, 38)")
        page.locator("#dot").click()
        assert page.locator("#count").inner_text() == "2"
        assert page.locator("#other").evaluate("e=>getComputedStyle(e).stroke") == "rgb(255, 165, 0)"
        assert state["requests"] == 1
    finally:
        page.close()


def test_local_text_preview_keeps_icons_handlers_spacing_and_color_proposals(browser, preview_host):
    from playwright.sync_api import expect
    url, state = preview_host
    channel = "d" * 32
    state["editor_channel"] = channel
    state["html"] = '''<!doctype html><html><body>
<button id="a"><svg id="icon" width="24" height="24"><circle cx="12" cy="12" r="8" fill="blue"/></svg> Save </button>
<button id="b">Other</button><p id="formatted">One <strong>bold</strong> two</p><output id="count">0</output><output id="icons">0</output>
<script>document.getElementById('a').addEventListener('click',()=>document.getElementById('count').textContent++);
document.getElementById('icon').addEventListener('click',()=>document.getElementById('icons').textContent++);</script></body></html>'''
    page = browser.new_page()
    try:
        page.goto(url)
        controls = page.frame_locator("#preview")
        design = controls.frame_locator('iframe[title="Mockup design"]')

        def send(packet):
            page.locator("#preview").evaluate("(frame, packet) => frame.contentWindow.postMessage(packet, '*')", {"channel": channel, **packet})

        design.locator("#a").click(position={"x": 45, "y": 12})
        expect(design.locator("#count")).to_have_text("1")
        send({"type": "mockup-select-mode", "enabled": True})
        expect(controls.get_by_role("button", name="Select parent", exact=True)).to_be_enabled()
        design.locator("#a").click(position={"x": 45, "y": 12})
        page.wait_for_function("() => window.selections.length === 1")
        assert page.evaluate("window.selections[0].textNodes") == [{"index": 1, "text": "Save"}]
        send({"type": "mockup-color-preview", "changes": [{"selector": "#a", "property": "color", "value": "#16A34A"}]})
        replacement = 'Continua <img src=x onerror=alert(1)> 🚀'
        send({"type": "mockup-text-preview", "changes": [
            {"selector": "#a", "index": 1, "value": replacement},
            {"selector": "#formatted", "index": 2, "value": "end"},
        ]})
        expect(design.locator("#a")).to_have_text(replacement)
        expect(design.locator("#a")).to_have_css("color", "rgb(22, 163, 74)")
        assert design.locator("#a img").count() == 0
        assert design.locator("#icon circle").count() == 1
        assert design.locator("#formatted").text_content() == "One bold end"
        assert design.locator("#formatted strong").inner_text() == "bold"
        assert design.locator("#b").inner_text() == "Other"
        expect(design.locator("#count")).to_have_text("1")
        send({"type": "mockup-select-mode", "enabled": False})
        expect(controls.get_by_role("button", name="Select parent", exact=True)).to_be_disabled()
        design.locator("#icon").click()
        expect(design.locator("#count")).to_have_text("2")
        expect(design.locator("#icons")).to_have_text("1")
        send({"type": "mockup-text-preview", "changes": []})
        expect(design.locator("#a")).to_have_text("Save")
        assert design.locator("#formatted").text_content() == "One bold two"
        expect(design.locator("#a")).to_have_css("color", "rgb(22, 163, 74)")
        expect(design.locator("#count")).to_have_text("2")
        assert state["requests"] == 1
    finally:
        page.close()


def test_accepted_text_export_survives_dynamic_rendering_with_working_svg_and_colors(browser, preview_host):
    from playwright.sync_api import expect
    url, state = preview_host
    source = '''<!doctype html><html><body><div id="buttons"></div><button id="render">Render again</button>
<svg width="200" height="50"><text id="label" x="10" y="25">North</text></svg><p id="other">Keep me</p><output id="count">0</output>
<script>function render(){document.getElementById('buttons').innerHTML='<button id="a"><svg width="24" height="24"><circle cx="12" cy="12" r="8"/></svg> Save </button>';
document.getElementById('a').onclick=()=>document.getElementById('count').textContent++;}
document.getElementById('render').onclick=render;render();</script></body></html>'''
    colored = apply_color_rules(source, [{"selector": "#a", "property": "background-color", "value": "#16A34A"}])
    state["html"] = apply_text_rules(colored, [
        {"selector": "#a", "index": 1, "value": "Continua 🚀"},
        {"selector": "#label", "index": 0, "value": "South"},
    ])
    state["standalone"] = True
    page = browser.new_page()
    try:
        page.goto(url)
        expect(page.locator("#a")).to_have_text("Continua 🚀")
        expect(page.locator("#label")).to_have_text("South")
        expect(page.locator("#a")).to_have_css("background-color", "rgb(22, 163, 74)")
        page.locator("#a").click()
        expect(page.locator("#count")).to_have_text("1")
        page.locator("#render").click()
        expect(page.locator("#a")).to_have_text("Continua 🚀")
        assert page.locator("#a svg circle").count() == 1
        page.locator("#a").click()
        expect(page.locator("#count")).to_have_text("2")
        assert page.locator("#other").inner_text() == "Keep me"
        assert state["requests"] == 1
    finally:
        page.close()
