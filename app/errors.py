"""One error shape for the whole API.

FastAPI's default error body is `{"detail": ...}`. This API promises
`{"error": "..."}` instead — that is the shape the brief specifies and the shape
every example in the README shows — so the handlers below translate everything
that can go wrong into it. Doing it centrally means no route handler ever builds
an error response by hand, and no route can drift into a different shape.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class ApiError(Exception):
    """An error we chose to return, with the status code we chose to return it with.

    Routes raise this instead of returning a response, so the failure path reads
    as a single line at the point the problem is discovered.
    """

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def _body(message: str) -> dict[str, str]:
    return {"error": message}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=_body(exc.message))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # FastAPI answers a malformed body with 422 by default. The brief asks for
        # 400 on missing input, and 400 is the better answer anyway: the client
        # sent a bad request, and 422 is a distinction its error handling almost
        # certainly does not draw. The first problem is reported rather than all
        # of them, because that is what a person reading a curl output can act on.
        detail = exc.errors()[0] if exc.errors() else None
        if detail is None:
            return JSONResponse(status_code=400, content=_body("Invalid request body"))
        # loc looks like ("body", "email"); the leading "body" is noise to the caller.
        field = ".".join(str(part) for part in detail["loc"][1:]) or "body"
        return JSONResponse(
            status_code=400,
            content=_body(f"Invalid request body: {field}: {detail['msg']}"),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        # Covers the errors the framework raises on its own — 404 on an unknown
        # path, 405 on the wrong method — so those come back in the same shape as
        # everything else instead of leaking `{"detail": ...}`.
        message = exc.detail if isinstance(exc.detail, str) else "Request failed"
        return JSONResponse(
            status_code=exc.status_code,
            content=_body(message),
            headers=getattr(exc, "headers", None),
        )
