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
    state = {"html": "", "requests": 0}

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
                '<script>document.body.insertAdjacentHTML("beforeend", '
                + json.dumps('<iframe id="preview" srcdoc="' + escape(preview_document(state["html"]), quote=True) + '"></iframe>')
                + ');</script></body></html>'
            ).encode()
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
