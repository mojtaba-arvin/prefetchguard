import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const nginx = await readFile(new URL("./nginx.conf", import.meta.url), "utf8");
const dockerfile = await readFile(new URL("./Dockerfile", import.meta.url), "utf8");

test("production dashboard serves only the read-only events API", () => {
  assert.match(nginx, /location = \/v1\/events/);
  assert.match(nginx, /request_method != GET/);
  assert.match(nginx, /location \^~ \/v1\//);
  assert.match(nginx, /proxy_set_header Authorization/);
  assert.match(nginx, /proxy_read_timeout 5s/);
  assert.match(nginx, /client_max_body_size 1k/);
  assert.match(nginx, /X-Content-Type-Options nosniff/);
  assert.match(nginx, /Cache-Control no-store/);
});

test("production image is unprivileged and contains only static dashboard assets", () => {
  assert.match(dockerfile, /nginxinc\/nginx-unprivileged:/);
  assert.match(dockerfile, /USER 101/);
  assert.match(dockerfile, /COPY index\.html styles\.css app\.mjs api\.mjs metrics\.mjs/);
  assert.doesNotMatch(dockerfile, /ARG .*TOKEN|ENV .*TOKEN/i);
});
