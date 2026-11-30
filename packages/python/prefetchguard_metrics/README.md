# PrefetchGuard Metrics

Pure, bounded aggregation of canonical decision records plus optional measured-cost sidecars. No database, collector, dashboard or network service is required.

## Install and test

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

## Input contract

Each event contains:

- `decisionRecord`: canonical decision schema 1.0.0, including candidate estimates and an optional observed outcome.
- `groundTruthPrefetchUseful`: optional boolean label. Missing labels are excluded from precision/recall, never treated as false.
- `actualCosts`: optional list of measured-cost sidecars. Each measurement requires a unique `measurementId`, resource, amount, unit, source and RFC 3339 `observedAt`. These measurements are deliberately separate from the decision-record schema, which has no actual-cost field.

The canonical decision schema is embedded at runtime and tested for exact equality with the repository contract.

## Metric definitions

- **Denial rate** = deny decisions / all unique decisions. Empty denominator returns null.
- **Attempted violations** = deny decisions with one or more matched rule IDs.
- **Cache hit rate** = hit / (hit + miss). Unused, failed, cancelled and unknown outcomes are excluded.
- **Unused-prefetch rate** = unused / (hit + miss + unused).
- **Precision** = true-positive allows / all allows with known ground truth.
- **Recall** = true-positive allows / all ground-truth-positive decisions.
- **Latency p50/p95** use nearest-rank percentiles over observed `latencyMs`; missing latency is excluded.
- **Estimated/measured cost** is aggregated independently by resource and unit. Delta is measured minus estimated; relative error is delta / estimated only when the estimate is positive. Missing estimates or measurements remain null, not zero.

Windows select decisions by `decisionRecord.occurredAt`, start inclusive and end exclusive. Late outcomes and cost measurements can enrich an already in-window decision. Duplicate decision IDs are counted once; a later outcome fills a missing outcome or replaces an older outcome by `observedAt`. Conflicting decision metadata, ground truth, same-time outcomes or measurement IDs are rejected.

## Cost provenance

Each estimated cost record retains decision ID, predictor name/version and decision timestamp. Each measured cost record retains decision ID, measurement ID, source and observed timestamp. Estimated and measured values are never merged into one unlabeled number.

## Bounded memory and grouping

Aggregation streams input and retains at most `max_events` unique decisions (default 100,000), up to 16 estimates and 16 measurements per decision, and at most `max_groups` groups (default 100). Exceeding the event bound raises a validation error. Additional group combinations are counted in `droppedGroupRecords`. Grouping dimensions are allow-listed: decision result, reason code, resource category, policy version and adapter name. No decision IDs or customer attributes are metric dimensions.

This package reports operational aggregates; it does not claim end-to-end performance or causal attribution.
