"""Branch a committed call for practice. No API clients, recordings or pending work survive."""
from collections import OrderedDict
from copy import copy
from dataclasses import dataclass
import secrets
import threading
import time

import context
from usage import Usage


def _branch(game):
    # State collections are append-only. Their entries and the settled scenario
    # stay immutable. Copy containers, and always reset per-attempt accounting.
    branch = copy(game)
    for name, value in vars(game).items():
        if name != "checkpoints" and isinstance(value, (list, set, dict)):
            setattr(branch, name, value.copy())
    branch.checkpoints = []
    branch.scored = (None, None)
    branch.client = branch.usage = branch.trace = None
    return branch


class Checkpoint:
    def __init__(self, game):
        self._before = _branch(game)

    def resume(self, client):
        game = _branch(self._before)
        game.client, game.usage, game.trace = client, Usage(), context.Trace()
        game.practice, game.initial_turn = True, game.turn
        return game


@dataclass(frozen=True)
class Replay:
    expires: float
    owner: str
    scenario: str
    seed: str
    checkpoint: Checkpoint | None


class Replays:
    """Short-lived, opaque handles scoped to a player and call. Never trust browser state."""
    def __init__(self, capacity=128, lifetime=1800):
        self.capacity, self.lifetime = capacity, lifetime
        self.lock, self.handles = threading.Lock(), OrderedDict()

    def _expire(self):
        now = time.monotonic()
        while self.handles and next(iter(self.handles.values())).expires <= now:
            self.handles.popitem(last=False)

    def save(self, owner, game, index):
        checkpoint = game.checkpoint(index) if index is not None else None
        handle = secrets.token_urlsafe(24)
        with self.lock:
            self._expire()
            self.handles[handle] = Replay(time.monotonic() + self.lifetime, owner, game.s["id"], game.seed, checkpoint)
            while len(self.handles) > self.capacity:
                self.handles.popitem(last=False)
        return handle

    def get(self, owner, scenario, handle):
        with self.lock:
            self._expire()
            replay = self.handles.get(handle) if isinstance(handle, str) else None
            if replay and replay.owner == owner and replay.scenario == scenario:
                return replay
        return None
