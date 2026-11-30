# Integration acceptance

The integration workflow composes component suites without external services and compares Python and TypeScript SDK output against the same deterministic golden decision record.

## Coverage

- Shared decision record serialization and schema semantics across Python and TypeScript.
- Python policy, provenance, privacy, metrics, audit, alerts and LangChain adapter tests.
- Collector API and SQLite behavior.
- TypeScript core and MCP middleware tests.
- Dashboard read-only tests.
- Deny/defer behavior, timeouts, cancellation, malformed metadata and sink failures are exercised in the component suites using fake retrievers, handlers and local stores.
- The synthetic ERP fixture is evaluated by the Python policy evaluator, passed through the LangChain adapter, then the same decision and policy context are replayed through the TypeScript MCP middleware. Denied decisions must not invoke either handler; allowed decisions must invoke each handler exactly once; emitted records must not contain synthetic entity attributes or request arguments.

The suite is deterministic and offline. The MCP stage consumes the decision produced by the Python policy evaluator because the TypeScript adapter intentionally injects policy evaluation; this is not a second TypeScript policy engine. It does not claim a live vendor MCP server, hosted LangChain application, external vector database or production ERP deployment. Adapter compatibility is limited to the matrix in [docs/compatibility.md](../../docs/compatibility.md).

## Run locally

```sh
python tests/contract/verify_python.py
cd packages/typescript/prefetchguard-core && npm ci && npm test
cd ../../adapters/typescript/mcp && npm ci && npm test
cd ../../..
node tests/contract/verify_typescript.mjs
```

The Python and TypeScript contract scripts must both match `decision-record-golden.json` exactly. CI ties the result to the tested commit SHA.
