"""Start the server: `python run.py`.

uvicorn could be invoked directly, but then the host and port would have to be
repeated on the command line and would disagree with .env the first time someone
changed one and not the other. This reads them from the same settings object the
application does, so there is exactly one source of truth and exactly one command
to remember.
"""

import uvicorn

from app.config import settings

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        # Off by default: the reloader spawns a second process, which doubles the
        # startup log and confuses anyone reading it for the first time. Use
        # `uvicorn app.main:app --reload` while actively editing.
        reload=False,
    )
