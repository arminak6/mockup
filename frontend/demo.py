"""A fixed example for reviewing the UI without a backend or AWS calls."""

from pathlib import Path

from frontend.api_client import MockupResult


def demo_mockup() -> MockupResult:
    return MockupResult(
        title="Forma — example landing page",
        html=(Path(__file__).parent / "assets" / "demo.html").read_text(encoding="utf-8"),
    )
