#!/usr/bin/env python3
"""Tenggat web desk — served from the Sprite's HTTPS URL."""
import json, os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import agent

ROOT = Path(__file__).resolve().parent
PAGE = (ROOT / "static" / "index.html").read_text()


class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE, "text/html; charset=utf-8")
        elif self.path == "/api/brief":
            self._send(200, json.dumps(agent.brief(), ensure_ascii=False))
        elif self.path == "/api/connected":
            gw = agent.discover_connector("box")
            self._send(200, json.dumps(
                {"box_connector": bool(gw), "gateway": gw,
                 "note": "Credential stays in the Sprites gateway; "
                         "this Sprite holds no Box token."}))
        elif self.path == "/health":
            self._send(200, '{"ok": true}')
        else:
            self._send(404, '{"error": "not found"}')

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        payload = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/api/ingest":
            item = agent.ingest(payload.get("title", "Untitled"),
                                payload.get("text", ""))
            self._send(200, json.dumps(item, ensure_ascii=False))
        elif self.path == "/api/sync-box":
            self._send(200, json.dumps(agent.sync_box(), ensure_ascii=False))
        else:
            self._send(404, '{"error": "not found"}')

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"Tenggat desk on :{port}")
    HTTPServer(("0.0.0.0", port), H).serve_forever()
