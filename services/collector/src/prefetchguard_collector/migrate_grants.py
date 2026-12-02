"""One-off PostgreSQL grant-registry schema migration command.

Run this with a dedicated migration role, never the collector runtime role:

    PREFETCHGUARD_GRANTS_POSTGRES_MIGRATION_DSN=... \\
      python -m prefetchguard_collector.migrate_grants
"""

from __future__ import annotations

import os
import sys

from .postgres_grant_registry import PostgresGrantRegistry


def main() -> int:
    conninfo = os.environ.get("PREFETCHGUARD_GRANTS_POSTGRES_MIGRATION_DSN", "").strip()
    if not conninfo:
        print(
            "PREFETCHGUARD_GRANTS_POSTGRES_MIGRATION_DSN is required",
            file=sys.stderr,
        )
        return 2
    registry = None
    try:
        registry = PostgresGrantRegistry(
            conninfo,
            pool_size=1,
            initialize_schema=True,
        )
    finally:
        if registry is not None:
            registry.close()
    print("PostgreSQL grant-registry schema version 1 initialized or verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
