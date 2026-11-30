# PrefetchGuard privacy package

Pure-Python, dependency-free allow-list projections for decision and provenance records.

- Decision projections omit high-cardinality decision, candidate, trace, action, and policy IDs by default. Configure keyed HMAC pseudonyms to preserve correlation, or explicitly opt into raw identifiers.
- A decision projection without IDs is a telemetry-safe view, not a canonical decision record for schema validation.
- Provenance export is blocked unless identifiers can be pseudonymized or raw-ID inclusion is explicitly enabled, preserving graph references.
- Arbitrary free text is replaced with a redaction marker; raw prompt/document/embedding/tool content is never forwarded.
- Input/output bytes, object attributes, list lengths, nesting depth, and string lengths are bounded. Non-JSON, malformed identifiers, and unsafe limits fail closed.
- If filtering raises PrivacyError, callers must block the affected log/export/persistence operation; never fall back to the original payload.
- This package cannot protect sinks or logs that an application writes independently of the sanitized boundary.

See [the threat model](../../../docs/security/threat-model.md) and [data classification](../../../docs/privacy/data-classification.md).
