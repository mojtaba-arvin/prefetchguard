"""Synthetic concurrency checks for the local SQLite collector profile."""

from concurrent.futures import ThreadPoolExecutor
import sqlite3
from pathlib import Path


from prefetchguard_collector.storage import SQLiteEventStore


def decision_record(index: int) -> dict:
    return {
        "occurredAt": f"2026-01-01T00:{index // 60:02d}:{index % 60:02d}Z",
        "policyContext": {"policyId": "concurrency-policy"},
        "decision": {"result": "allow"},
    }


def test_concurrent_writes_preserve_all_distinct_events():
    store = SQLiteEventStore(":memory:")
    try:
        event_ids = [f"concurrent-{index:04d}" for index in range(160)]

        def write(event_id: str) -> bool:
            index = int(event_id.rsplit("-", 1)[1])
            return store.put("tenant-a", event_id, decision_record(index))

        with ThreadPoolExecutor(max_workers=8) as executor:
            inserted = list(executor.map(write, event_ids))

        assert all(inserted)
        items, total = store.query("tenant-a", limit=200, offset=0)
        assert total == len(event_ids)
        assert {item["eventId"] for item in items} == set(event_ids)
    finally:
        store.close()


def test_concurrent_duplicate_writes_commit_exactly_once():
    store = SQLiteEventStore(":memory:")
    try:
        record = decision_record(1)

        with ThreadPoolExecutor(max_workers=16) as executor:
            outcomes = list(
                executor.map(
                    lambda _: store.put("tenant-a", "one-logical-event", record),
                    range(64),
                )
            )

        assert sum(outcomes) == 1
        assert store.query("tenant-a", limit=10, offset=0)[1] == 1
    finally:
        store.close()


def test_concurrent_tenant_writes_do_not_cross_scope():
    store = SQLiteEventStore(":memory:")
    try:
        work = [
            (f"event-{index:03d}", "tenant-a" if index % 2 == 0 else "tenant-b")
            for index in range(100)
        ]

        def write(item: tuple[str, str]) -> bool:
            event_id, tenant_id = item
            index = int(event_id.split("-")[1])
            return store.put(tenant_id, event_id, decision_record(index))

        with ThreadPoolExecutor(max_workers=8) as executor:
            assert all(executor.map(write, work))

        assert store.query("tenant-a", limit=100, offset=0)[1] == 50
        assert store.query("tenant-b", limit=100, offset=0)[1] == 50
        assert store.query("tenant-c", limit=100, offset=0)[1] == 0
    finally:
        store.close()


def _write_from_process(database_path: str, worker_index: int, events_per_worker: int) -> int:
    store = SQLiteEventStore(database_path)
    try:
        inserted = 0
        for offset in range(events_per_worker):
            index = worker_index * events_per_worker + offset
            event_id = f"process-{worker_index:02d}-{offset:04d}"
            if store.put("tenant-process", event_id, decision_record(index)):
                inserted += 1
        return inserted
    finally:
        store.close()


def _write_duplicate_from_process(database_path: str, _: int) -> bool:
    store = SQLiteEventStore(database_path)
    try:
        return store.put(
            "tenant-process",
            "one-cross-process-event",
            decision_record(1),
        )
    finally:
        store.close()


def test_independent_process_writers_preserve_all_distinct_events(tmp_path):
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor

    database_path = str(tmp_path / "cross-process.sqlite3")
    workers = 4
    events_per_worker = 50
    with ProcessPoolExecutor(
        max_workers=workers,
        mp_context=multiprocessing.get_context("spawn"),
    ) as executor:
        inserted = list(
            executor.map(
                _write_from_process,
                [database_path] * workers,
                range(workers),
                [events_per_worker] * workers,
            )
        )

    assert inserted == [events_per_worker] * workers
    store = SQLiteEventStore(database_path)
    try:
        items, total = store.query("tenant-process", limit=workers * events_per_worker, offset=0)
        assert total == workers * events_per_worker
        assert len({item["eventId"] for item in items}) == total
    finally:
        store.close()


def test_independent_process_duplicate_writes_commit_exactly_once(tmp_path):
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor

    database_path = str(tmp_path / "cross-process-duplicate.sqlite3")
    workers = 8
    with ProcessPoolExecutor(
        max_workers=workers,
        mp_context=multiprocessing.get_context("spawn"),
    ) as executor:
        outcomes = list(
            executor.map(
                _write_duplicate_from_process,
                [database_path] * workers,
                range(workers),
            )
        )

    assert sum(outcomes) == 1
    store = SQLiteEventStore(database_path)
    try:
        assert store.query("tenant-process", limit=10, offset=0)[1] == 1
    finally:
        store.close()

def test_read_only_sqlite_connection_does_not_acknowledge_write():
    store = SQLiteEventStore(":memory:")
    try:
        store._connection.execute("PRAGMA query_only = ON")
        try:
            store.put("tenant-read-only", "write-must-fail", decision_record(1))
        except sqlite3.OperationalError:
            pass
        else:
            raise AssertionError("read-only SQLite write was acknowledged")
        assert store.query("tenant-read-only", limit=10, offset=0)[1] == 0
    finally:
        store.close()


def test_full_device_fails_closed_during_sqlite_initialization():
    full_device = Path("/dev/full")
    if not full_device.exists():
        return

    try:
        store = SQLiteEventStore(str(full_device))
    except sqlite3.OperationalError:
        return
    else:
        store.close()
        raise AssertionError("SQLite unexpectedly initialized on /dev/full")

