"""ASGI entrypoint for local and production collector deployments."""

from .app import _environment_auth, create_app
from .storage import SQLiteEventStore

app = create_app(
    SQLiteEventStore(),
    auth_hook=_environment_auth,
)
