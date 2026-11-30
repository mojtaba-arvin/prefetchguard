# PrefetchGuard external RAG/MCP pilot report

> **Status:** Template only. Replace every bracketed field with observed evidence. Do not publish this template as a completed pilot report.

## 1. Pilot identity

- Application: [name and URL]
- Independent operator / organization: [name]
- Operational contact and authorization reference: [record; do not include personal contact secrets]
- Application repository and exact commit: [URL and SHA]
- PrefetchGuard release, exact commit, package and adapter versions: [values]
- Environment / topology / runtime versions: [values]
- Data classification and authorization: [synthetic or explicitly approved non-sensitive data]
- Rollback owner and procedure: [details]

## 2. Protocol frozen before execution

- Protocol version and checksum: [values]
- Question and hypotheses: [values]
- Workload source/version/hash and request mix: [values]
- Primary/secondary metrics, units and denominators: [values]
- Warm-up, repetitions, duration, concurrency and stopping rule: [values]
- Run ordering / randomization: [values]
- Inclusion, exclusion, timeout, retry and missing-data rules: [values]
- Policy version/hash and candidate-generation source: [values]

## 3. Environment and execution

| Mode | Run IDs | Command/config hash | Start/end (UTC) | Samples / failures / missing |
|---|---|---|---|---|
| Prefetch off | [IDs] | [values] | [timestamps] | [counts] |
| Ungoverned prefetch | [IDs] | [values] | [timestamps] | [counts] |
| Governed prefetch | [IDs] | [values] | [timestamps] | [counts] |

- Exact application and PrefetchGuard commits: [values]
- Dependency locks and tool versions: [values]
- Hardware/OS/runtime and resource limits: [values]
- Raw evidence bundle locations and SHA-256 values: [values]

## 4. Results

| Metric | Unit / denominator | Prefetch off | Ungoverned | Governed |
|---|---|---:|---:|---:|
| End-to-end latency P50/P95/P99 | [unit] | [values] | [values] | [values] |
| Retrieval/tool latency P50/P95/P99 | [unit] | [values] | [values] | [values] |
| Throughput | [unit] | [values] | [values] | [values] |
| CPU / memory / network | [unit] | [values] | [values] | [values] |
| Failures / timeouts / cancellations | [count and denominator] | [values] | [values] | [values] |
| Observed resource or retrieval cost | [unit and method] | [values] | [values] | [values] |

Include variance/uncertainty, missing observations, failed runs, outliers, and negative or inconclusive results. Link the exact analysis command and generated report checksum.

## 5. Safety, privacy and rollback

| Check | Evidence reference | Result | Limitation |
|---|---|---|---|
| Deny/defer prevents callback execution | [test/run IDs] | [pass/fail/not run] | [details] |
| Sensitive content absent from all sinks | [scan/evidence IDs] | [pass/fail/not run] | [details] |
| Collector/exporter outage is fail-safe | [run IDs] | [pass/fail/not run] | [details] |
| Timeout/cancellation behavior | [run IDs] | [pass/fail/not run] | [details] |
| Prefetch rollback preserves primary requests | [command/run/operator/time] | [pass/fail/not run] | [details] |

## 6. Interpretation and limitations

- Measured observations: [exact scope]
- Fixture-derived / simulated / estimated / target values: [separate explicitly]
- Confounders and threats to validity: [details]
- Negative and inconclusive findings: [details]
- Unsupported conclusions intentionally not made: [details]

## 7. Reproduction

- Clean-environment prerequisites: [values]
- Exact commands: [commands]
- Expected artifacts and checksums: [values]
- Independent reproduction performed by / date / result: [details]

## 8. Operator sign-off

- Operator confirmation and date: [details]
- Rollback confirmation and date: [details]
- Follow-up issues: [links]
