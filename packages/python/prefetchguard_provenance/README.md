# PrefetchGuard Provenance

Metadata-only provenance bundle construction, validation and deterministic JSON export.

## Install and test

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

## API

```python
from prefetchguard_provenance import create_bundle, export_json, parse_bundle

bundle = create_bundle(
    completeness={"state": "partial", "missingElements": ["outcome"]},
    entities=[...],
    activities=[...],
    agents=[...],
    relations=[...],
)
encoded = export_json(bundle)
validated = parse_bundle(encoded)
```

The validator checks schema bounds, globally unique node IDs, relation direction and endpoints, lifecycle links, timestamps and completeness claims. A denied decision can be complete without adapter execution. A known action without an observed outcome is represented as `awaiting_outcome`, never as success.

Resource references must be explicitly redacted and typed. Attributes are allow-listed; raw prompts, documents, embeddings, credentials, tool arguments and customer payloads are not part of this contract. The library performs no filesystem, network or telemetry operations.
