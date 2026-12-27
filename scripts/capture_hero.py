"""Writes docs/hero.png from the built home page at twice the screen resolution.

Needs Playwright and an installed Edge or Chrome. Usage: python scripts/capture_hero.py
"""
import functools
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "browser"))

from playwright.sync_api import sync_playwright  # noqa: E402
from smoke import Quiet  # noqa: E402

server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT / "site")))
threading.Thread(target=server.serve_forever, daemon=True).start()
with sync_playwright() as play:
    browser = play.chromium.launch(channel="msedge")
    page = browser.new_page(viewport={"width": 1280, "height": 860}, device_scale_factor=2, color_scheme="dark")
    page.goto(f"http://127.0.0.1:{server.server_port}/index.html", wait_until="networkidle")
    page.screenshot(path=ROOT / "docs" / "hero.png")
    browser.close()
server.shutdown()
