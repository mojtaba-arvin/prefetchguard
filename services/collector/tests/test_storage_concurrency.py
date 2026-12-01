"""Synthetic concurrency checks for the local SQLite collector profile."""

from concurrent.futures import ThreadPoolExecutor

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
