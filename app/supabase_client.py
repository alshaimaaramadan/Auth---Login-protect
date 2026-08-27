"""The one Supabase client the whole app shares, plus a startup reachability probe."""

from __future__ import annotations

import httpx
from supabase import Client, ClientOptions, create_client

from app.config import settings

# One client for the process, created once at import.
#
# Both options matter on a server and neither is the default:
#
#   persist_session=False   The SDK is written for a browser, where one client
#                           serves one person, so by default sign_in_with_password
#                           stashes that person's session inside the client. Here
#                           a single client serves every caller, and storing one
#                           user's session in it would be a real bug — the next
#                           request would find a stranger's token lying around.
#                           This app never relies on stored state: every call that
#                           needs a token is handed one explicitly.
#
#   auto_refresh_token=False  Otherwise the SDK starts a background thread to keep
#                           that stored session fresh. There is no stored session
#                           to keep fresh, so the thread would be pure overhead.
supabase: Client = create_client(
    settings.supabase_url,
    settings.supabase_key,
    ClientOptions(persist_session=False, auto_refresh_token=False),
)


def check_connection(timeout: float = 5.0) -> tuple[bool, str]:
    """Ask the project's Auth service whether it is alive.

    Creating the client above does not touch the network — a typo in
    SUPABASE_URL would sit silently until the first login. This makes the
    round trip once, at startup, so a misconfigured project is visible
    immediately instead of as a confusing 500 later.

    Returns (ok, detail) rather than raising: a network blip while the server
    boots is not a reason to refuse to start.
    """
    try:
        response = httpx.get(
            f"{settings.supabase_url}/auth/v1/health",
            headers={"apikey": settings.supabase_key},
            timeout=timeout,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        return False, f"HTTP {exc.response.status_code} from {exc.request.url}"
    except httpx.HTTPError as exc:
        return False, f"{type(exc).__name__}: {exc}"
    return True, response.text.strip()
