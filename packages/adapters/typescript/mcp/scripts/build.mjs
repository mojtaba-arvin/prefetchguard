import { spawnSync } from "node:child_process";
import { cp, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const packageDir = path.resolve(scriptDir, "..");
const repositoryRoot = path.resolve(packageDir, "../../../..");
const coreDir = path.join(repositoryRoot, "packages/typescript/prefetchguard-core");
const coreDist = path.join(coreDir, "dist");
const outputDir = path.join(packageDir, "dist");
const compiler = path.join(packageDir, "node_modules/typescript/bin/tsc");
const sourceSpecifier = "../../../../typescript/prefetchguard-core/dist/index.js";
const bundledSpecifier = "./core/index.js";

function run(args, cwd) {
  const result = spawnSync(process.execPath, args, { cwd, stdio: "inherit" });
  if (result.error) throw result.error;
  if (result.status !== 0) {
    throw new Error(`command failed (${result.status}): ${args.join(" ")}`);
  }
}

run([compiler, "--project", path.join(coreDir, "tsconfig.json")], repositoryRoot);
await rm(outputDir, { recursive: true, force: true });
run([compiler, "--project", path.join(packageDir, "tsconfig.json")], packageDir);
await mkdir(path.join(outputDir, "core"), { recursive: true });
await cp(coreDist, path.join(outputDir, "core"), { recursive: true });

for (const filename of ["middleware.js", "middleware.d.ts"]) {
  const target = path.join(outputDir, filename);
  const source = await readFile(target, "utf8");
  if (!source.includes(sourceSpecifier)) {
    throw new Error(`expected shared core import was not found in ${filename}`);
  }
  await writeFile(target, source.replaceAll(sourceSpecifier, bundledSpecifier), "utf8");
}
