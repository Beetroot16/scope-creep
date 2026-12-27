"""The developer dashboard: every saved call, what it cost, and where it went wrong.

Usage: python dashboard.py        then open http://127.0.0.1:8766
Reads the whole team's calls from Supabase (sign in with Google on the page)
and the ones on this machine. Works whether or not the game server is running.

It holds private conversations, so it only answers on this machine. It is a
separate program from server.py so that --public can never expose it.
"""
import json
import os
import re
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx

import insights
from engine import learning
import scenarios
from game import Game
from roman import roman, roman_all
from team import Team, TeamError
from search import PRIVATE, Search
from usage import key_id

PORT = int(os.environ.get("DASHBOARD_PORT", 8766))
CALLS = PRIVATE / "calls"
BACK = f"http://127.0.0.1:{PORT}/signed-in"      # also listed in supabase/config.toml
PAGE = Path(__file__).resolve().parent / "dashboard.html"


class Library:
    """The saved calls. A file is read again only when it changes."""

    def __init__(self):
        self.team, self.folder, self.open, self.synced, self.notice, self.me = None, None, {}, 0, "", None
        self.proof, self.balance = None, None
        self.lock, self.seen, self.search, self.broken, self.version = threading.Lock(), {}, Search(), [], 0

    def sync(self):
        """Fetch calls finished since last time. Finished calls never change, so each is fetched once."""
        self.synced = time.time()
        try:
            if not self.team:
                self.team = Team()
                self.folder = PRIVATE / "team" / httpx.URL(self.team.url).host
                self.folder.mkdir(parents=True, exist_ok=True)
            self.me = self.team.me()
            known = [json.loads(p.read_text())["finished_at"] for p in self.folder.glob("*.json")]
            # Look back a little: two calls that end together can arrive out of order.
            after = (datetime.fromisoformat(max(known)) - timedelta(minutes=2)).isoformat() if known else ""
            for row in self.team.calls(after):
                path = self.folder / f"{row['id']}.json"
                if re.fullmatch(r"[\w-]+", row["id"]) and not path.exists():
                    path.write_text(json.dumps(row, ensure_ascii=False))
            self.open = {row["id"]: row for row in self.team.open_calls()}
            self.balance = self.team.balance(key_id()) if key_id() else None
            self.notice = ""
        except (TeamError, httpx.HTTPError) as error:
            self.me, self.notice = None, f"Showing only calls already on this machine. {error}"

    def sign_in(self):
        """The address of Google's sign-in page."""
        if not self.team:
            self.sync()
        if not self.team:
            raise TeamError(self.notice)
        link, self.proof = self.team.sign_in_link(BACK)
        return link

    def signed_in(self, asked):
        proof, self.proof = self.proof, None
        if "code" not in asked or not proof:
            raise TeamError(asked.get("error_description", "That sign-in link was already used. Go back and try again."))
        self.team.signed_in(asked["code"], proof)
        self.synced = 0

    def _load(self, path):
        data = json.loads(path.read_text())
        if path.parent == CALLS:
            audio = path.with_suffix(".wav")
            return insights.load(path.stem, data, audio, audio.exists())
        words = bool(data["data"]["turns"])
        call = insights.load(path.stem, data["data"], CALLS / f"{path.stem}.wav", words, data)
        call["_sample"] = learning.sample(data["data"], data)
        return call

    def _unfinished(self, row):
        """A call that started and has not reported back: being played now, or it crashed."""
        started = datetime.fromisoformat(row["started_at"]).astimezone()
        return insights.load(row["id"], {"scenario": row["scenario"], "started": started.strftime("%Y-%m-%d %H:%M:%S"), "code": row["code"],
                                         "public_link": row["public_link"], "carry": [], "turns": [], "ended": "open", "result": None,
                                         "debrief": None, "usage": {"prices": insights.PRICES, "events": []}}, row=row)

    def audio(self, id):
        """The sound file of a call, fetched from Supabase the first time it is played."""
        local = CALLS / f"{id}.wav"
        if local.is_file() or not self.folder:
            return local
        row, path = self.folder / f"{id}.json", self.folder / f"{id}.ogg"
        if row.is_file() and not path.is_file():
            part = path.with_suffix(f".{threading.get_ident()}")
            part.write_bytes(self.team.audio(json.loads(row.read_text())["tester"], id))
            part.replace(path)
        return path

    def context(self, id):
        """Everything one call sent to the models, word for word. None if it was not kept."""
        for path in (CALLS / f"{id}.json", self.folder and self.folder / f"{id}.json"):
            if path and path.is_file():
                data = json.loads(path.read_text())
                return (data if path.parent == CALLS else data["data"]).get("context")
        return None

    def calls(self):
        with self.lock:
            before = self.open
            if time.time() - self.synced > 20:
                self.sync()
            shared = {p.stem: p for p in self.folder.glob("*.json")} if self.folder else {}
            mine = {p.stem: p for p in CALLS.glob("*.json")}
            files = {p: p.stat().st_mtime_ns for p in {**mine, **shared}.values()}
            changed, self.broken = self.open.keys() != before.keys(), []
            for gone in self.seen.keys() - files.keys():
                del self.seen[gone]
                changed = True
            for path, stamp in files.items():
                if self.seen.get(path, (0,))[0] == stamp:
                    continue
                try:
                    self.seen[path] = (stamp, self._load(path))
                    changed = True
                except (ValueError, KeyError, TypeError) as error:      # half written, or not a call
                    self.broken.append(path.name)
                    print(f"Skipped {path.name}: {error!r}", flush=True)
            here = {p.stem for p in files}
            waiting = [self._unfinished(row) for id, row in self.open.items() if id not in here]
            calls = sorted([c for _, c in self.seen.values()] + waiting, key=lambda c: c["started"], reverse=True)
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
            self.json({"credits": insights.credits_left(self.library.balance, calls), "version": self.library.version, "broken": self.library.broken, "notice": self.library.notice, "me": self.library.me, "issues": insights.ISSUES,
                       "study": learning.report(c.get("_sample") for c in calls) if not same else None,
                       "calls": None if same else [roman_all({k: v for k, v in c.items() if k != "_sample"},
                                                             insights.language(c["scenario"])) for c in calls]})      # shown in English letters; the files keep the original script
        elif url.path == "/api/search":
            self.library.calls()
            found = self.library.search.find(asked.get("q", "")[:500], asked.get("mode", "both"), asked.get("who", ""))
            found["results"] = [{**r, "text": roman(r["text"]), "marks": [roman(w).lower() for w in r["marks"]]} for r in found["results"]]
            self.json(found)
        elif url.path == "/api/context":
            id = asked.get("id", "")
            self.json(self.library.context(id) if re.fullmatch(r"[\w-]+", id) else None)
        elif url.path == "/api/plan":      # what each character is told, and when, as the code on this machine has it
            self.json([Game(None, s, player=asked.get("as", "n"), seed="example").plan() for s in scenarios.SCENARIOS])
        elif url.path in ("/signin", "/signed-in"):
            try:
                to = self.library.sign_in() if url.path == "/signin" else self.library.signed_in(asked) or "/"
                self.reply(b"", "text/plain", 302, {"Location": to})
            except (TeamError, httpx.HTTPError) as error:
                self.reply(str(error).encode(), "text/plain; charset=utf-8", 400)
        elif url.path == "/api/audio":
            self.audio(asked.get("id", ""))
        else:
            self.reply(b"Not found", "text/plain", 404)

    def do_POST(self):
        # Only the dashboard's own page may do this, not another site open in the same browser.
        host = self.headers.get("Host", "")
        if host.rsplit(":", 1)[0] not in ("127.0.0.1", "localhost") or self.headers.get("Origin") != f"http://{host}":
            return self.reply(b"Open this at 127.0.0.1", "text/plain", 403)
        if self.path != "/api/balance":
            return self.reply(b"Not found", "text/plain", 404)
        try:
            credits = float(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 100)))
            if not 0 <= credits < 1e8:
                raise ValueError
        except ValueError:
            return self.reply(b"Enter the balance as a number.", "text/plain", 400)
        try:
            if not key_id():
                raise TeamError("Put SARVAM_API_KEY in backend/.env first.")
            if not self.library.team:
                raise TeamError(self.library.notice or "Sign in first.")
            self.library.team.enter_balance(key_id(), credits)
            self.library.synced = 0
            self.reply(b"ok", "text/plain")
        except (TeamError, httpx.HTTPError) as error:
            self.reply(str(error).encode(), "text/plain; charset=utf-8", 502)

    def audio(self, name):
        if not re.fullmatch(r"[\w-]+", name):
            return self.reply(b"Not found", "text/plain", 404)
        try:
            path = self.library.audio(name)
        except (TeamError, httpx.HTTPError) as error:
            return self.reply(str(error).encode(), "text/plain", 502)
        if not path.is_file():
            return self.reply(b"Not found", "text/plain", 404)
        kind = "audio/wav" if path.suffix == ".wav" else "audio/ogg"
        data = path.read_bytes()
        part = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))      # needed to jump to a turn
        if not part:
            return self.reply(data, kind, headers={"Accept-Ranges": "bytes"})
        start, end = int(part[1]), min(int(part[2] or len(data) - 1), len(data) - 1)
        if start > end:
            return self.reply(b"", kind, 416, {"Content-Range": f"bytes */{len(data)}"})
        self.reply(data[start:end + 1], kind, 206, {"Accept-Ranges": "bytes", "Content-Range": f"bytes {start}-{end}/{len(data)}"})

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
