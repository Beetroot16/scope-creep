"""The developer dashboard: every saved call, what it cost, and where it went wrong.

Usage: python dashboard.py        then open http://127.0.0.1:8766
Reads private/calls. Works whether or not the game server is running.

It holds private conversations, so it only answers on this machine. It is a
separate program from server.py so that --public can never expose it.
"""
import json
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import insights
from search import PRIVATE, Search

PORT = int(os.environ.get("DASHBOARD_PORT", 8766))
CALLS = PRIVATE / "calls"
PAGE = Path(__file__).resolve().parent / "dashboard.html"


class Library:
    """The saved calls. A file is read again only when it changes."""

    def __init__(self):
        self.lock, self.seen, self.search, self.broken, self.version = threading.Lock(), {}, Search(), [], 0

    def calls(self):
        with self.lock:
            files, changed, self.broken = {p: p.stat().st_mtime_ns for p in CALLS.glob("*.json")}, False, []
            for gone in self.seen.keys() - files.keys():
                del self.seen[gone]
                changed = True
            for path, stamp in files.items():
                if self.seen.get(path, (0,))[0] == stamp:
                    continue
                try:
                    self.seen[path] = (stamp, insights.load(path))
                    changed = True
                except (ValueError, KeyError, TypeError) as error:      # half written, or not a call
                    self.broken.append(path.name)
                    print(f"Skipped {path.name}: {error!r}", flush=True)
            calls = sorted((c for _, c in self.seen.values()), key=lambda c: c["started"], reverse=True)
            if changed:
                self.version += 1
                self.search.update(calls)
            return calls


class Handler(BaseHTTPRequestHandler):
    library = None

    def do_GET(self):
        # Refuse other host names, so a web page cannot reach this server through DNS tricks.
        if self.headers.get("Host", "").rsplit(":", 1)[0] not in ("127.0.0.1", "localhost"):
            return self.reply(b"Open this at 127.0.0.1", "text/plain", 403)
        url = urlsplit(self.path)
        asked = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path == "/":
            self.reply(PAGE.read_bytes(), "text/html; charset=utf-8")
        elif url.path == "/api/calls":
            calls = self.library.calls()
            same = asked.get("have") == str(self.library.version)
            self.json({"version": self.library.version, "broken": self.library.broken, "issues": insights.ISSUES,
                       "calls": None if same else calls})
        elif url.path == "/api/search":
            self.library.calls()
            self.json(self.library.search.find(asked.get("q", "")[:500], asked.get("mode", "both"), asked.get("who", "")))
        elif url.path == "/api/audio":
            self.audio(asked.get("id", ""))
        else:
            self.reply(b"Not found", "text/plain", 404)

    def audio(self, name):
        path = CALLS / f"{name}.wav"
        if not re.fullmatch(r"[\w-]+", name) or not path.is_file():
            return self.reply(b"Not found", "text/plain", 404)
        data = path.read_bytes()
        part = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))      # needed to jump to a turn
        if not part:
            return self.reply(data, "audio/wav", headers={"Accept-Ranges": "bytes"})
        start, end = int(part[1]), min(int(part[2] or len(data) - 1), len(data) - 1)
        if start > end:
            return self.reply(b"", "audio/wav", 416, {"Content-Range": f"bytes */{len(data)}"})
        self.reply(data[start:end + 1], "audio/wav", 206, {"Accept-Ranges": "bytes", "Content-Range": f"bytes {start}-{end}/{len(data)}"})

    def json(self, data):
        self.reply(json.dumps(data, ensure_ascii=False).encode(), "application/json")

    def reply(self, body, kind, status=200, headers=None):
        try:
            self.send_response(status)
            for k, v in {"Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": "no-store", **(headers or {})}.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *args):
        pass


def main():
    Handler.library = Library()
    Handler.library.calls()
    print(f"Dashboard: http://127.0.0.1:{PORT}   (Ctrl+C to stop)", flush=True)
    try:
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
