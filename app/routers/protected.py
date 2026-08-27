"""The locked door, with a guard on it.

Stage 2 checked that the caller presented something shaped like a token. This
stage asks Supabase whether it is a real one.

The verification is a round trip, not a local decode. That matters: a JWT can be
checked offline against the project's signing key, which is faster, but offline
checking only proves the token was issued and has not expired yet. Asking
Supabase also proves the session behind it still exists -- so a token belonging to
a session that was logged out is refused here, even though it has not expired.

The check still lives inside the route handler. Stage 4 lifts it out, because
copying it into the second protected route is how the two of them start to differ.
"""

from datetime import datetime

from fastapi import APIRouter, Header, status
from supabase import AuthApiError, AuthError

from app.errors import ApiError
from app.schemas import ErrorResponse, ProfileResponse
from app.supabase_client import supabase

router = APIRouter(
    prefix="/protected",
    tags=["protected"],
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Token missing, malformed, expired, or rejected by Supabase.",
        }
    },
)


def _extract_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise ApiError(401, "Access token required")

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise ApiError(401, "Access token required")

    return token.strip()


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


@router.get(
    "/profile",
    status_code=status.HTTP_200_OK,
    response_model=ProfileResponse,
    summary="The signed-in user's own profile",
)
def profile(authorization: str | None = Header(default=None)) -> ProfileResponse:
    token = _extract_bearer_token(authorization)

    try:
        response = supabase.auth.get_user(token)
    except AuthApiError as exc:
        raise ApiError(401, "Invalid or expired token") from exc
    except AuthError as exc:
        raise ApiError(401, "Invalid or expired token") from exc

    if response is None or response.user is None:
        raise ApiError(401, "Invalid or expired token")

    # A chosen handful of fields, not the whole Supabase user record. The full
    # record carries identities and provider metadata the account's own owner has
    # no need for; listing fields explicitly also means a future Supabase release
    # cannot quietly widen this response.
    user = response.user
    return ProfileResponse(
        id=user.id,
        email=user.email,
        role=user.role,
        created_at=_iso(user.created_at),
        last_sign_in_at=_iso(user.last_sign_in_at),
    )
