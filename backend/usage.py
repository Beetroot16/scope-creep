"""What one call used: tokens, seconds of speech heard, characters voiced, and the price.

Every request is counted, including replies that were prepared and then dropped
because the player carried on talking. Those cost money too.
"""
import hashlib
import os
import threading

# Rupees, pay as you go, before GST. Read on 25 December 2026 from
# https://docs.sarvam.ai/api-reference-docs/getting-started/pricing
# The page calls the 105B prices introductory, so check them again. It does not
# name saaras:v4; this is its general speech-to-text price.
# Each call keeps the prices it was made at, so a change here affects new calls only.
PRICES = {
    "llm": {"input": 10.0, "cached": 0.25, "output": 25.0},   # per million tokens
    "judge": {"input": 4.0, "cached": 4.0, "output": 0.0},     # Sarvam Prism: it answers with probabilities, so no output tokens
    "stt_minute": 0.49,
    "tts_1000_chars": 2.0,
}


def key_id():
    """Which Sarvam key this machine uses: a fingerprint that cannot be turned back into the key."""
    key = os.environ.get("SARVAM_API_KEY", "").strip()
    return hashlib.sha256(key.encode()).hexdigest()[:12] if key else None


def cost(event, prices=PRICES):
    """Rupees for one event."""
    if event["service"] == "llm":
        p = prices.get("judge", prices["llm"]) if event.get("purpose") == "judge" else prices["llm"]
        fresh = event["input"] - event["cached"]
        return (fresh * p["input"] + event["cached"] * p["cached"] + event["output"] * p["output"]) / 1e6
    if event["service"] == "stt":
        return event["seconds"] / 60 * prices["stt_minute"]
    return event["chars"] / 1000 * prices["tts_1000_chars"]


class Usage:
    """Thread-safe: replies are prepared in the background."""

    def __init__(self):
        self.events, self.lock = [], threading.Lock()

    def _add(self, event):
        with self.lock:
            self.events.append(event)
        return event

    def llm(self, purpose, model, usage):
        """purpose: score, reply, opening or coach. usage: what the API reported, or None."""
        details = getattr(usage, "prompt_tokens_details", None)
        return self._add({"service": "llm", "purpose": purpose, "model": model, "reported": usage is not None,
                          "input": getattr(usage, "prompt_tokens", 0) or 0,
                          "cached": getattr(details, "cached_tokens", 0) or 0,
                          "output": getattr(usage, "completion_tokens", 0) or 0,
                          "turn": None, "used": purpose not in ("reply", "score"), "draft": None})

    def judge(self, model, usage):
        """One question to the judge. It is asked for every draft, kept or not."""
        return self._add({"service": "llm", "purpose": "judge", "model": model, "reported": usage is not None,
                          "input": getattr(usage, "input_tokens", 0) or 0, "cached": 0, "output": 0,
                          "turn": None, "used": True, "draft": None})

    def stt(self, seconds, live):
        if seconds > 0:
            self._add({"service": "stt", "purpose": "live" if live else "fallback", "seconds": round(seconds, 2), "used": True})

    def tts(self, chars, draft):
        self._add({"service": "tts", "purpose": "voice", "chars": chars, "turn": None, "used": False, "draft": draft})

    def keep(self, draft, turn):
        """This draft was really played, as this turn. Drafts never kept were wasted."""
        with self.lock:
            for event in self.events:
                if event.get("draft") is draft:
                    event.update(used=True, turn=turn)

    def saved(self):
        with self.lock:
            return {"prices": PRICES, "events": [{k: v for k, v in e.items() if k != "draft"} for e in self.events]}
