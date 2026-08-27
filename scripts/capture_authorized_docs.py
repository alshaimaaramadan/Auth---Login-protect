"""Regenerate docs/swagger-authorized.png.

    python scripts/capture_authorized_docs.py

The companion to capture_docs.py. That one shows the padlocks; this one proves
they open: it drives Swagger UI the way a person would -- press Authorize, paste a
token, run Try it out on /protected/profile -- and screenshots the 200 that comes
back. A picture of a padlock only shows the route is locked. This shows the key
turns.

Side effect worth knowing about: it signs up a throwaway account on your Supabase
project (a timestamped @example.com address) and logs it out again at the end.
The user row stays behind, because deleting one needs the service_role key and
nothing else in this project does. Delete it from the dashboard if it bothers
you -- Authentication -> Users.

Requires requirements-dev.txt, `playwright install chromium`, and a working .env.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "docs" / "swagger-authorized.png"
PASSWORD = "password123"


def _free_port() -> int:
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


def _throwaway_token(base: str) -> tuple[str, str]:
    """Create an account through the API itself and return (email, access_token)."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    email = f"swagger.demo.{stamp}@example.com"

    signup = httpx.post(
        f"{base}/auth/signup", json={"email": email, "password": PASSWORD}, timeout=30
    )
    if signup.status_code != 201:
        raise RuntimeError(f"signup failed: {signup.status_code} {signup.text}")
    if signup.json().get("email_confirmation_required"):
        raise RuntimeError(
            "This project still has 'Confirm email' switched on, so the account "
            "cannot log in. Turn it off under Authentication -> Sign In / Providers "
            "-> Email, then run this again."
        )

    login = httpx.post(
        f"{base}/auth/login", json={"email": email, "password": PASSWORD}, timeout=30
    )
    if login.status_code != 200:
        raise RuntimeError(f"login failed: {login.status_code} {login.text}")
    return email, login.json()["access_token"]


def _authorize(page: Page, token: str) -> None:
    """Press Authorize, paste the token, submit, close the dialog."""
    page.click("button.btn.authorize")
    dialog = page.locator(".modal-ux, .dialog-ux").first
    dialog.wait_for(state="visible", timeout=10_000)
    # The token field is the only text input in the dialog.
    dialog.locator("input[type='text']").first.fill(token)
    dialog.locator("button.modal-btn.auth.authorize").click()
    # The button set swaps to Logout / Close once the token is accepted.
    dialog.locator("button.modal-btn.auth.btn-done").click()
    dialog.wait_for(state="hidden", timeout=10_000)


def _execute_profile(page: Page) -> None:
    """Expand GET /protected/profile, press Try it out, then Execute."""
    block = page.locator("#operations-protected-profile, .opblock").filter(
        has=page.locator("span[data-path='/protected/profile']")
    ).first
    if block.count() == 0:
        block = page.locator(".opblock").filter(has_text="/protected/profile").first

    block.locator(".opblock-summary").click()
    block.locator("button.try-out__btn").click()
    block.locator("button.execute").click()
    # Wait for the live response table to appear under the route.
    block.locator(".live-responses-table").wait_for(state="visible", timeout=20_000)


def _redact_token(page: Page, token: str) -> None:
    """Blank the token out of the rendered page before the shutter clicks.

    Swagger echoes the Authorization header back in its "Curl" box, so a naive
    screenshot puts a real JWT into a file that gets committed to a public repo.
    The session is revoked at the end of this run and the token expires within
    the hour, but publishing credentials is a habit worth not having.

    The replacement is visibly a placeholder rather than a blur, so nobody later
    mistakes it for a token that was somehow safe to publish.
    """
    page.evaluate(
        """([token, replacement]) => {
            const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
            const hits = [];
            while (walker.nextNode()) {
                if (walker.currentNode.nodeValue.includes(token)) hits.push(walker.currentNode);
            }
            for (const node of hits) {
                node.nodeValue = node.nodeValue.split(token).join(replacement);
            }
        }""",
        [token, f"{token[:18]}...<REDACTED>"],
    )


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

    token = None
    try:
        _wait_until_up(base, server)
        email, token = _throwaway_token(base)
        print(f"using throwaway account {email}")
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(
                viewport={"width": 1280, "height": 1200}, device_scale_factor=2
            )
            page.goto(f"{base}/docs", wait_until="networkidle")
            page.wait_for_selector(".opblock", timeout=15_000)

            _authorize(page, token)
            _execute_profile(page)
            page.wait_for_timeout(400)
            _redact_token(page, token)

            page.screenshot(path=str(OUTPUT), full_page=True)
            browser.close()
    finally:
        if token:
            # Tidy up the session, so the screenshot run does not leave a live
            # token behind. The user row itself needs service_role to remove.
            try:
                httpx.post(
                    f"{base}/auth/logout",
                    headers={"Authorization": f"Bearer {token}"},
                    timeout=15,
                )
            except httpx.HTTPError:
                pass
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()

    print(f"wrote {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
