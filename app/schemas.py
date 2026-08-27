"""Request and response shapes.

These are not decoration. Every model here is what Swagger UI renders as the
example body and the response schema, so the documentation at /docs is generated
from the same declarations the server validates against and cannot drift from
what the code actually does.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Credentials(BaseModel):
    """The body of both POST /auth/signup and POST /auth/login."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {"email": "test@example.com", "password": "password123"}
        }
    )

    email: str = Field(description="The user's email address.")
    password: str = Field(
        description="The user's password. Supabase requires at least 6 characters."
    )


class ErrorResponse(BaseModel):
    """Every failure from this API, without exception, looks like this."""

    model_config = ConfigDict(
        json_schema_extra={"example": {"error": "Invalid or expired token"}}
    )

    error: str


class SignUpResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "user": {
                    "id": "0c9f1a4e-6f1e-4a2e-9f4b-2f1c0d3a5b7e",
                    "email": "test@example.com",
                    "created_at": "2026-08-26T10:00:00Z",
                },
                "email_confirmation_required": False,
            }
        }
    )

    user: dict[str, Any] = Field(description="The user record Supabase created.")
    email_confirmation_required: bool = Field(
        description=(
            "True when the project has 'Confirm email' switched on, which means "
            "Supabase created the account but will refuse to log it in until the "
            "confirmation link is clicked."
        )
    )


class LoginResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "access_token": "eyJhbGciOiJIUzI1NiIs...",
                "refresh_token": "v1.MR3xk2...",
                "token_type": "bearer",
                "expires_at": 1787759228,
                "user": {
                    "id": "0c9f1a4e-6f1e-4a2e-9f4b-2f1c0d3a5b7e",
                    "email": "test@example.com",
                },
            }
        }
    )

    access_token: str = Field(
        description="The JWT. Send it as `Authorization: Bearer <token>`."
    )
    refresh_token: str = Field(
        description=(
            "Long-lived token used to obtain a new access token once this one "
            "expires, without asking the user for their password again."
        )
    )
    token_type: str = Field(description="Always `bearer`.")
    expires_at: int | None = Field(
        description="Unix timestamp at which the access token stops being accepted."
    )
    user: dict[str, Any]


class ProfileResponse(BaseModel):
    """The private data behind GET /protected/profile."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": "0c9f1a4e-6f1e-4a2e-9f4b-2f1c0d3a5b7e",
                "email": "test@example.com",
                "role": "authenticated",
                "created_at": "2026-08-26T10:00:00Z",
                "last_sign_in_at": "2026-08-26T10:05:00Z",
            }
        }
    )

    id: str
    email: str | None
    role: str | None
    created_at: str | None
    last_sign_in_at: str | None


class DashboardResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "message": "Welcome back, test@example.com.",
                "user_id": "0c9f1a4e-6f1e-4a2e-9f4b-2f1c0d3a5b7e",
                "widgets": ["audits", "keywords", "backlinks"],
            }
        }
    )

    message: str
    user_id: str
    widgets: list[str]


class PublicInfoResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {"message": "Welcome stranger! This info is public."}
        }
    )

    message: str
