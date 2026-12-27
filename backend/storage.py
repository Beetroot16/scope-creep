"""Small, transactional host state. One database shared by all worker threads/processes."""
import json

import secrets
import sqlite3
import threading
import time
from datetime import datetime

from engine import learning
from engine.state import Checkpoint, Replay


def merge(previous, current):
    if not previous:
        return current
    def order(row):
        return (datetime.fromisoformat(row["started_at"]).timestamp(), row["id"])
    latest = current if order(current) >= order(previous) else previous
    return {**latest, "won": previous["won"] or current["won"], "score": max(previous["score"], current["score"])}


class Store:
    def __init__(self, path=":memory:"):
        self.lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level="IMMEDIATE")
        self.db.executescript("""
            create table if not exists daily (
                ticket text primary key, day text not null, kind text not null, player text
            );
            create index if not exists usage_count on daily(day,kind,player);
            create table if not exists scenarios (
                owner text not null, id text not null, body text not null, primary key(owner,id)
            );
            create table if not exists hint_pilot_v1 (owner text primary key, started integer not null);
            create table if not exists retries (
                handle text primary key, owner text not null, scenario text not null,
                expires integer not null, seed text not null, version integer not null, body text
            );
            create index if not exists retry_expiry on retries(expires);
            create table if not exists progress (
                owner text not null, id text not null, body text not null, primary key(owner,id)
            );
        """)

    def close(self):
        with self.lock:
            self.db.close()

    def enrol(self, owner):
        """Only the first confirmed, opted-in call is assigned, even across workers."""
        with self.lock, self.db:
            if self.db.execute("insert or ignore into hint_pilot_v1 values (?,?)", (owner, int(time.time()))).rowcount:
                return secrets.choice(learning.ARMS)
        return None

    def study_active(self, owner):
        with self.lock:
            row = self.db.execute("select started from hint_pilot_v1 where owner=?", (owner,)).fetchone()
        return bool(row and 0 <= time.time() - row[0] <= learning.RETEST_SECONDS)

    def save_scenario(self, owner, scenario):
        with self.lock, self.db:
            self.db.execute("insert into scenarios values (?,?,?)", (owner, scenario["id"], json.dumps(scenario)))

    def scenario(self, owner, name):
        with self.lock:
            row = self.db.execute("select body from scenarios where owner=? and id=?", (owner, name)).fetchone()
            return json.loads(row[0]) if row else None

    def scenarios(self, owner):
        with self.lock:
            return [json.loads(r[0]) for r in self.db.execute(
                "select body from scenarios where owner=? order by rowid desc", (owner,))]

    def remember(self, owner, row):
        """Make a verified local outcome available before its recording finishes uploading."""
        with self.lock, self.db:
            self.db.execute("begin immediate")
            key = (owner, row["scenario"])
            old = self.db.execute("select body from progress where owner=? and id=?", key).fetchone()
            data = merge(json.loads(old[0]) if old else None, row)
            self.db.execute("insert or replace into progress values (?,?,?)", (*key, json.dumps(data)))

    def campaign(self, owner, remote):
        with self.lock:
            saved = {k: json.loads(v) for k, v in self.db.execute("select id,body from progress where owner=?", (owner,))}
        for row in remote:
            key = row["scenario"]
            saved[key] = merge(saved.get(key), row)
        return saved


class SavedReplays:
    """One owner-scoped handle per recorded call. Expired snapshots never resume."""
    lifetime = 7 * 86400
    version = 1

    def __init__(self, store):
        self.store = store
        self.expire()

    def expire(self):
        with self.store.lock, self.store.db as db:
            db.execute("delete from retries where expires <= ? or version <> ?", (time.time(), self.version))

    def save(self, owner, game, index):
        handle = secrets.token_urlsafe(24)
        body = game.checkpoint(index).dump() if index is not None else None
        self.expire()
        with self.store.lock, self.store.db as db:
            db.execute("insert into retries values (?,?,?,?,?,?,?)",
                       (handle, owner, game.s["id"], int(time.time()) + self.lifetime, game.seed, self.version, body))
        return handle

    def get(self, owner, scenario, handle):
        if not isinstance(handle, str):
            return None
        with self.store.lock:
            row = self.store.db.execute("""select expires, seed, body from retries
                  where handle=? and owner=? and scenario=? and expires>? and version=?""",
                  (handle, owner, scenario, time.time(), self.version)).fetchone()
        if row:
            expires, seed, body = row
            return Replay(expires, owner, scenario, seed, Checkpoint.load(body) if body else None)
        return None


class Daily:
    """Reserve global and personal capacity together, across processes and restarts."""
    def __init__(self, most, store=None, kind="calls"):
        self.most, self.store, self.kind = most, store or Store(), kind

    def full(self):
        with self.store.lock:
            return self.store.db.execute("select count(*) from daily where day=? and kind=?",
                                         (time.strftime("%Y-%m-%d"), self.kind)).fetchone()[0] >= self.most

    def take(self, player=None, limit=None, *, ticket=None):
        with self.store.lock, self.store.db as db:
            day = time.strftime("%Y-%m-%d")
            # The first write acquires SQLite's IMMEDIATE transaction before the count.
            db.execute("delete from daily where day < ?", (day,))
            total, mine = db.execute("select count(*),count(*) filter (where player=?) from daily where day=? and kind=?",
                                     (player, day, self.kind)).fetchone()
            if total >= self.most or (limit is not None and mine >= limit):
                return False
            db.execute("insert into daily values (?,?,?,?)", (ticket or secrets.token_hex(16), day, self.kind, player))
            return True

    def release(self, ticket):
        with self.store.lock, self.store.db as db:
            db.execute("delete from daily where ticket=? and kind=?", (ticket, self.kind))
