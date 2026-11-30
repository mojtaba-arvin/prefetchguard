# PrefetchGuard Policy Evaluator

Deterministic, side-effect-free evaluation of versioned PrefetchGuard policy documents.

## Install and test

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

The package requires Python 3.10+ and PyYAML for safe YAML parsing. JSON parsing uses the standard library.

## API

```python
from prefetchguard_policy import EvaluationContext, evaluate_policy, parse_policy

policy = parse_policy(policy_yaml_text)
decision = evaluate_policy(
    policy,
    EvaluationContext(
        confidence=0.93,
        resource_category="public_catalog",
        data_saver_mode=False,
    ),
)
print(decision.to_dict())
```

The evaluator validates the bounded 1.0.0 policy contract, applies the global deny list before ascending-priority first-match rules, and returns a stable reason code, matched rule ID, policy version, and SHA-256 digest. Missing facts for configured predicates do not match; they are never coerced to zero, false, fresh, or within budget.

Policy hashes use canonical normalized JSON, so equivalent YAML and JSON documents produce the same digest. The evaluator does not read files, access the network, inspect environment variables, execute expressions, or load plugins. Callers parse and supply policy text and runtime facts explicitly.

