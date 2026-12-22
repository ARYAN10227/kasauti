"""Run Kasauti on your own machine: python3 server.py, then open http://localhost:8765"""
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from api.cases import handler as CasesHandler  # noqa: E402
from api.check import handler as CheckHandler  # noqa: E402

STATIC = {"/": "index.html", "/index.html": "index.html", "/favicon.svg": "favicon.svg", "/og.png": "og.png", "/app.js": "app.js"}


class Handler(SimpleHTTPRequestHandler):
    _send = CheckHandler._send  # the JSON reply both endpoints use

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/cases":
            return CasesHandler.do_GET(self)
        if path not in STATIC:
            return self.send_error(404)
        self.path = "/" + STATIC[path]
        return super().do_GET()

    def do_POST(self):
        if self.path.split("?")[0] == "/api/check":
            return CheckHandler.do_POST(self)
        self.send_error(404)

    def translate_path(self, path):
        return os.path.join(ROOT, "public", path.lstrip("/"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8765))
    print(f"Kasauti on http://localhost:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
