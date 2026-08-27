"""The front gate: sign up, log in, log out.

Note what this module never does. It does not hash a password, it does not sign
a token, it does not store a credential. Supabase is the identity provider; this
service's job is to ask it the right question and translate its answer into the
status code the brief specifies. Rolling your own password hashing is the classic
way to ship an authentication bug you will not notice for a year.
"""

from __future__ import annotations

import logging

import httpx
from fastapi import APIRouter, Depends, Response, status
from supabase import AuthApiError, AuthError, AuthRetryableError

from app.errors import ApiError
from app.schemas import Credentials, ErrorResponse, LoginResponse, SignUpResponse
from app.security import UNAUTHORIZED, CurrentUser, get_current_user
from app.supabase_client import supabase

log = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

_BAD_REQUEST = {
    400: {"model": ErrorResponse, "description": "Email or password missing or empty."}
}


def _clean(credentials: Credentials) -> tuple[str, str]:
    """Reject empty input before spending a network round trip on it.

    Pydantic has already rejected a body with the fields missing (the validation
    handler turns that into a 400). What is left to check is a body that has the
    fields but nothing useful in them — `{"email": "", "password": "   "}` — which
    is structurally valid and still not a signup attempt.
    """
    email = credentials.email.strip()
    password = credentials.password
    if not email or not password.strip():
        raise ApiError(400, "Email and password are required")
    return email, password


# The SDK raises AuthRetryableError for some transport problems but lets others
# (a refused connection, an unresolvable host) escape as plain httpx errors, so
# both are caught everywhere Supabase is called. Without the second one, a typo in
# SUPABASE_URL answers every auth request with a 500 and a stack trace.
UNREACHABLE = (AuthRetryableError, httpx.HTTPError)


def _unavailable(exc: Exception) -> ApiError:
    log.error("Supabase unreachable: %s", exc)
    return ApiError(503, "Authentication service unavailable")


@router.post(
    "/signup",
    status_code=status.HTTP_201_CREATED,
    response_model=SignUpResponse,
    summary="Create a new user account",
    responses={
        **_BAD_REQUEST,
        409: {"model": ErrorResponse, "description": "That email is already registered."},
    },
)
def signup(credentials: Credentials) -> SignUpResponse:
    email, password = _clean(credentials)

    try:
        result = supabase.auth.sign_up({"email": email, "password": password})
    except UNREACHABLE as exc:
        raise _unavailable(exc) from exc
    except AuthApiError as exc:
        # Supabase's own rejections: a duplicate email, a password under six
        # characters, an address that is not an address. These are all the
        # caller's mistake, so its message is passed through — it is more useful
        # than anything this layer could invent, and it leaks nothing.
        if exc.code == "user_already_exists":
            raise ApiError(409, "A user with that email already exists") from exc
        if exc.status >= 500:
            raise ApiError(502, "Supabase rejected the signup request") from exc
        raise ApiError(400, exc.message) from exc
    except AuthError as exc:
        raise ApiError(400, str(exc)) from exc

    if result.user is None:
        raise ApiError(502, "Supabase did not return a user")

    # When the project has "Confirm email" switched on, Supabase creates the
    # account but returns no session, and login will fail until the emailed link
    # is clicked. Saying so here saves the next person a puzzling 401.
    return SignUpResponse(
        user=result.user.model_dump(mode="json"),
        email_confirmation_required=result.session is None,
    )


@router.post(
    "/login",
    status_code=status.HTTP_200_OK,
    response_model=LoginResponse,
    summary="Exchange email and password for a JWT",
    responses={
        **_BAD_REQUEST,
        401: {"model": ErrorResponse, "description": "Wrong credentials, or email not confirmed."},
    },
)
def login(credentials: Credentials) -> LoginResponse:
    email, password = _clean(credentials)

    try:
        result = supabase.auth.sign_in_with_password({"email": email, "password": password})
    except UNREACHABLE as exc:
        raise _unavailable(exc) from exc
    except AuthApiError as exc:
        if exc.status >= 500:
            raise ApiError(502, "Supabase rejected the login request") from exc
        # Every client-side failure collapses into one message on purpose. "No
        # such user" and "wrong password" as distinct answers hand an attacker a
        # way to discover which addresses have accounts. The real reason is
        # logged, where the operator can see it and a stranger cannot — which
        # matters most for "Email not confirmed", the one case where the generic
        # message is genuinely misleading to a developer testing their own signup.
        log.warning("Login refused for %s: %s", email, exc.message)
        raise ApiError(401, "Invalid login credentials") from exc
    except AuthError as exc:
        log.warning("Login refused for %s: %s", email, exc)
        raise ApiError(401, "Invalid login credentials") from exc

    session = result.session
    if session is None:
        # Reachable when the account exists but is not yet confirmed.
        log.warning("Login for %s produced no session (unconfirmed email?)", email)
        raise ApiError(401, "Invalid login credentials")

    return LoginResponse(
        access_token=session.access_token,
        refresh_token=session.refresh_token,
        token_type=session.token_type,
        expires_at=session.expires_at,
        user=session.user.model_dump(mode="json"),
    )


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Revoke the caller's session",
    responses=UNAUTHORIZED,
)
def logout(current: CurrentUser = Depends(get_current_user)) -> Response:
    """Protected, and it has to be: the token being revoked is the proof of who
    is asking. The dependency has already verified it by the time this runs.
    """
    try:
        # `admin` names the class, not the privilege. This particular call is
        # user-scoped: it sends the caller's own JWT to Supabase's /logout, and
        # that JWT is what authorises it. No service_role key is involved — the
        # anon key in .env is all this needs.
        supabase.auth.admin.sign_out(current.token)
    except UNREACHABLE as exc:
        raise _unavailable(exc) from exc
    except AuthApiError as exc:
        if exc.status in (401, 403):
            raise ApiError(401, "Invalid or expired token") from exc
        if exc.status >= 500:
            raise ApiError(502, "Supabase rejected the logout request") from exc
        raise ApiError(400, exc.message) from exc

    # 204 means "done, and there is deliberately nothing to say". Returning a
    # body with it would be a protocol violation, so this returns none.
    return Response(status_code=status.HTTP_204_NO_CONTENT)
