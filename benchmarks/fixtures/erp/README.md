# Synthetic ERP Workload

Deterministic, entirely synthetic records for PrefetchGuard demonstrations, adapter tests and reproducible research.

## Generate a small CI fixture

```sh
python benchmarks/fixtures/erp/generate.py --count 9 --seed 42
```

The checked-in `ci.jsonl` contains one example of each required scenario and is regenerated with the command above.

## Scale up

The generator streams JSONL to avoid holding the entire dataset in memory:

```sh
python benchmarks/fixtures/erp/generate.py --count 100000 --seed 2026 --output /tmp/erp-workload.jsonl
```

The same seed, count and generator version produce byte-identical output. Each row includes a synthetic ERP entity (procurement, inventory, fulfilment or support), candidate metadata, evaluation context, policy document, expected decision/reason, outcome label and ground-truth usefulness label.

## Scenario coverage

- allow with cache hit
- low-confidence deny
- sensitive-resource deny
- data-saver / token-budget deny
- cache miss
- unused prefetch
- stale candidate
- cancellation
- adapter failure

The workload schema is `workload-record.schema.json`. CI validates every checked-in record against that schema and the canonical policy schema, and tests deterministic generation and larger streamed output.

## Data provenance and license

All rows are generated from this repository's deterministic Python generator. No external dataset, real enterprise system, personal data or customer records are used. Synthetic fixture and generator are covered by the repository's MIT license. The seed and generator version are included in each record so results can be reproduced.
