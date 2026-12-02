"""Tests for the dedicated PostgreSQL event-schema migration command."""

import unittest
from unittest.mock import patch

from prefetchguard_collector import migrate_events


class MigrateEventsTests(unittest.TestCase):
    def test_migration_requires_the_dedicated_dsn(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(migrate_events.main(), 2)

    def test_migration_uses_the_migration_role_and_closes_the_store(self):
        instances = []

        class FakePostgresEventStore:
            def __init__(self, conninfo, **kwargs):
                self.conninfo = conninfo
                self.kwargs = kwargs
                self.closed = False
                instances.append(self)

            def close(self):
                self.closed = True

        dsn = "postgresql://migration-role@db.example.test/prefetchguard"
        with (
            patch.dict(
                "os.environ",
                {"PREFETCHGUARD_POSTGRES_MIGRATION_DSN": dsn},
                clear=True,
            ),
            patch(
                "prefetchguard_collector.migrate_events.PostgresEventStore",
                FakePostgresEventStore,
            ),
        ):
            self.assertEqual(migrate_events.main(), 0)

        self.assertEqual(len(instances), 1)
        self.assertEqual(instances[0].conninfo, dsn)
        self.assertEqual(instances[0].kwargs, {"pool_size": 1, "initialize_schema": True})
        self.assertTrue(instances[0].closed)


if __name__ == "__main__":
    unittest.main()
