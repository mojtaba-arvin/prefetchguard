# Schema evolution and compatibility

The canonical record contract is `benchmarks/fixtures/erp/workload-record.schema.json`.
Its `$id` and `fixtureSchemaVersion` identify schema 1.0.0.

| Change | Default classification | Required handling |
|---|---|---|
| Add optional field | Potentially compatible | Prove old consumers tolerate it |
| Add scenario enum | Breaking for exhaustive consumers | MAJOR unless compatibility is tested |
| Add required field | Breaking | MAJOR and migration |
| Remove or rename field | Breaking | MAJOR and migration |
| Change type, units, meaning or label semantics | Breaking | MAJOR and migration |
| Documentation-only change | Non-breaking | PATCH |

The current schema uses `additionalProperties: false` and closed scenario enums. Therefore even
apparently additive changes can break consumers.

For every schema revision:
- validate the current fixture against the new schema;
- validate the previous release fixture against the new schema when compatibility is claimed;
- run consumer contract tests against both schema generations;
- test unknown properties and enum values;
- retain historical schema files and immutable dataset snapshots;
- provide deterministic, tested migration code for any supported migration.

Only one schema generation is currently published. Cross-version compatibility is therefore a
future acceptance gate, not a passed capability.
