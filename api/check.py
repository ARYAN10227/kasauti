"""POST /api/check  {"text": "..."}  or  {"case": "clone"}"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kasauti import web  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        # A page on another site can only send JSON here if we allow it, and we don't. So insist on JSON.
        if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
            status, out = 415, {"error": "Send the request as JSON."}
        elif length > web.MAX_BODY:
            status, out = 413, {"error": "That is too long. Paste just the email."}
        else:
            # Vercel sets x-real-ip itself, so a visitor can't fake it.
            client = self.headers.get("x-real-ip") or self.client_address[0]
            status, out = web.run_check(self.rfile.read(length), client=client)
        self._send(status, out)

    def _refuse(self):
        self._send(405, {"error": "Use POST."})

    do_GET = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_HEAD = _refuse

    def _send(self, status, out):
        payload = json.dumps(out).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)
