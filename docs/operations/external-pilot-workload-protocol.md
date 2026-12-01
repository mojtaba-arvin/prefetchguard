# External pilot workload and measurement protocol

**Status:** Draft for operator review; not an approved or executed experiment.  
**Parent:** [#109](https://github.com/mojtaba-arvin/prefetchguard/issues/109)  
**Work item:** [#132](https://github.com/mojtaba-arvin/prefetchguard/issues/132)

This document operationalizes the existing [external pilot protocol](external-pilot-protocol.md). It must be reviewed and frozen with the independent operator before any measured run. Values marked `TBD` are intentionally not invented.

## 1. Admission gate

Do not provision, instrument, or run against an external instance until [#130](https://github.com/mojtaba-arvin/prefetchguard/issues/130) records affirmative written authorization from an operator who controls that instance. The environment inventory and baseline snapshot belong to [#131](https://github.com/mojtaba-arvin/prefetchguard/issues/131).

Required before protocol freeze:

- Operator-approved non-production environment and rollback owner.
- Exact application revision, PrefetchGuard revision, dependency versions, deployment topology, and configuration fingerprints.
- Synthetic or explicitly approved non-sensitive corpus and prompts.
- Verified pre-execution retrieval/tool boundary. If unavailable, stop; do not claim deny-before-execution.
- A protocol version, workload manifest, policy hash, and checksums committed before execution.

## 2. Three comparison modes

| Mode | Required behavior | Required evidence |
|---|---|---|
| Prefetch off | Speculative prefetch disabled; primary requests unchanged | Configuration proof, primary request observations |
| Ungoverned prefetch | Existing application prefetch path enabled without PrefetchGuard | Same workload observations plus prefetch/cache observations where available |
| Governed prefetch | Same prefetch path governed by a versioned PrefetchGuard policy | Same observations plus decisions, reasons, callback invocation counts |

Keep the application revision, dataset/index, request mix, resource limits, instrumentation, and measurement boundary constant. Any unavoidable difference must be recorded as a protocol deviation. Do not change or retrain the predictor as part of this pilot.

## 3. Workload manifest

Freeze the following fields before running:

| Field | Value |
|---|---|
| Application commit and version | TBD — #131 |
| PrefetchGuard commit and package versions | TBD |
| Corpus source, version, checksum | TBD — synthetic/non-sensitive only |
| Query/request manifest and checksum | TBD |
| Request mix and expected retrieval/tool operations | TBD |
| Concurrency levels | TBD; operator-approved |
| Warm-up requests and duration | TBD |
| Measured repetitions and duration | TBD |
| Cache/index reset or warm-cache policy | TBD |
| Timeout, retry, cancellation policy | TBD |
| Run order / randomization | TBD |
| Stop conditions and safety owner | TBD |

The same immutable workload manifest must be used for all three modes. Record every request/run identifier; do not silently discard failed, timed-out, cancelled, or missing observations.

## 4. Measurement definitions

Capture raw per-request/per-operation observations and derive metrics from those observations:

- **End-to-end latency:** monotonic elapsed time from the defined primary request entry point to its terminal response.
- **Retrieval/tool latency:** elapsed time for the specifically instrumented retrieval/tool operation; report separately from end-to-end latency.
- **P50/P95/P99:** nearest-rank percentiles over the explicitly stated successful/eligible observation population; also report failures and missing observations separately.
- **Throughput:** completed primary requests divided by measured wall-clock interval; state whether failed requests are included.
- **Resource use:** CPU, resident memory, and network I/O with sampling interval and source stated.
- **Failure/missing counts:** timeouts, errors, cancellations, dropped telemetry, missing observations, and excluded samples with explicit denominators.
- **Prefetch utility (if measurable):** candidate count, executed count, cache hit/use, unused/wasted count, and incorrect/stale count. Do not infer unavailable values.

Report sample count, repetitions, warm-up exclusion, variance/uncertainty, units, and calculation code. Never present local evaluator timings as external application measurements.

## 5. Safety test matrix

| Scenario | Expected behavior | Proof |
|---|---|---|
| Explicit deny | Retriever/tool callback is not invoked | Independent callback counter or trace |
| Defer / budget exhausted | No speculative execution | Callback counter and decision record |
| Stale candidate | Rejected/deferred according to frozen policy | Candidate age, policy reason, callback counter |
| Collector unavailable | Primary request remains safe and functional | Fault injection and request outcomes |
| Sensitive payload scan | No prompt/document/embedding/tool payload/secret/PII in telemetry or audit | Automated scan plus targeted review |
| Kill switch / rollback | Prefetch disabled; primary requests continue | Operator command, config diff, request evidence |
| Timeout/cancellation | Recorded accurately; no claim that non-cooperative work was forcibly stopped | Run IDs and terminal outcomes |

Run safety checks in the isolated authorized environment only. The detailed integration and enforcement tasks are tracked by [#133](https://github.com/mojtaba-arvin/prefetchguard/issues/133), [#134](https://github.com/mojtaba-arvin/prefetchguard/issues/134), [#135](https://github.com/mojtaba-arvin/prefetchguard/issues/135), and [#139](https://github.com/mojtaba-arvin/prefetchguard/issues/139).

## 6. Run execution record

Create one record per run with:

- Run ID, mode, UTC start/end, operator, application/PrefetchGuard commits.
- Workload and policy checksums, configuration fingerprint, environment snapshot.
- Warm-up and measured sample counts, concurrency, cache state, run order.
- Command/invocation, raw observation path, checksum, analysis version.
- Failures, missing observations, protocol deviations, safety events, and notes.

Retain raw sanitized observations immutably. Never place secrets or sensitive application payloads in the repository.

## 7. Analysis and reporting

Produce a side-by-side table for all three modes with the same metrics and denominators. Include uncertainty and negative/inconclusive outcomes. Separate observed values from targets, estimates, fixture results, and interpretation.

A single pilot cannot establish general performance, causality, an SLA, certification, or production readiness. The report must describe only the selected application, exact revision, environment, and workload.

## 8. Exit criteria for this work item

- Operator-reviewed protocol and workload manifest are frozen and checksummed.
- Metric definitions, sample populations, failure/missing rules, and safety matrix are explicit.
- All three modes can be executed under comparable conditions without changing the workload.
- Required metadata and raw observation format support independent reproduction.
- Any unresolved TBD is either filled with operator-approved values or explicitly marked not applicable with rationale.

This draft does not authorize outreach, deployment, integration, or experiment execution.