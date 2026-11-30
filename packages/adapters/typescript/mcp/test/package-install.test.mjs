import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtemp, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const testDir = path.dirname(fileURLToPath(import.meta.url));
const packageDir = path.resolve(testDir, "..");

function run(command, args, cwd) {
  const result = spawnSync(command, args, { cwd, encoding: "utf8" });
  assert.equal(
    result.status,
    0,
    `${command} ${args.join(" ")} failed\nstdout:\n${result.stdout}\nstderr:\n${result.stderr}`,
  );
  return result.stdout;
}

test("packed middleware installs offline and executes a governed tool call", async () => {
  const temporaryRoot = await mkdtemp(path.join(os.tmpdir(), "prefetchguard-mcp-package-"));
  try {
    run("npm", ["pack", "--ignore-scripts", "--pack-destination", temporaryRoot], packageDir);
    const packageMetadata = JSON.parse(
      await readFile(path.join(packageDir, "package.json"), "utf8"),
    );
    const tarballName = `${packageMetadata.name.replace(/^@/, "").replace("/", "-")}-${packageMetadata.version}.tgz`;
    const tarball = path.join(temporaryRoot, tarballName);
    const consumerDir = path.join(temporaryRoot, "consumer");
    await mkdir(consumerDir);
    await writeFile(
      path.join(consumerDir, "package.json"),
      JSON.stringify({ name: "prefetchguard-mcp-consumer", private: true, type: "module" }),
    );
    run("npm", ["install", "--offline", "--no-audit", "--no-fund", tarball], consumerDir);

    const smoke = `
      import { createMcpPrefetchMiddleware } from "@prefetchguard/mcp-middleware";
      import { Candidate, Decision, DecisionResult, PolicyContext } from "@prefetchguard/mcp-middleware/core";
      const candidate = new Candidate({
        candidateId: "offline-smoke",
        predictorName: "fixture",
        predictorVersion: "1.0.0",
        resourceCategory: "public_catalog",
        confidence: 0.9
      });
      const policyContext = new PolicyContext({
        policyId: "offline-policy",
        version: "1",
        sha256: "a".repeat(64)
      });
      const request = {
        id: "offline-request",
        params: {
          name: "catalog_search",
          _meta: { prefetchguard: { speculative: true, candidate, policyContext } }
        }
      };
      const middleware = createMcpPrefetchMiddleware({
        evaluate: () => new Decision({ result: DecisionResult.ALLOW, reasonCode: "offline_smoke_allowed" })
      });
      const result = await middleware(request, async () => "standalone-ok");
      if (result !== "standalone-ok") throw new Error("unexpected middleware result");
    `;
    run(process.execPath, ["--input-type=module", "-e", smoke], consumerDir);
  } finally {
    await rm(temporaryRoot, { recursive: true, force: true });
  }
});
