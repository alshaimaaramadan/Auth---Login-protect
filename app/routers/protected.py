"""The locked doors.

Both routes are guarded the same way, by the same dependency, written once in
app/security.py. Adding a third protected route is one line — and, more to the
point, it is impossible to add one that checks the token slightly differently
from the other two.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, status

from app.schemas import DashboardResponse, ProfileResponse
from app.security import UNAUTHORIZED, CurrentUser, get_current_user

router = APIRouter(
    prefix="/protected",
    tags=["protected"],
    responses=UNAUTHORIZED,
)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


@router.get(
    "/profile",
    status_code=status.HTTP_200_OK,
    response_model=ProfileResponse,
    summary="The signed-in user's own profile",
)
def profile(current: CurrentUser = Depends(get_current_user)) -> ProfileResponse:
    """Returns a chosen handful of fields, not the whole Supabase user record.

    The full record carries identities, provider metadata and app_metadata that
    the owner of the account has no need for and no business seeing echoed back.
    Listing the fields explicitly means a future Supabase release cannot quietly
    widen this response.
    """
    user = current.user
    return ProfileResponse(
        id=user.id,
        email=user.email,
        role=user.role,
        created_at=_iso(user.created_at),
        last_sign_in_at=_iso(user.last_sign_in_at),
    )


@router.get(
    "/dashboard",
    status_code=status.HTTP_200_OK,
    response_model=DashboardResponse,
    summary="A second protected route, to prove the guard is reusable",
)
def dashboard(current: CurrentUser = Depends(get_current_user)) -> DashboardResponse:
    return DashboardResponse(
        message=f"Welcome back, {current.user.email}.",
        user_id=current.user.id,
        widgets=["audits", "keywords", "backlinks"],
    )
