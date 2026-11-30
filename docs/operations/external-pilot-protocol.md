# External RAG/MCP pilot protocol

**Status:** Preparation guide; no external pilot is claimed by this document.  
**Issue:** [#109](https://github.com/mojtaba-arvin/prefetchguard/issues/109)

This protocol is for one non-sensitive RAG or MCP application operated independently of the PrefetchGuard project. Synthetic repository fixtures, a locally operated demo, and CI runs do not satisfy that requirement.

## 1. Pilot admission and authorization

Before integration, record:

- Application name, public repository or product URL, exact application commit, owner/operator, and a named operational contact.
- Written authorization from the application operator to instrument the selected non-production environment.
- Architecture, framework/runtime versions, deployment topology, retrieval or MCP transport, and rollback owner.
- Confirmation that the pilot uses synthetic or explicitly approved non-sensitive data. Do not collect customer prompts, documents, embeddings, tool arguments/results, credentials, or personal data.
- The exact PrefetchGuard release/tag and commit, package versions, adapter versions, policy hash, collector/dashboard versions (if used), and configuration.

Reject the pilot if independent operation, authorization, a rollback path, or safe test data cannot be established. Do not substitute a repository fixture or a project-maintained demo and call it an external deployment.

## 2. Freeze the experiment protocol

Before observing outcomes, create a versioned run plan containing:

- Question, hypotheses, primary and secondary outcomes, and known confounders.
- Workload source/version/hash, request mix, concurrency, duration, warm-up, repetitions, stopping rule, and randomization/counterbalancing method.
- Exact definitions and units for end-to-end latency, retrieval/tool latency, throughput, resource use, failures, missing observations, and any cost measure.
- Inclusion/exclusion rules and treatment of timeouts, retries, cancellations, cache hits, and incomplete requests.
- The policy document and hash, candidate-generation source, and the behavior expected for each scenario.

Use the same application revision, workload, infrastructure, and measurement boundary across the three modes. Randomize or counterbalance run order to reduce warm-cache, load, and temporal bias. Retain all runs, including failed and inconclusive runs.

## 3. Compare three modes

Run the following modes against the same approved synthetic/non-sensitive workload:

1. **Prefetch off:** disable speculative prefetch using the application's documented control; primary requests continue normally.
2. **Ungoverned prefetch:** enable the application's existing prefetch path without PrefetchGuard. Use only a bounded, isolated workload where this mode is explicitly authorized and safe.
3. **Governed prefetch:** enable the same prefetch path through the selected PrefetchGuard SDK/adapter and a versioned deterministic policy.

Do not change the predictor, workload, retrieval index, tool behavior, resource limits, or measurement instrumentation between modes unless the change is documented as a protocol amendment. Do not infer predictor quality from PrefetchGuard's governance decisions.

## 4. Required safety and operational demonstrations

Retain test identifiers and machine-readable outcomes for each check:

- A denied or deferred candidate never invokes the retriever/tool callback.
- Allowed, denied, budget-limited, stale, unused, failed, timed-out, and cancelled outcomes are represented accurately where the application supports those scenarios.
- Raw prompts, document contents, embeddings, MCP arguments/results, credentials, and personal data are absent from decision records, telemetry, collector storage, audit exports, and screenshots.
- Collector/exporter outage behavior is fail-safe and does not change primary request correctness; record drops/rejections and recovery behavior.
- Timeouts and cancellation are visible; do not describe a non-cooperative downstream handler as forcibly stopped.
- The operator can disable prefetch and restore the pre-pilot configuration without interrupting or changing primary request behavior.
- Rollback is exercised and its exact command/configuration, operator, timestamp, and result are recorded.

A passing synthetic test is fixture-derived evidence. It is not a substitute for these checks in the selected application.

## 5. Evidence bundle

Keep an immutable bundle per run. Include:

- Application and PrefetchGuard source commits; package and dependency-lock versions.
- Environment metadata (OS, CPU, memory, runtime, deployment shape), UTC timestamps, commands, configuration and policy hashes.
- Workload manifest/hash, mode, run ID, warm-up and measured sample counts, repetitions, failures, retries, exclusions and missing observations.
- Raw machine-readable per-request/per-operation observations and checksums.
- Analysis code/version, reproducible command, derived report, and report checksum.
- P50/P95/P99, throughput, resource use, units, denominators, uncertainty/variance, and negative/inconclusive results where applicable.
- Safety/privacy test evidence and rollback record.

Use the repository's [evidence-integrity rules](../engineering/evidence-integrity.md). Do not hand-edit raw observations or silently discard failed runs. Keep secrets and sensitive application data outside the bundle. If an observation cannot be reproduced from retained raw output, mark it unverified.

## 6. Report and decision

Publish a report using [the pilot report template](external-pilot-report-template.md). State what was measured in this one application and environment, what was fixture-derived or estimated, and what remains unknown. Do not generalize a single pilot into a broad performance, compatibility, security, or compliance claim.

The pilot is complete only when an independently operated application and operator are identified, the authorized deployment and rollback are demonstrated, all evidence is retained and reproducible, and the report includes limitations and negative/inconclusive results. Until then, issue #109 remains open.
