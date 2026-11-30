# Decision and outcome record contract

**Schema:** 1.0.0  
**Issue:** #8  
**Canonical schema:** [decision-record.schema.json](../../schemas/decision/decision-record.schema.json)

## Purpose

This is the language-neutral record emitted for one candidate governance decision. It records the candidate metadata that was evaluated, the exact policy version, the deterministic result, and an optional outcome when one is observed. It does not carry prompt, document, embedding, tool, or customer content.

## Required fields

- `schemaVersion`: exact major/minor/patch contract version.
- `decisionId`: stable opaque identifier; callers may inject IDs for deterministic tests.
- `occurredAt`: RFC 3339 timestamp with timezone; source event time.
- `candidate`: candidate ID, predictor name/version, and a non-sensitive resource category.
- `policyContext`: policy ID, version, and lowercase SHA-256 digest of normalized policy content.
- `decision`: `allow`, `deny`, or `defer`, stable reason code, and matched rule IDs.

Optional fields include `traceId`, `parentDecisionId`, `adapter`, `outcome`, confidence, and estimated costs.

## Semantics

- Confidence is a numeric value from 0 through 1. It is an input score, **not an assertion that the predictor is calibrated**.
- Resource category is a bounded classification label. A raw resource/document identifier is deliberately absent from the default contract.
- Estimated costs are non-negative estimates, not measured consumption. Units are explicit: tokens/token, cpu/cpu_millisecond, memory/byte, network/byte, money/microdollar.
- `decision.result` is the policy decision, not a claim that execution occurred.
- `outcome` is omitted until observed. Supported values are hit, miss, unused, failed, cancelled, and unknown. Never infer a successful outcome from an allow decision.
- `reasonCode` and matched rule IDs are stable machine-readable identifiers; do not place sensitive details in them.
- Unknown top-level and nested fields are rejected in schema 1.0.0. Additive fields require a deliberate schema revision and compatibility tests.
- The policy digest is SHA-256 over the canonical normalized policy representation defined by the policy contract; do not hash arbitrary YAML byte formatting.

## Privacy and security

The record is metadata-only. No raw prompts, document contents, embeddings, customer data, credentials, or tool arguments/results are permitted. Apply the allow-list and redaction controls from [data classification](../../docs/privacy/data-classification.md) before any sink. The schema is not a substitute for privacy filtering.

## Compatibility

Python and TypeScript SDKs consume this exact schema and the same fixtures. Unsupported schema major versions and unsupported safety-critical values fail closed. Schema versioning is independent of package release version.

## Fixtures

- Valid fixtures cover allow, deny, defer, budget exhaustion, and adapter failure.
- Invalid fixtures cover confidence bounds, missing required IDs, unsupported results, and resource/unit mismatch.
- All fixture values are synthetic.
