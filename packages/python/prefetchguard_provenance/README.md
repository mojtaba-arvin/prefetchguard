# PrefetchGuard Provenance

Metadata-only provenance bundle construction, validation, deterministic JSON export and an adapter for the shared Python core decision record.

## Install and test

```sh
python -m pip install -e packages/python/prefetchguard_core
python -m pip install -e .
python -m unittest discover -s tests -v
```

## API

For a complete explicit graph, use `create_bundle`. To adapt the core SDK record directly:

```python
from prefetchguard_provenance import create_decision_bundle, export_json

bundle = create_decision_bundle(
    decision_record,
    evaluation_started_at="2026-01-15T10:00:00Z",
    evaluation_ended_at="2026-01-15T10:00:01Z",
    adapter_started_at="2026-01-15T10:00:01Z",
    adapter_ended_at="2026-01-15T10:00:03Z",
)
encoded = export_json(bundle)
```

Evaluation and adapter timestamps are explicit because the core decision record intentionally does not invent activity durations. An allow decision without an adapter is marked partial; an action without an observed outcome is marked `awaiting_outcome`; a denial can be complete without adapter execution.

The validator checks bundle shape, globally unique node IDs, typed relation endpoints, dangling references, duplicate relations, decision-to-policy-evaluation links, candidate/policy usage, agent association, adapter execution, outcome observation, RFC 3339 timestamps and completeness claims.

Resource references must be explicitly redacted and typed. Attributes are allow-listed; raw prompts, documents, embeddings, credentials, tool arguments and customer payloads are not part of this contract. The library performs no filesystem, network or telemetry operations.
