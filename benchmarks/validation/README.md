# Reproducible Evaluation Evidence Protocol

Protocol version: `1.0.0`.

This directory defines the minimum evidence envelope for a PrefetchGuard benchmark or comparative evaluation. It complements the experiment and performance harnesses; it does not retroactively certify existing reports.

## Required bundle contents

A result bundle is an immutable directory containing `manifest.json` plus the six artifacts named by the manifest:

- `rawObservations`: UTF-8 JSONL with one unique `sampleId` per observation. Each row declares a metric name, `phase` (`warmup` or `measured`), `status` (`success`, `failed`, or `missing`), repetition index and `latencyMs` (null when missing).
- `summary`: machine-readable derived results.
- `configuration`: the complete experiment configuration, including workload and analysis parameters.
- `analysisScript`: the exact script used to derive the summary.
- `dependencyLock`: the exact dependency lock used for the run.
- `workload`: the exact workload or a versioned immutable workload manifest.

Every artifact has a bundle-relative path, byte size and SHA-256 digest. The source section repeats the dependency-lock, workload and configuration hashes and binds the bundle to a 40- or 64-character source commit. The execution section records both the experiment command and the reproducible analysis command, plus start and finish timestamps. Environment metadata records OS, architecture, processor, CPU count, memory when known, and runtime/version.

## Sample accounting rules

- `measuredSamples` must equal `repetitions × samplesPerRepetition`.
- Every repetition must contain exactly `samplesPerRepetition` measured observations.
- Successful, failed and missing observations must sum to all measured observations.
- Warm-up observations and warm-up failures are counted separately.
- Protocol v1 permits no excluded samples. Do not silently drop errors, missing data or outliers; use a future protocol version with explicit, reviewed exclusion semantics if exclusions become necessary.
- A missing observation has `latencyMs: null`. A successful observation must have a finite, non-negative latency.

## Evidence classification and claims

Classify the overall run and each reported metric separately as `measured`, `synthetic_fixture`, `estimated`, `simulated`, `assumed`, or (for metrics only) `target`. For example, local evaluator latency can be measured while resource cost comes from fixture estimates. Targets are not observations. Synthetic fixtures are not production observations. A bundle's classification and limitations must be preserved in every report derived from it.

The deterministic analysis script derives per-metric P50/P95/P99, mean, population variance, throughput and mean resource-use values from the retained raw rows. The summary keeps the original runner report under `details`. The schema and validator prove structural completeness, artifact integrity and per-metric/global sample accounting. They do not prove that a benchmark is unbiased, that hardware is correctly identified, that an analysis script is scientifically sound, or that a performance claim generalizes to production. Review the protocol, workload, baseline, confounders and limitations before interpreting results.

## Validate a bundle

Install the pinned schema validator and run:

```sh
python -m pip install "jsonschema==4.25.1"
python benchmarks/validation/validate_result_bundle.py \
  --root ./result-bundle \
  --manifest manifest.json
```

The `Evaluation Evidence Validation` workflow emits both comparative and repeated performance synthetic bundles on PRs and main pushes, replays each bundled analysis command, validates both bundles, and uploads them as a 30-day CI artifact. These artifacts are fixture-derived/local-run evidence, not production performance claims.\n\nThe validator does not execute the recorded commands or modify bundle files. It validates the schema, rejects unsafe paths and symlinks, verifies all six artifact sizes and hashes, checks source hashes against the corresponding artifacts, parses the summary/configuration JSON, and reconciles every raw observation with the sample-accounting totals.

## Preservation and correction

Store the bundle as a read-only artifact and retain it with the exact source revision and CI run. Never overwrite a previously reported result. A correction creates a new bundle ID and includes `correction.supersedesBundleId`, `correction.supersedesManifestSha256`, and a non-empty `correction.reason` in the new manifest. The bundle builder requires the superseded bundle to validate and records the exact prior manifest hash; it never changes the original bundle. Keep failed and inconclusive runs; do not select only favorable repetitions.
