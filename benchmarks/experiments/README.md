# Comparative Prefetch Evaluation

This harness performs a paired replay of the same synthetic ERP workload through three arms:

1. **No prefetch:** no speculative work is attempted.
2. **Ungoverned prefetch:** every generated candidate is attempted.
3. **Governed prefetch:** the canonical PrefetchGuard policy evaluator is executed and only `allow` decisions attempt prefetch.

All arms see the same records and ground truth. Stable cohort labels are derived from SHA-256(seed, decision ID); they are reproducible and are not random live-user assignments.

## Run

```sh
python -m pip install -e packages/python/prefetchguard_policy
python benchmarks/fixtures/erp/generate.py --count 900 --seed 42 --output /tmp/erp-workload.jsonl
python benchmarks/experiments/run_experiment.py \
  --workload /tmp/erp-workload.jsonl \
  --output ./experiment-report.json \
  --seed 42 \
  --warmup-iterations 20
```

The runner writes a machine-readable JSON report conforming to `experiment-report.schema.json`. It includes workload SHA-256, source commit, runtime/platform, sample counts, deterministic cohorts, per-arm precision/recall, unused-prefetch and outcome-observed rates, policy blocks, estimated costs, measured local processing latency P50/P95/P99/mean, throughput and exclusions. Raw workload inputs are retained separately; the report hashes the exact canonicalized records used.

## Immutable evidence bundle

For a self-contained result bundle, pass a new/empty output directory and the exact source commit:

```sh
python benchmarks/experiments/run_experiment.py \
  --workload /tmp/erp-workload.jsonl \
  --output ./experiment-report.json \
  --seed 42 \
  --warmup-iterations 20 \
  --source-commit "$(git rev-parse HEAD)" \
  --bundle-dir ./evidence/experiment-$(git rev-parse --short HEAD)
```

The bundle preserves per-arm warm-up and measured observations, the exact workload, configuration, installed dependency snapshot, analysis script, source/environment metadata and a machine-readable statistical summary. The bundle directory must be new or empty; existing evidence is never overwritten. The summary analysis is replayable without rerunning the experiment:

```sh
cd ./evidence/experiment-<commit>
python analysis/analyze_observations.py --raw raw-observations.jsonl --config configuration.json --output summary.recomputed.json
cd -
python benchmarks/validation/validate_result_bundle.py --root ./evidence/experiment-<commit>
```

The validator checks artifact hashes and sample accounting. The analysis command derives P50/P95/P99, mean, population variance, throughput and resource-use summaries from the retained observations; it does not rerun policy evaluation.

## Definitions and missing data

- Precision = useful attempted prefetches / attempted prefetches.
- Recall = useful attempted prefetches / all useful candidates in the workload.
- Unused-prefetch rate = attempted prefetches whose fixture outcome is `unused` / attempted prefetches.
- Outcome-observed rate = attempted prefetches with a non-null fixture outcome / attempted prefetches.
- Wasted prefetches = attempted prefetches minus useful attempted prefetches.
- A zero denominator is `null`, not zero.
- Missing outcomes remain visible in the outcome-observed denominator; they are not silently dropped.
- No outlier exclusion is applied; `outliersExcluded` is always zero in this version.

## Evidence boundaries

The harness is an offline, deterministic synthetic paired replay, not a randomized live deployment or causal experiment. It does not execute a retriever, vector database, ERP system, model, or network request.

Latency measures the local Python branch/evaluator processing path only. It excludes retrieval, network, storage, model inference, queueing and end-user request latency. The no-prefetch and ungoverned arms are intentionally very small code paths, so their timings are harness baselines rather than production service latency.

Resource totals are estimates supplied by synthetic fixture records. They are not measured CPU, memory, network or token consumption. The report keeps those estimates distinct from measured local processing latency.

Synthetic workload outcomes are deterministic fixtures, not production observations. The results can validate calculations, policy behavior and experiment reproducibility, but do not prove that governance improves production latency, cost or retrieval quality. Large-scale and real-system experiments require a separately reviewed protocol and actual instrumentation.

## CI

CI runs a small correctness suite against the committed synthetic fixture and validates the report schema. It does not run large performance experiments or assert the product's aspirational throughput/overhead targets.
