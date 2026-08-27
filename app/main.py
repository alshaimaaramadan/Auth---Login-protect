"""Application entry point: builds the app, wires the routers, greets Supabase."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.errors import register_error_handlers
from app.routers import auth, protected, public
from app.supabase_client import check_connection

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("app")

DESCRIPTION = """
A small API demonstrating authentication with **Supabase Auth**.

Passwords are never seen, hashed or stored by this service. It forwards
credentials to Supabase, hands back the JWT Supabase issues, and verifies that
JWT again on every protected request.

### Trying the protected routes here

1. `POST /auth/signup` to create an account, then `POST /auth/login`.
2. Copy the `access_token` out of the login response.
3. Press **Authorize** (the padlock, top right), paste the token, **Authorize**.
   Paste the token *only* — Swagger adds the `Bearer ` prefix itself.
4. The padlocked routes now work under **Try it out**.

Routes without a padlock need no token. Routes with one answer `401` without a
valid token, every time.
"""


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Runs once, before the first request is accepted.
    ok, detail = check_connection()
    if ok:
        log.info("Server running and connected to Supabase (%s)", settings.supabase_url)
        log.info("Supabase auth health: %s", detail)
    else:
        # Deliberately a warning, not a crash. The public routes and /docs still
        # work, and a transient network failure at boot should not take the
        # process down — but nobody should be left guessing why login 503s.
        log.warning("Could not reach Supabase at %s -- %s", settings.supabase_url, detail)
        log.warning("Auth routes will fail until this is fixed. Check SUPABASE_URL and SUPABASE_KEY in .env")
    log.info("Swagger UI: http://%s:%d/docs", settings.host, settings.port)
    yield


TAGS = [
    {"name": "auth", "description": "Open gates: create an account, get a token, give it back."},
    {"name": "public", "description": "No token required."},
    {"name": "protected", "description": "A valid bearer token is required. These are the padlocked ones."},
]

app = FastAPI(
    title="Auth - Login & Protect",
    description=DESCRIPTION,
    version="1.0.0",
    openapi_tags=TAGS,
    lifespan=lifespan,
    # Swagger UI at /docs is FastAPI's default; named here so it is obvious that
    # the address in the README is a decision and not a coincidence.
    docs_url="/docs",
    redoc_url="/redoc",
)

register_error_handlers(app)


def _openapi_matching_reality() -> dict:
    """Strip the 422 FastAPI advertises on every route that takes a body.

    FastAPI adds it because that is its own default for a validation failure.
    This app overrides that default — app/errors.py turns validation failures
    into 400 — so leaving the 422 in the spec would document a status code the
    server will never send, and Swagger would show readers a response they can
    never trigger. Documentation that disagrees with the code is worse than no
    documentation, because it is believed.
    """
    if app.openapi_schema:
        return app.openapi_schema
    schema = _generate_openapi()
    for operations in schema.get("paths", {}).values():
        for operation in operations.values():
            if isinstance(operation, dict):
                operation.get("responses", {}).pop("422", None)
    _drop_unreachable_schemas(schema)
    app.openapi_schema = schema
    return schema


def _drop_unreachable_schemas(schema: dict) -> None:
    """Delete component schemas nothing refers to any more.

    Removing the 422 responses above orphaned the two models FastAPI generates to
    describe them, HTTPValidationError and ValidationError. Left in place they
    still show up in Swagger's "Schemas" panel, promising a response shape this
    API cannot produce — the same lie as the 422 itself, one panel further down.

    Reachability is walked rather than hardcoding those two names, so this keeps
    working if a model is later removed from a route and forgotten about.
    """
    schemas = schema.get("components", {}).get("schemas", {})
    if not schemas:
        return

    def refs_within(node: object) -> set[str]:
        found: set[str] = set()
        if isinstance(node, dict):
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
                found.add(ref.rsplit("/", 1)[1])
            for value in node.values():
                found |= refs_within(value)
        elif isinstance(node, list):
            for value in node:
                found |= refs_within(value)
        return found

    reachable = refs_within(schema.get("paths", {}))
    # A reachable schema can name others (a response embedding a sub-model), so
    # follow those too until the set stops growing.
    frontier = set(reachable)
    while frontier:
        name = frontier.pop()
        for nested in refs_within(schemas.get(name, {})):
            if nested not in reachable:
                reachable.add(nested)
                frontier.add(nested)

    for name in set(schemas) - reachable:
        del schemas[name]


_generate_openapi = app.openapi
app.openapi = _openapi_matching_reality

app.include_router(auth.router)
app.include_router(public.router)
app.include_router(protected.router)


@app.get("/", tags=["public"], summary="Service banner")
def root() -> dict[str, str]:
    """Something friendlier than a 404 for anyone who opens the bare host."""
    return {
        "service": "Auth - Login & Protect",
        "docs": "/docs",
        "status": "ok",
    }
