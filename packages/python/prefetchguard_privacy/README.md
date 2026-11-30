# PrefetchGuard privacy package

Pure-Python, dependency-free allow-list projections for decision and provenance records.

- Decision projections omit high-cardinality IDs by default; configure keyed HMAC pseudonyms or explicitly opt into raw identifiers.
- Provenance export is blocked unless identifiers can be pseudonymized or raw-ID inclusion is explicitly enabled, preserving graph integrity.
- Arbitrary free text is replaced with a redaction marker; raw prompt/document/embedding/tool content is never forwarded.
- Bounds apply to input/output bytes, object attributes, list lengths, and string lengths; non-JSON and non-finite values fail closed.
- This package does not secure logs or persistence configured outside the sanitized boundary.

See [the threat model](../../../docs/security/threat-model.md) and [data classification](../../../docs/privacy/data-classification.md).
