# Data quality and benchmark policy

## Current evidence class

The published 9-row workload is a deterministic synthetic CI fixture. It is suitable for policy
contract and failure-path tests. It is not representative production data, a performance benchmark,
or evidence of real-world prefetch accuracy.

Automated quality gates must cover JSON parsing, JSON Schema conformance, unique entity/candidate/
decision identifiers, exact scenario coverage, synthetic-only flags, scenario-specific decision
and outcome invariants, and a machine-readable distribution report.

A passing fixture validator establishes fixture integrity only. It does not establish statistical
representativeness, fairness, operational value, or model accuracy.

## Empirical benchmark admission

Empirical datasets must be separate from synthetic fixtures. Before publishing one, record:
- collection protocol, sampling window and inclusion/exclusion criteria;
- privacy review, minimization and legal basis;
- ground-truth definition and label adjudication;
- split strategy and leakage checks;
- baselines, metrics, sample sizes, confidence intervals and repeatability;
- environment, hardware, software versions, workload and cost;
- limitations, biases and non-claims.

Never combine synthetic and empirical results into one headline score. Do not label synthetic
expectations as observed outcomes.
