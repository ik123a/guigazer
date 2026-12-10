"""Verify the shipped dashboard with a synthetic, no-provider browser feed."""
import os
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PNG = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAF"
    "gAI/ScLbtAAAAABJRU5ErkJggg=="
)


class TestFrontendHandler(SimpleHTTPRequestHandler):
    __test__ = False

    def translate_path(self, path):
        if path.startswith("/static/"):
            path = path.removeprefix("/static")
        return super().translate_path(path)


def test_dashboard_connects_and_renders_existing_wire_messages():
    playwright = pytest.importorskip("playwright.sync_api")
    handler = partial(TestFrontendHandler, directory=ROOT / "frontend")
    with (
        ThreadingHTTPServer(("127.0.0.1", 0), handler) as server,
        playwright.sync_playwright() as p,
    ):
        executable = os.environ.get("GUIGAZER_CHROMIUM_EXECUTABLE") or p.chromium.executable_path
        if not Path(executable).is_file():
            pytest.skip("Chromium not installed; run playwright install chromium")
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        origin = f"http://127.0.0.1:{server.server_port}"
        try:
            with p.chromium.launch(executable_path=executable, headless=True) as browser:
                page = browser.new_page()
                page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.add_init_script("""(() => {
                  class FixtureSocket extends EventTarget {
                    static OPEN = 1;
                    constructor(url) {
                      super();
                      this.readyState = FixtureSocket.OPEN;
                      window.fixtureSocket = this;
                      window.fixtureUrl = url;
                      setTimeout(() => this.dispatchEvent(new Event('open')), 0);
                    }
                    send(message) { window.fixtureLastSend = JSON.parse(message); }
                  }
                  window.WebSocket = FixtureSocket;
                  window.fixtureReceive = data => window.fixtureSocket.dispatchEvent(
                    new MessageEvent('message', {data: JSON.stringify(data)}));
                })()""")
                assert page.goto(origin).ok
                playwright.expect(page.locator("#status-text")).to_have_text("Connected")
                assert page.evaluate("window.fixtureUrl") == origin.replace("http:", "ws:") + "/ws"

                page.locator("#task-input").fill("Synthetic UI check")
                page.locator("#start-btn").click()
                assert page.evaluate("window.fixtureLastSend.type") == "start_task"
                page.evaluate("window.fixtureReceive", {
                    "type": "step", "action": "click", "element_id": 7,
                    "reasoning": "Synthetic example & text", "screenshot_b64": PNG,
                })
                playwright.expect(page.locator(".action-element")).to_have_text("Element 7")
                playwright.expect(page.locator(".action-reason")).to_have_text("Synthetic example & text")
                playwright.expect(page.locator("#screenshot-img")).to_have_attribute("src", "data:image/png;base64," + PNG)

                page.evaluate("window.fixtureReceive", {"type": "complete", "completed": False})
                playwright.expect(page.locator("#status-text")).to_have_text("Task stopped")
                playwright.expect(page.locator("#start-btn")).to_be_enabled()
                playwright.expect(page.locator("#audit-btn")).to_be_enabled()

                page.locator("#audit-btn").click()
                assert page.evaluate("window.fixtureLastSend.type") == "run_audit"
                page.evaluate("window.fixtureReceive", {
                    "type": "audit_result", "summary": {},
                    "report_html": "<!doctype html><h1>Sample accessibility report</h1>",
                })
                with page.expect_popup() as popup:
                    page.get_by_role("button", name="Open audit report").click()
                report = popup.value
                playwright.expect(report.locator("iframe")).to_have_attribute("sandbox", "")
                playwright.expect(report.frame_locator("iframe").get_by_role("heading")).to_have_text("Sample accessibility report")
                assert errors == []
        finally:
            server.shutdown()
            thread.join(timeout=5)
