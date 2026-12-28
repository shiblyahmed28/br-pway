"""Runs the short Python scripts of the browser tests (`inBackend` in frontend/e2e/br-helpers.ts).

The tests run in a container of their own and cannot call `docker compose exec`. This service exists only in the
`br-pway-e2e` stack, which opens no port on the machine. Each script runs in a fork, so nothing is left behind."""

import contextlib
import io
import os
import sys
import traceback
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ForkingMixIn

sys.path.insert(0, "/app")

import django  # noqa: E402

django.setup()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self._answer(200, "ready")

    def do_POST(self) -> None:
        script = self.rfile.read(int(self.headers["Content-Length"])).decode()
        printed = io.StringIO()
        try:
            with contextlib.redirect_stdout(printed):
                exec(compile(script, "<e2e>", "exec"), {"__name__": "__main__"})
        except Exception:
            self._answer(500, printed.getvalue() + traceback.format_exc())
            return
        self._answer(200, printed.getvalue())

    def _answer(self, status: int, text: str) -> None:
        body = text.encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


class Server(ForkingMixIn, HTTPServer):
    pass


if __name__ == "__main__":
    if not os.environ.get("POSTGRES_DB", "").endswith("_e2e"):
        sys.exit("This service runs in the browser-test stack only.")
    Server(("0.0.0.0", 8001), Handler).serve_forever()
