"""ASGI entrypoint for local and production collector deployments."""

import os

from .app import _environment_auth, create_app
from .storage import SQLiteEventStore

app = create_app(
    SQLiteEventStore(os.environ.get("PREFETCHGUARD_DB", "prefetchguard-events.sqlite3")),
    auth_hook=_environment_auth,
)
