# Data classification and privacy requirements

**Status:** Reconciled with [Architecture RFC](../architecture/architecture-rfc.md)  
**Issue:** #7  
**Default:** Content capture is off; only explicitly approved, bounded metadata may cross a sink boundary.

## 1. Classification

| Data class | Examples | Default handling | Permitted purpose |
|---|---|---|---|
| Secret / credential | API keys, bearer tokens, passwords, signing keys, cookies | Prohibited; redact and never persist | Authentication only in secure runtime configuration |
| Direct personal data | Names, email, phone, account/customer identifiers | Prohibited unless explicitly approved and minimized | Integrator-defined purpose with access and retention controls |
| Content data | Prompts, completions, document text, retrieved chunks, embeddings, tool arguments/results | Prohibited | Never required for a governance decision record |
| Sensitive resource reference | Document IDs, URLs with query strings, tenant-scoped object keys | Prohibited by default; pseudonymize or hash if needed | Correlation only where approved |
| Predictor signal metadata | Signal name, confidence, model/version label, bounded feature flags | Allow-list only; exclude raw feature vectors | Explain decision context without content |
| Operational metadata | Decision/action IDs, timestamps, policy version, reason code, outcome enum | Allowed when bounded and purpose-limited | Audit, debugging, metrics |
| Cost/resource metadata | Estimated token/CPU/memory/network cost, budget category | Allow-list, validate units/ranges | Policy evaluation and accounting |
| Deployment metadata | Service/version/environment/region labels | Allow-list; avoid host/user secrets | Operations and compatibility diagnosis |

A field's classification is based on its content and linkability, not its field name. Hashing does not automatically anonymize data.

## 2. Collection rules

- Collect the minimum metadata required to evaluate and explain a decision.
- No prompt, document, completion, embedding, or tool payload is required by the public contracts.
- Unknown fields are not forwarded to logs, telemetry, storage, exports, or dashboard views.
- Resource references must be omitted, normalized, or pseudonymized according to an integrator-controlled policy.
- High-cardinality values are disabled unless an explicit use case, access policy, and retention period are configured.
- Avoid free-form strings for reasons; prefer stable reason codes and bounded safe details.
- Keep source event time separate from ingestion time.

## 3. Redaction and pseudonymization

Redaction occurs before any sink or callback receives data. It must cover nested objects, arrays, headers, URL query strings, exception messages, and adversarially named fields.

Required behaviors:
- Deny-list known sensitive keys as defense in depth, but do not use deny-list-only filtering.
- Prefer allow-list serialization with typed schemas.
- Normalize key names before matching redaction rules.
- Bound input depth and output size before recursive processing.
- Use deterministic keyed pseudonyms only when stable correlation is required; keep keys outside the repository and rotate them under deployment control.
- Do not describe pseudonymized or hashed identifiers as anonymous.
- Fail closed for a sink when mandatory redaction cannot be completed; surface a safe error category and metric.

## 4. Retention, deletion, and access

The library does not impose a universal retention duration. Each deployment must configure and document:
- retention period by record class and storage location;
- deletion behavior for primary data, indexes, caches, exports, and backups;
- access roles and least-privilege permissions;
- export authorization and audit logging;
- backup expiration and restore-time deletion reconciliation;
- legal hold or incident preservation only where independently authorized.

Embedded mode should retain no decision history unless the integrator explicitly configures a sink. The collector must expose bounded retention/deletion mechanisms before being used for long-lived records.

## 5. Privacy-safe failure semantics

- A redaction failure prevents the affected payload from reaching that sink.
- A telemetry failure does not alter an already computed decision.
- Error reporting contains stable codes and bounded metadata, never raw payloads or secrets.
- Unknown or missing fields are not reconstructed from prompts, documents, or application state.
- Dropped or rejected records are counted where possible without retaining the rejected sensitive content.

## 6. Privacy review checklist

- [ ] Every emitted field has a documented purpose and classification.
- [ ] Unknown fields are excluded from sinks.
- [ ] Nested sensitive values and URL/header secrets are covered by tests.
- [ ] Redaction occurs before callbacks, logs, persistence, export, and dashboard ingestion.
- [ ] High-cardinality identifiers are opt-in and bounded.
- [ ] Retention, deletion, backups, and export access are documented per deployment.
- [ ] Fixtures and examples contain synthetic data only.
- [ ] Failure paths do not leak raw values.

## 7. Regulatory mapping boundary

| Reference concept | Engineering controls described here | Boundary |
|---|---|---|
| GDPR principles: purpose limitation, data minimization, storage limitation, integrity/confidentiality | Field allow-lists, purpose documentation, retention/deletion controls, access controls, secure handling | Not a determination of lawful basis, applicability, or compliance |
| NIST AI RMF: Govern, Map, Measure, Manage | Ownership, data-flow/threat mapping, measurable controls, risk treatment and review triggers | Not an AI RMF profile assessment or conformity claim |
| ISO/IEC 42001 management-system concepts | Defined responsibilities, documented processes, risk review, monitoring, continual improvement | Not certification or an audit opinion |

These are engineering control references only. They are not legal advice, an audit opinion, certification, or proof of compliance. Applicability and legal obligations must be assessed by the deploying organization.
