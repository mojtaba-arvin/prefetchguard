# @prefetchguard/core

Framework-neutral TypeScript primitives for recording PrefetchGuard decisions.

## Development

From this directory:

```sh
npm ci
npm test
npm run build
```

The package has no runtime dependencies. TypeScript is pinned as a development dependency and the lockfile is committed.

## API boundary

The SDK accepts candidate metadata, a policy context, and a decision supplied by another component. It does not predict, evaluate policies, execute adapters, access a network/database, or emit telemetry.

IDs and clocks are injectable for deterministic tests and distributed callers. The default ID provider uses the platform Web Crypto `crypto.randomUUID()`; inject an ID provider on runtimes without it. The core avoids Node-only APIs and raw prompts, documents, embeddings, tool arguments, headers, and customer payloads.

The emitted record follows the shared JSON Schema 2020-12 contract at `schemas/decision/decision-record.schema.json` (version 1.0.0). Outcomes are attached only when observed; an allow decision never implies a successful outcome.
