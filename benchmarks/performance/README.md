# Decision-Path Performance Benchmark

Measure local Python policy-evaluator overhead against a no-op baseline across increasing policy rule counts.

## Run

```sh
python -m pip install -e packages/python/prefetchguard_policy
python benchmarks/performance/run_benchmark.py \
  --iterations 10000 \
  --repetitions 5 \
  --warmup-iterations 1000 \
  --complexities 0,1,8,32 \
  --output ./performance-report.json
```

The `complexities` values count additional enabled rules that do not match the fixed in-memory context. Each profile also includes one matching allow rule. The JSON report records total rule count, policy payload bytes, per-arm samples/errors, P50/P95/P99/mean latency, throughput, process CPU time, traced Python peak allocation, variance, environment and source commit.

## Immutable evidence bundle

Capture raw per-profile/per-arm observations and an exact dependency/environment snapshot by supplying a new/empty bundle directory and exact source commit:

```sh
python benchmarks/performance/run_benchmark.py \
  --iterations 10000 \
  --repetitions 5 \
  --warmup-iterations 1000 \
  --complexities 0,1,8,32 \
  --output ./performance-report.json \
  --source-commit "$(git rev-parse HEAD)" \
  --bundle-dir ./evidence/performance-$(git rev-parse --short HEAD)
```

The bundle includes warm-up and measured JSONL observations, the generated synthetic policy workload, run configuration, installed dependency snapshot, exact analysis script and summary statistics. Existing bundle directories are never overwritten.

If a run corrects a previously reported result, create a new bundle directory and pass both `--supersedes-manifest /path/to/previous/manifest.json` and `--correction-reason "specific, auditable reason"`. The builder verifies the previous bundle, records its bundle ID and exact manifest SHA-256, and preserves the original directory unchanged. Recompute the summary from the retained data with the bundled analysis script from inside the bundle, then validate artifact hashes and sample accounting with the repository's result-bundle validator.

## Definitions

- Baseline is a no-op branch returning an allow result; governed is the canonical policy evaluator on a pre-parsed in-memory policy and fixed context.
- Overhead percent = (governed mean per-call latency - baseline mean per-call latency) / baseline mean per-call latency × 100.
- Latency is measured per operation with `perf_counter_ns`; CPU time is measured with `process_time_ns`.
- Variance is population variance across per-call latency samples.
- Peak memory is the traced Python allocation peak for one isolated operation, not process RSS.
- Every repetition and sample is included; errors are counted, not dropped.

## Evidence boundaries

This is a local microbenchmark of Python policy evaluation, not end-to-end request, retrieval, network, storage or model latency. The no-op baseline is intentionally tiny and can approach timer resolution, making percentage overhead unstable. Results depend on hardware, interpreter, process load and measurement instrumentation. Traced Python allocation is not total service memory.

The 5% overhead and 1,000 decisions/second goals are product targets, not CI assertions or demonstrated guarantees. CI runs only a small correctness/smoke profile. Use the same hardware, Python version, load conditions and repetitions when comparing reports; retain the raw report and exact source commit.

## CI

`performance-benchmark-tests.yml` validates the report schema and runs a small benchmark smoke test without external services.
