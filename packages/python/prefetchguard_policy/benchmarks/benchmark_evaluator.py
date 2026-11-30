"""Microbenchmark the pure policy evaluator; this is not end-to-end latency."""

from __future__ import annotations  # noqa: I001

import argparse
import json
import time

from prefetchguard_policy import EvaluationContext, evaluate_policy


POLICY = {
    "schemaVersion": "1.0.0",
    "policyId": "microbenchmark-policy",
    "version": "1",
    "defaultAction": "deny",
    "denyList": ["restricted_record"],
    "rules": [
        {
            "id": "allow-safe",
            "priority": 1,
            "enabled": True,
            "when": {
                "minConfidence": 0.8,
                "resourceCategories": ["public_catalog"],
                "dataSaverMode": False,
                "maxCandidateAgeMs": 60000,
            },
            "then": {"result": "allow", "reasonCode": "safe_candidate"},
        }
    ],
}
CONTEXT = EvaluationContext(
    confidence=0.93,
    resource_category="public_catalog",
    data_saver_mode=False,
    candidate_age_ms=1000,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=10000)
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("iterations must be positive")
    started = time.perf_counter()
    for _ in range(args.iterations):
        evaluate_policy(POLICY, CONTEXT)
    elapsed = time.perf_counter() - started
    print(
        json.dumps(
            {
                "benchmarkType": "policy_evaluator_microbenchmark",
                "endToEnd": False,
                "iterations": args.iterations,
                "elapsedSeconds": elapsed,
                "operationsPerSecond": args.iterations / elapsed if elapsed else None,
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
