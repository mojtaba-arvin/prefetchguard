import assert from "node:assert/strict";
import { readFile, writeFile } from "node:fs/promises";

import {
  Candidate,
  CostEstimate,
  Decision,
  DecisionResult,
  PolicyContext,
} from "../../packages/adapters/typescript/mcp/dist/core/index.js";
import {
  createMcpPrefetchMiddleware,
  PolicyBlockedError,
} from "../../packages/adapters/typescript/mcp/dist/middleware.js";

const input = process.argv[2] ?? "/tmp/prefetchguard-synthetic-erp-decisions.jsonl";
const lines = (await readFile(input, "utf8")).trim().split("\n");
const decisions = lines.map((line) => JSON.parse(line));
const output = process.argv[3] ?? "/tmp/prefetchguard-synthetic-erp-mcp-records.jsonl";
const mcpRecords = [];
assert.ok(decisions.length > 0, "Python policy/LangChain stage must produce decisions");

let allowed = 0;
let denied = 0;
for (const item of decisions) {
  const candidate = new Candidate({
    ...item.candidate,
    estimatedCosts: (item.candidate.estimatedCosts ?? []).map((cost) => new CostEstimate(cost)),
  });
  const policyContext = new PolicyContext(item.policyContext);
  const result = item.decisionResult === "allow" ? DecisionResult.ALLOW : DecisionResult.DENY;
  const decision = new Decision({
    result,
    reasonCode: item.reasonCode,
    matchedRuleIds: [],
  });
  const records = [];
  const middleware = createMcpPrefetchMiddleware({
    evaluate: () => decision,
    onRecord: (record) => records.push(record),
    idProvider: () => `mcp-${item.decisionId}`,
  });
  const request = {
    id: `mcp-${item.decisionId}`,
    method: "tools/call",
    params: {
      name: "synthetic_erp_lookup",
      arguments: { entityId: `synthetic-entity-${item.decisionId}`, query: "synthetic-only" },
      _meta: {
        prefetchguard: {
          speculative: true,
          candidate,
          policyContext,
          traceId: `trace-${item.decisionId}`,
        },
      },
    },
  };
  let calls = 0;
  const handler = async () => {
    calls += 1;
    return { content: [{ type: "text", text: "synthetic-mcp-result" }] };
  };

  if (item.handlerInvoked) {
    const response = await middleware(request, handler);
    assert.equal(response.content[0].text, "synthetic-mcp-result");
    assert.equal(calls, 1, `${item.decisionId}: allowed call must reach MCP handler once`);
    allowed += 1;
  } else {
    await assert.rejects(middleware(request, handler), PolicyBlockedError);
    assert.equal(calls, 0, `${item.decisionId}: denied call must not reach MCP handler`);
    denied += 1;
  }

  assert.equal(records.length, 1, `${item.decisionId}: exactly one decision record is required`);
  mcpRecords.push(records[0]);
  assert.equal(records[0].decision.result, result);
  assert.equal(records[0].decision.reasonCode, item.reasonCode);
  const serialized = JSON.stringify(records[0]);
  assert.equal(serialized.includes(`synthetic-entity-${item.decisionId}`), false);
  assert.equal(serialized.includes("synthetic-only"), false);
  if (item.handlerInvoked) assert.equal(records[0].outcome.status, "hit");
  else assert.equal(records[0].outcome, undefined);
}

await writeFile(output, mcpRecords.map((record) => JSON.stringify(record)).join("\n") + "\n", "utf8");
console.log(JSON.stringify({ records: decisions.length, allowed, denied, output, valid: true }));
