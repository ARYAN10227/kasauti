"""GET /api/cases  ->  the bundled sample cases"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kasauti import web  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def _refuse(self):
        self._send(405, {"error": "Use GET."})

    do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _refuse

    def do_GET(self):
        self._send(*web.cases())

    def _send(self, status, out):
        payload = json.dumps(out).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "public, max-age=60" if status == 200 else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)
