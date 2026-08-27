"""Environment configuration.

Every secret lives in `.env`, which is gitignored. This module is the only place
that reads it, so no other module has to know that an environment variable
exists — they import `settings` and read an attribute.

Missing or malformed configuration raises at import time. That is deliberate: a
server that boots with no Supabase URL would answer every request with a 500,
which is a much worse way to find out than a one-line error on startup.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

# Loads .env into os.environ if the file exists. Real environment variables win,
# so a value exported in the shell (or set by a hosting platform) overrides the
# file rather than the other way round.
load_dotenv()


class ConfigError(RuntimeError):
    """Raised when the environment does not describe a usable server."""


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ConfigError(
            f"{name} is not set. Copy .env.example to .env and fill in your "
            f"Supabase project details (Project Settings -> API)."
        )
    return value


def _port(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        port = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be a whole number, got {raw!r}.") from exc
    if not 1 <= port <= 65535:
        raise ConfigError(f"{name} must be between 1 and 65535, got {port}.")
    return port


@dataclass(frozen=True)
class Settings:
    supabase_url: str
    supabase_key: str
    host: str
    port: int


def _load() -> Settings:
    url = _required("SUPABASE_URL").rstrip("/")
    if not url.startswith(("http://", "https://")):
        raise ConfigError(
            f"SUPABASE_URL must start with https://, got {url!r}. Copy the "
            f"'Project URL' field from your Supabase dashboard verbatim."
        )
    return Settings(
        supabase_url=url,
        supabase_key=_required("SUPABASE_KEY"),
        host=os.getenv("HOST", "127.0.0.1").strip() or "127.0.0.1",
        port=_port("PORT", 8000),
    )


settings = _load()
