from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

import pytest


@pytest.fixture
def backend(monkeypatch):
    """A local HTTP fixture exercising the API boundary without AWS calls."""
    state = {
        "requests": [],
        "status": 200,
        "body": json.dumps({
            "format": "html", "title": "Test design", "html": "<h1>Hello</h1>", "model": "sonnet-5.5",
            "usage": {"input_tokens": 1000, "output_tokens": 2000},
            "cost": {"currency": "USD", "is_estimate": True, "input_usd": "0.00220000", "output_usd": "0.02200000", "total_usd": "0.02420000"},
        }).encode(),
    }

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            size = int(self.headers["Content-Length"])
            state["requests"].append((self.path, json.loads(self.rfile.read(size))))
            self.send_response(state["status"])
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(state["body"])

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("UI_MODE", "api")
    monkeypatch.setenv("BACKEND_URL", f"http://127.0.0.1:{server.server_port}")
    try:
        yield state
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


@pytest.fixture(autouse=True)
def demo_default(monkeypatch):
    monkeypatch.setenv("UI_MODE", "demo")
    monkeypatch.setenv("BACKEND_TIMEOUT_SECONDS", "5")
