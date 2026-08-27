"""The unlocked door.

Kept in its own module for one reason: it is the control. If /public/info stops
working, the problem is the server. If only the protected routes stop working,
the problem is the token. Being able to tell those apart in one curl is worth a
file of its own.
"""

from fastapi import APIRouter, status

from app.schemas import PublicInfoResponse

router = APIRouter(prefix="/public", tags=["public"])


@router.get(
    "/info",
    status_code=status.HTTP_200_OK,
    response_model=PublicInfoResponse,
    summary="Public information, no token needed",
)
def public_info() -> PublicInfoResponse:
    # No dependency on get_current_user, so no padlock in Swagger and no
    # Authorization header is ever read.
    return PublicInfoResponse(message="Welcome stranger! This info is public.")
