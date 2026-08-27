"""Regenerate docs/swagger-ui.png.

    python scripts/capture_docs.py

Starts the API on a throwaway port, points a headless Chromium at /docs, waits
for Swagger to finish rendering, and writes the screenshot. Nothing here is
needed to run the API — it exists so the picture in the README can be rebuilt on
demand rather than being a one-off nobody can reproduce once the routes change.

Requires requirements-dev.txt and `playwright install chromium`.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "docs" / "swagger-ui.png"


def _free_port() -> int:
    """Borrow a port the OS says is free, so this never collides with a server
    the developer already has running on 8000."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_until_up(base: str, process: subprocess.Popen, timeout: float = 30.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"server exited early with code {process.returncode}")
        try:
            httpx.get(f"{base}/openapi.json", timeout=1.0).raise_for_status()
            return
        except httpx.HTTPError:
            time.sleep(0.25)
    raise TimeoutError(f"server did not answer on {base} within {timeout:.0f}s")


def main() -> int:
    port = _free_port()
    base = f"http://127.0.0.1:{port}"

    env = {**os.environ, "PORT": str(port), "HOST": "127.0.0.1"}
    server = subprocess.Popen(
        [sys.executable, "run.py"],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        _wait_until_up(base, server)
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            # deviceScaleFactor=2 renders at retina density, so the padlock icons
            # and route names stay legible when GitHub scales the image down.
            page = browser.new_page(
                viewport={"width": 1280, "height": 1400}, device_scale_factor=2
            )
            page.goto(f"{base}/docs", wait_until="networkidle")
            # Swagger fetches openapi.json and builds the DOM after load, so
            # waiting on the page is not enough — wait for a route block to exist.
            page.wait_for_selector(".opblock", timeout=15_000)
            page.wait_for_timeout(600)  # let the collapse animations settle
            page.screenshot(path=str(OUTPUT), full_page=True)
            browser.close()
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()

    print(f"wrote {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
