# Policy language and evaluation contract

**Schema:** 1.0.0  
**Issue:** #9  
**Canonical schema:** [policy-document.schema.json](../../schemas/policy/policy-document.schema.json)

## Document model

A policy is a versioned, declarative YAML or JSON document. YAML is parsed into the same JSON data model before validation; the evaluator consumes the normalized structure only. No executable expressions, templates, remote includes, environment interpolation, filesystem reads, or network lookups are supported.

Top-level fields:
- schemaVersion, policyId, version identify the contract and policy revision.
- defaultAction is deny or defer; allow is intentionally not a valid default.
- denyList is a global set of resource categories denied before rule evaluation.
- rules are bounded, ordered, enabled/disabled declarations with conditions and a result/reason.

## Deterministic evaluation

1. Validate the entire policy document and evaluation context.
2. Apply the global denyList first. A matching category returns deny with the stable reason code resource_category_denied.
3. Consider enabled rules in ascending numeric priority. Priorities must be unique; a duplicate makes the policy invalid.
4. Every predicate present in a rule's when object is ANDed. All predicates must match.
5. The first matching rule wins. Later rules are not evaluated for the decision.
6. If no rule matches, return defaultAction with reason code default_action.
7. Emit matched rule ID(s) and the policy ID/version/hash in the decision record. For first-match semantics, exactly one rule ID is reported when a rule matches.

## Predicate semantics

| Predicate | Match condition |
|---|---|
| minConfidence | Candidate confidence is present and greater than or equal to the threshold. Confidence is not assumed calibrated. |
| resourceCategories | Candidate category is in the listed set. |
| maxEstimatedCosts | Every listed resource estimate is present, uses the exact unit, and is less than or equal to its limit. |
| dataSaverMode | Explicit evaluation context value equals the configured boolean. |
| maxCandidateAgeMs | Explicit candidate age is known and no greater than the limit. |
| minRemainingTtlMs | Explicit remaining TTL is known and at least the configured minimum. |

A missing or unknown input for a configured predicate means that predicate does not match. It is never treated as zero, false, fresh, or within budget. The default deny/defer action therefore handles unmatched or incomplete context safely.

The cost units are fixed: tokens/token, cpu/cpu_millisecond, memory/byte, network/byte, and money/microdollar. Candidate estimates are not measured consumption.

## Precedence, conflicts, and validation

- Global denyList overrides all rules.
- Lower numeric priority is evaluated first; duplicate priorities are invalid rather than resolved by file order.
- Conditions within a rule are ANDed; rules are ORed by first-match selection.
- An empty when object is invalid; unconditional behavior belongs in defaultAction.
- Unsupported fields/operators, unknown actions, malformed bounds, invalid unit/resource pairs, and unsafe expression-like keys are rejected.
- There is no implicit allow. A rule must explicitly return allow.
- Policy hashing is SHA-256 over a canonical normalized JSON representation, not raw YAML formatting.

## Examples

The synthetic YAML example in [default-policy.yaml](../../examples/policies/default-policy.yaml) demonstrates a confidence threshold, sensitive-category deny list, and data-saver token cap. The equivalent JSON fixtures are under [policy fixtures](../../schemas/policy/fixtures/).

## Safety and compatibility

Policy evaluation is deterministic and side-effect-free. It must not call eval/exec, load plugins, read environment variables, access files, or make network requests. Schema versions evolve independently of package versions; incompatible semantics require a new major schema version and shared fixtures.
