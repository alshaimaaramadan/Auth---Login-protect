"""The locked door -- lock fitted, key not yet inspected.

This stage does one half of the job: decide whether the caller presented
something that looks like a bearer token, and refuse them if not. Whether the
token is *real* is Stage 3's problem.

The header is parsed by hand here on purpose, because it is the part everyone
gets wrong. `Authorization: Bearer <token>` is one string; the scheme and the
token are separated by whitespace, the scheme is case-insensitive per RFC 7235,
and every one of "missing header", "wrong scheme" and "Bearer with nothing after
it" has to end at the same 401. Stage 4 replaces all of this with FastAPI's
HTTPBearer, which has already thought about those cases -- but it is worth seeing
what it is doing for you before handing it the job.
"""

from fastapi import APIRouter, Header, status

from app.errors import ApiError
from app.schemas import ErrorResponse

router = APIRouter(
    prefix="/protected",
    tags=["protected"],
    responses={
        401: {"model": ErrorResponse, "description": "Token missing or malformed."}
    },
)


def _extract_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise ApiError(401, "Access token required")

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise ApiError(401, "Access token required")

    return token.strip()


@router.get(
    "/profile",
    status_code=status.HTTP_200_OK,
    summary="The signed-in user's own profile",
)
def profile(authorization: str | None = Header(default=None)) -> dict[str, str]:
    _extract_bearer_token(authorization)
    # Deliberately not returning anything private yet: at this stage any
    # well-formed string gets in, so there is nothing here worth protecting.
    return {"message": "Token received. Verification arrives in Stage 3."}
