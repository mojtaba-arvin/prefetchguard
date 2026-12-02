"""One-off PostgreSQL event-store schema migration command.

Run this with a dedicated migration role, never the collector runtime role:

    PREFETCHGUARD_POSTGRES_MIGRATION_DSN=... \
      python -m prefetchguard_collector.migrate_events
"""

from __future__ import annotations

import os
import sys

from .postgres_storage import PostgresEventStore


def main() -> int:
    conninfo = os.environ.get("PREFETCHGUARD_POSTGRES_MIGRATION_DSN", "").strip()
    if not conninfo:
        print(
            "PREFETCHGUARD_POSTGRES_MIGRATION_DSN is required",
            file=sys.stderr,
        )
        return 2
    store = None
    try:
        store = PostgresEventStore(
            conninfo,
            pool_size=1,
            initialize_schema=True,
        )
    finally:
        if store is not None:
            store.close()
    print("PostgreSQL event-store schema version 1 initialized or verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
