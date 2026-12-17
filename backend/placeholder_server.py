"""Placeholder process for sub-phase 0.1 (no Django yet; replaced in 0.2).

Modes: `serve` -> HTTP health server on :8000; `worker` / `beat` -> idle loop that refreshes a heartbeat file.
"""

import json
import pathlib
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

HEARTBEAT = pathlib.Path("/tmp/heartbeat")  # noqa: S108


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path.rstrip("/") in ("/api/health/live", "/api/health/ready"):
            body = json.dumps({"status": "ok", "stage": "placeholder-0.1"}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
        else:
            body = b'{"detail":"not found"}'
            self.send_response(404)
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        return


def main(mode: str) -> None:
    if mode == "serve":
        HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()  # noqa: S104
    while True:  # worker / beat placeholder
        HEARTBEAT.write_text(str(time.time()))
        time.sleep(5)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "serve")
