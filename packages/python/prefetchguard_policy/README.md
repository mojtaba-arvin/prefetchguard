# PrefetchGuard Policy Evaluator

Deterministic, side-effect-free evaluation of versioned PrefetchGuard policy documents.

## Install from PyPI

Install the evaluator and its runtime dependencies:

```sh
python -m pip install prefetchguard-policy
```

The optional `[core]` extra installs the framework-neutral core package for callers using `evaluate_policy_core`:

```sh
python -m pip install "prefetchguard-policy[core]"
```

The evaluator's normal API does not require the core package. The adapter to core types imports it only when invoked.

## Development install and tests

From the repository root:

```sh
python -m pip install -e packages/python/prefetchguard_core
python -m pip install -e packages/python/prefetchguard_policy
python -m unittest discover -s packages/python/prefetchguard_policy/tests -v
```

The package requires Python 3.10+, PyYAML and jsonschema. The canonical policy JSON Schema is embedded in the package and checked for drift against `schemas/policy/policy-document.schema.json` in tests. Evaluation does not read files or access the network.

## API

```python
from prefetchguard_policy import EvaluationContext, evaluate_policy, evaluate_policy_core, parse_policy

policy = parse_policy(policy_yaml_text)
result = evaluate_policy(
    policy,
    EvaluationContext(
        confidence=0.93,
        resource_category="public_catalog",
        data_saver_mode=False,
    ),
)
decision, policy_context = result.to_core_types()
```

The evaluator validates the canonical 1.0.0 policy contract, applies the global deny list before ascending-priority first-match rules, and returns a stable reason code, matched rule ID, policy version, and SHA-256 digest. `evaluate_policy_core` adapts the result to the shared Python core `Decision` and `PolicyContext` types. Install the `[core]` extra to use this adapter.

Missing facts for configured predicates do not match; they are never coerced to zero, false, fresh, or within budget. Policy hashes use canonical normalized JSON, so equivalent YAML and JSON documents produce the same digest.

The evaluator does not read policy files, access the network, inspect environment variables, execute expressions, or load plugins. Callers parse and supply policy text and runtime facts explicitly.

## Microbenchmark

Run:

```sh
python benchmarks/benchmark_evaluator.py --iterations 10000
```

This reports the pure evaluator's operations/second only. It is an isolated microbenchmark, not end-to-end prefetch latency and not a production performance claim.
