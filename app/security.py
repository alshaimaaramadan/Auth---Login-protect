"""The guard on the door.

Stage 3 of the brief verifies the token inside the route handler. Stage 4 asks
for that logic to be pulled out and reused, because repeating it in every
protected route is how one route eventually gets it subtly wrong. In FastAPI the
reusable unit is a dependency, so that is what this is: `Depends(get_current_user)`
on a route means the handler body does not run until a real user is behind the
request, and the handler receives that user as an argument.

Declaring the dependency also has a second effect, which Stage 5 needs: FastAPI
sees the `HTTPBearer` scheme in the dependency graph and puts the padlock next to
exactly those routes in Swagger UI. The lock icons in /docs are not a separate
piece of configuration that can fall out of step with the code — they are the
code.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from supabase import AuthApiError, AuthError, AuthRetryableError
from supabase_auth.types import User

from app.errors import ApiError
from app.schemas import ErrorResponse
from app.supabase_client import supabase

log = logging.getLogger(__name__)

# auto_error=False is the important part.
#
# Left at its default, HTTPBearer raises on a missing header by itself — but it
# raises 403, not the 401 the brief requires, with a `{"detail": ...}` body
# instead of `{"error": ...}`. Turning it off means a missing or malformed header
# arrives here as None and we answer it ourselves, exactly as specified.
bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="BearerAuth",
    description=(
        "Paste the `access_token` from POST /auth/login. Swagger adds the "
        "`Bearer ` prefix for you — do not type it yourself."
    ),
)

# Attached to every protected route so Swagger documents the failure, not just
# the success.
UNAUTHORIZED: dict[int | str, dict[str, object]] = {
    401: {
        "model": ErrorResponse,
        "description": "Token missing, malformed, expired, or rejected by Supabase.",
    }
}


@dataclass(frozen=True)
class CurrentUser:
    """A verified caller.

    The raw token is carried alongside the user because logout needs it: signing
    someone out means telling Supabase to revoke *that session*, and the session
    is identified by the token they presented.
    """

    user: User
    token: str


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> CurrentUser:
    """Verify the bearer token with Supabase, or refuse the request.

    Two different 401s, deliberately kept apart, because they mean different
    things to whoever is debugging:

      "Access token required"    you sent no usable Authorization header
      "Invalid or expired token" you sent one, and Supabase would not accept it
    """
    # None here covers all three ways the header can be unusable: absent, using
    # some other scheme (`Authorization: Basic ...`), or `Bearer` with nothing
    # after it. Starlette has already split the scheme from the value, so the
    # "Bearer " prefix is never parsed by hand.
    if credentials is None:
        raise ApiError(401, "Access token required")

    token = credentials.credentials.strip()
    if not token:
        raise ApiError(401, "Access token required")

    try:
        # The verification itself. This is not a local decode: it asks Supabase,
        # which checks the signature, the expiry, *and* whether the session still
        # exists — so a token belonging to a logged-out session is rejected here
        # even though it has not expired yet.
        response = supabase.auth.get_user(token)
    except (AuthRetryableError, httpx.HTTPError) as exc:
        # Supabase unreachable. Answering 401 would tell the caller their
        # perfectly good token is bad, and they would go and log in again for
        # nothing. This is our problem, not theirs.
        #
        # httpx.HTTPError is listed alongside the SDK's own retryable error
        # because the SDK does not, in fact, wrap transport failures: a refused
        # connection or a DNS miss comes straight out of httpx. Catching only
        # AuthRetryableError leaves an unreachable project surfacing as a 500
        # with a stack trace, which was exactly the behaviour before this line.
        log.error("Supabase unreachable while verifying a token: %s", exc)
        raise ApiError(503, "Authentication service unavailable") from exc
    except AuthApiError as exc:
        log.warning("Token rejected by Supabase (status %s): %s", exc.status, exc.message)
        raise ApiError(401, "Invalid or expired token") from exc
    except AuthError as exc:
        # Anything else the auth client raises — a session it expected to find,
        # a response it could not parse. Still a token we cannot trust.
        log.warning("Token could not be verified: %s", exc)
        raise ApiError(401, "Invalid or expired token") from exc

    if response is None or response.user is None:
        raise ApiError(401, "Invalid or expired token")

    return CurrentUser(user=response.user, token=token)
