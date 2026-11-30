"""Loopback-only static server and same-origin proxy for the local collector API."""

from __future__ import annotations

import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
COLLECTOR = os.environ.get("PREFETCHGUARD_COLLECTOR_URL", "http://127.0.0.1:8000").rstrip("/")


class DashboardHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        parsed = urlsplit(self.path)
        if parsed.path.startswith("/v1/"):
            if parsed.path != "/v1/events":
                self._send_json(404, {"detail": {"code": "not_found"}})
                return
            self._proxy_events(parsed.path + (f"?{parsed.query}" if parsed.query else ""))
            return
        super().do_GET()

    def _proxy_events(self, path):
        request = Request(
            COLLECTOR + path,
            headers={
                "Authorization": self.headers.get("Authorization", ""),
                "Accept": "application/json",
            },
            method="GET",
        )
        try:
            with urlopen(request, timeout=5) as response:
                self._send_bytes(
                    response.status,
                    response.read(2_097_152),
                    response.headers.get("Content-Type", "application/json"),
                )
        except HTTPError as error:
            self._send_bytes(
                error.code,
                error.read(2_097_152),
                error.headers.get("Content-Type", "application/json"),
            )
        except (URLError, TimeoutError, OSError):
            self._send_json(502, {"detail": {"code": "collector_unavailable"}})

    def _send_json(self, status, payload):
        self._send_bytes(
            status,
            json.dumps(payload, separators=(",", ":")).encode("utf-8"),
            "application/json",
        )

    def _send_bytes(self, status, payload, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8080), DashboardHandler)
    print("PrefetchGuard dashboard: http://127.0.0.1:8080")
    print(f"Collector upstream: {COLLECTOR}")
    server.serve_forever()
