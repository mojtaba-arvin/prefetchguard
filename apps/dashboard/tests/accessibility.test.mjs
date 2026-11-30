import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const html = await readFile(new URL("../index.html", import.meta.url), "utf8");
const app = await readFile(new URL("../app.mjs", import.meta.url), "utf8");

test("dashboard provides semantic landmarks and live status/error regions", () => {
  assert.match(html, /<main>/);
  assert.match(html, /role="status" aria-live="polite"/);
  assert.match(html, /role="alert"/);
  assert.match(html, /<table>/);
  assert.match(html, /scope="col"/);
  assert.match(html, /<label>/);
});

test("dashboard renders data as text and does not persist credentials", () => {
  assert.doesNotMatch(app, /innerHTML/);
  assert.doesNotMatch(app, /localStorage|sessionStorage/);
  assert.match(html, /type="password" autocomplete="off"/);
});
