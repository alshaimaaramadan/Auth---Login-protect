"""Application entry point: builds the app and greets Supabase on the way up."""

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


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Runs once, before the first request is accepted.
    ok, detail = check_connection()
    if ok:
        log.info("Server running and connected to Supabase (%s)", settings.supabase_url)
        log.info("Supabase auth health: %s", detail)
    else:
        # Deliberately a warning, not a crash. A transient network failure at boot
        # should not take the process down -- but nobody should be left guessing.
        log.warning("Could not reach Supabase at %s -- %s", settings.supabase_url, detail)
        log.warning("Check SUPABASE_URL and SUPABASE_KEY in .env")
    log.info("Swagger UI: http://%s:%d/docs", settings.host, settings.port)
    yield


app = FastAPI(
    title="Auth - Login & Protect",
    description="Authentication with Supabase Auth. Protected routes verify the token.",
    version="0.4.0",
    lifespan=lifespan,
)


register_error_handlers(app)

app.include_router(auth.router)
app.include_router(public.router)
app.include_router(protected.router)


@app.get("/")
def root() -> dict[str, str]:
    """Proof of life while there is nothing else to call yet."""
    return {"service": "Auth - Login & Protect", "docs": "/docs", "status": "ok"}
