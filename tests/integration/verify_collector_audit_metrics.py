"""Exercise collector, provenance/audit export and metric aggregation offline."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from prefetchguard_audit import AuditRecord, export_jsonl, verify_jsonl
from prefetchguard_collector import Principal, SQLiteEventStore, create_app
from prefetchguard_metrics import aggregate_metrics

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "benchmarks/fixtures/erp/ci.jsonl"


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSONL at {path}:{line_number}") from exc
        if not isinstance(value, dict):
            raise ValueError(f"JSONL row must be an object at {path}:{line_number}")
        rows.append(value)
    return rows


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n"
    path.write_text(rendered, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--langchain-records",
        type=Path,
        default=Path("/tmp/prefetchguard-synthetic-erp-langchain-records.jsonl"),
    )
    parser.add_argument(
        "--mcp-records",
        type=Path,
        default=Path("/tmp/prefetchguard-synthetic-erp-mcp-records.jsonl"),
    )
    parser.add_argument(
        "--provenance",
        type=Path,
        default=Path("/tmp/prefetchguard-synthetic-erp-provenance.jsonl"),
    )
    parser.add_argument(
        "--collector-output",
        type=Path,
        default=Path("/tmp/prefetchguard-synthetic-erp-collector-events.json"),
    )
    parser.add_argument(
        "--metrics-output",
        type=Path,
        default=Path("/tmp/prefetchguard-synthetic-erp-metrics.json"),
    )
    parser.add_argument(
        "--audit-jsonl",
        type=Path,
        default=Path("/tmp/prefetchguard-synthetic-erp-audit.jsonl"),
    )
    parser.add_argument(
        "--audit-manifest",
        type=Path,
        default=Path("/tmp/prefetchguard-synthetic-erp-audit-manifest.json"),
    )
    args = parser.parse_args()

    langchain_records = read_jsonl(args.langchain_records)
    mcp_records = read_jsonl(args.mcp_records)
    provenance_bundles = read_jsonl(args.provenance)
    fixture_rows = [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()]
    expected = {row["expected"]["decisionId"]: row["expected"] for row in fixture_rows}
    if len(langchain_records) != len(expected) or len(mcp_records) != len(expected):
        raise AssertionError("both adapters must emit one record for every synthetic ERP row")
    if len(provenance_bundles) != len(expected):
        raise AssertionError("each Python adapter decision must have a validated provenance bundle")

    events = []
    for prefix, records in (("langchain", langchain_records), ("mcp", mcp_records)):
        for record in records:
            events.append(
                {
                    "eventId": f"{prefix}-{record['decisionId']}",
                    "decisionRecord": record,
                }
            )

    store = SQLiteEventStore(":memory:")
    app = create_app(
        store,
        auth_hook=lambda request: (
            Principal(
                principal_id="synthetic-integration",
                tenant_id="synthetic-integration",
                permissions=frozenset({"events:ingest", "events:read"}),
            )
            if request.headers.get("authorization") == "Bearer synthetic-token"
            else None
        ),
    )
    try:
        with TestClient(app) as client:
            if client.get("/readyz").status_code != 200:
                raise AssertionError("collector must be ready before ingestion")
            ingested = client.post(
                "/v1/events:batch",
                headers={"Authorization": "Bearer synthetic-token"},
                json={"schemaVersion": "1.0.0", "events": events},
            )
            if ingested.status_code != 200:
                raise AssertionError(
                    f"collector rejected synthetic adapter records: {ingested.text}"
                )
            accepted = ingested.json()["accepted"]
            if len(accepted) != len(events) or ingested.json()["rejected"]:
                raise AssertionError("collector did not accept every adapter decision record")
            queried = client.get(
                "/v1/events?limit=100",
                headers={"Authorization": "Bearer synthetic-token"},
            )
            if queried.status_code != 200 or queried.json()["total"] != len(events):
                raise AssertionError("collector query did not return every ingested record")
            collector_result = queried.json()

        audit_records = [
            AuditRecord("decision", event["eventId"], event["decisionRecord"]) for event in events
        ] + [AuditRecord("provenance", bundle["bundleId"], bundle) for bundle in provenance_bundles]
        audit_jsonl, audit_manifest = export_jsonl(audit_records)
        verification = verify_jsonl(audit_jsonl, audit_manifest)
        if not verification["valid"] or verification["entryCount"] != len(audit_records):
            raise AssertionError(f"tamper-evident audit export failed verification: {verification}")
        args.audit_jsonl.parent.mkdir(parents=True, exist_ok=True)
        args.audit_jsonl.write_text(audit_jsonl, encoding="utf-8")
        write_json(args.audit_manifest, audit_manifest)

        metric_events = [
            {
                "decisionRecord": record,
                "groundTruthPrefetchUseful": expected[record["decisionId"]][
                    "groundTruthPrefetchUseful"
                ],
            }
            for record in langchain_records
        ]
        metrics = aggregate_metrics(metric_events)
        if metrics["decisionCount"] != len(langchain_records):
            raise AssertionError("metrics aggregator lost or double-counted LangChain decisions")
        if metrics["groundTruth"]["sampleCount"] != len(langchain_records):
            raise AssertionError("synthetic ground-truth denominator is incomplete")
        if metrics["latencyMs"]["sampleCount"] == 0:
            raise AssertionError("adapter outcomes should provide measured latency samples")
        if any(item.get("measuredAmount") is not None for item in metrics["costComparison"]):
            raise AssertionError("missing measured-cost sidecars must remain unavailable")

        serialized = json.dumps(
            {"collector": collector_result, "audit": audit_jsonl}, sort_keys=True
        )
        for row in fixture_rows:
            entity_id = row["entity"]["id"]
            if entity_id in serialized:
                raise AssertionError("synthetic entity ID leaked into collector or audit metadata")
        if "businessUnit" in serialized or "regionCode" in serialized:
            raise AssertionError(
                "synthetic entity attributes leaked into collector or audit metadata"
            )

        write_json(args.collector_output, collector_result)
        write_json(args.metrics_output, metrics)
        print(
            json.dumps(
                {
                    "collectorEvents": len(collector_result["items"]),
                    "auditEntries": verification["entryCount"],
                    "metricDecisions": metrics["decisionCount"],
                    "auditValid": verification["valid"],
                    "privacySafe": True,
                },
                sort_keys=True,
            )
        )
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
