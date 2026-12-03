import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

const ROOT = fileURLToPath(new URL(".", import.meta.url));
const STATIC_FILES = new Map([
  ["/", ["index.html", "text/html; charset=utf-8"]],
  ["/index.html", ["index.html", "text/html; charset=utf-8"]],
  ["/styles.css", ["styles.css", "text/css; charset=utf-8"]],
  ["/app.mjs", ["app.mjs", "text/javascript; charset=utf-8"]],
  ["/api.mjs", ["api.mjs", "text/javascript; charset=utf-8"]],
  ["/metrics.mjs", ["metrics.mjs", "text/javascript; charset=utf-8"]],
]);

function headers(response) {
  response.setHeader("X-Content-Type-Options", "nosniff");
  response.setHeader("Referrer-Policy", "no-referrer");
  response.setHeader("X-Frame-Options", "DENY");
  response.setHeader("Content-Security-Policy", "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'");
  response.setHeader("Cache-Control", "no-store");
}

function send(response, status, body, contentType = "application/json; charset=utf-8") {
  const payload = Buffer.isBuffer(body) ? body : Buffer.from(body);
  response.statusCode = status;
  response.setHeader("Content-Type", contentType);
  response.setHeader("Content-Length", payload.length);
  headers(response);
  response.end(payload);
}

function jsonError(response, status, code) {
  send(response, status, JSON.stringify({ detail: { code } }));
}

export function createDashboardServer({
  collectorUrl = process.env.PREFETCHGUARD_COLLECTOR_URL || "http://collector:8000",
  timeoutMs = 5000,
  maxResponseBytes = 2 * 1024 * 1024,
  staticRoot = ROOT,
} = {}) {
  const upstream = collectorUrl.replace(/\/$/, "");
  return createServer(async (request, response) => {
    const url = new URL(request.url || "/", "http://dashboard.local");
    headers(response);

    if (url.pathname === "/healthz" && request.method === "GET") {
      send(response, 200, "ok\n", "text/plain; charset=utf-8");
      return;
    }

    if (url.pathname.startsWith("/v1/")) {
      if (url.pathname !== "/v1/events") {
        jsonError(response, 404, "not_found");
        return;
      }
      if (request.method !== "GET") {
        jsonError(response, 405, "method_not_allowed");
        return;
      }

      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), timeoutMs);
      try {
        const upstreamResponse = await fetch(upstream + url.pathname + url.search, {
          method: "GET",
          headers: {
            ...(request.headers.authorization ? { authorization: request.headers.authorization } : {}),
            accept: "application/json",
          },
          signal: controller.signal,
          redirect: "error",
        });
        const contentType = upstreamResponse.headers.get("content-type") || "";
        if (!contentType.toLowerCase().includes("application/json")) {
          await upstreamResponse.body?.cancel();
          jsonError(response, 502, "invalid_collector_response");
          return;
        }
        const declaredLength = Number(upstreamResponse.headers.get("content-length") || 0);
        if (declaredLength > maxResponseBytes) {
          await upstreamResponse.body?.cancel();
          jsonError(response, 502, "collector_response_too_large");
          return;
        }
        const reader = upstreamResponse.body?.getReader();
        const chunks = [];
        let total = 0;
        if (reader) {
          while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            total += value.byteLength;
            if (total > maxResponseBytes) {
              await reader.cancel();
              jsonError(response, 502, "collector_response_too_large");
              return;
            }
            chunks.push(Buffer.from(value));
          }
        }
        send(response, upstreamResponse.status, Buffer.concat(chunks), "application/json");
      } catch {
        if (!response.headersSent) jsonError(response, 502, "collector_unavailable");
        else response.destroy();
      } finally {
        clearTimeout(timeout);
      }
      return;
    }

    if (request.method !== "GET") {
      jsonError(response, 405, "method_not_allowed");
      return;
    }
    const asset = STATIC_FILES.get(url.pathname);
    if (!asset) {
      jsonError(response, 404, "not_found");
      return;
    }
    try {
      const content = await readFile(join(staticRoot, asset[0]));
      send(response, 200, content, asset[1]);
    } catch {
      jsonError(response, 404, "not_found");
    }
  });
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const port = Number(process.env.PORT || 8080);
  createDashboardServer().listen(port, "0.0.0.0");
}
