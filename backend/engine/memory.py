"""Evidence the caller can remember. Drafts build a new memory without modifying the call."""
from dataclasses import asdict, dataclass, replace
import json
import re

from engine.rules import clamp


TACTICS = {
    "plan": "a specific deliverable now and the rest by a later date",
    "trade": "trades priorities or scope against budget or delivery date",
    "evidence": "a concrete estimate, dependency, test result or documented proof",
    "alternative": "a credible competing offer with a source or real price",
    "payment": "offers to buy and pay immediately",
    "logistics": "specifics of company, cost, supervision, travel or accommodation",
    "reassurance": "addresses an emotional worry, contact or safety in a specific way",
    "honesty": "a sincere difficult admission with accountability",
    "inquiry": "asks what is essential to the caller, their deadline, risks or priorities",
}
FIELDS = {
    "commitment_item": {"type": "string"}, "deadline": {"type": "string"},
    "answers_concern": {"type": "integer"}, "contradicts": {"type": "integer"},
    "tactics": {"type": "array", "items": {"type": "string", "enum": list(TACTICS)}},
    "apology": {"type": "boolean"},
}
INSTRUCTIONS = """- commitment_item and deadline: only a concrete new promise with a deadline made by the player this turn.
  Use the same short item name as a previous promise for the same work. Copy the deadline from their words. Otherwise both "".
- answers_concern: 1-based index of a still open question specifically answered now, 0 for none.
- contradicts: 1-based index of a previous promise made impossible by this message, 0 unless clearly incompatible.
  A correction, extra detail, a hypothetical or a different deliverable is not a contradiction.
- apology: true only for an actual apology.
- tactics: array of strategies actually used this turn, [] for none. A keyword or a vague claim is not enough.
""" + "\n".join(f"  {key}: {value}." for key, value in TACTICS.items())
NOTHING = re.compile(r"\bnothing\b.{0,42}\b(?:until|before|till)\s+next month\b", re.I)
SOON = re.compile(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|today|tomorrow|this week)\b", re.I)
DAYS = re.compile(r"(?:by|on|before)\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", re.I)


@dataclass(frozen=True)
class Commitment:
    item: str
    deadline: str
    made_on_turn: int


@dataclass(frozen=True)
class Memory:
    commitments: tuple = ()
    resolved_concerns: tuple = ()
    unresolved_concerns: tuple = ()
    contradictions: tuple = ()
    trust: int = 65
    pressure: int = 0
    tactics: frozenset = frozenset()

    @classmethod
    def from_calls(cls, history):
        promises = []
        for row in history.values():
            for c in (row.get("commitments") or [])[-4:]:
                if isinstance(c, dict) and c.get("item") and c.get("deadline"):
                    promises.append(Commitment(c["item"], c["deadline"], 0))
        return cls(commitments=tuple(promises[-6:]))

    def referee(self):
        return json.dumps({"promises": [asdict(c) for c in self.commitments],
                           "unanswered": self.unresolved_concerns, "answered": self.resolved_concerns[-4:],
                           "contradictions": self.contradictions[-3:]}, ensure_ascii=False)

    def follow_up(self, lines):
        questions = list(self.unresolved_concerns)
        for line in lines:
            text = line["say"]
            if "?" in text and text not in self.resolved_concerns and text not in questions:
                questions.append(text[:200])
        return replace(self, unresolved_concerns=tuple(questions[-6:]))

    def revise(self, turn, data, index, scenario):
        """Return a provisional memory, the conflict (if any), and new sources of leverage."""
        commitments = list(self.commitments)
        item = " ".join(str(data.get("commitment_item") or "").split())[:70]
        date = " ".join(str(data.get("deadline") or "").split())[:48]
        text = turn["heard"] + " " + turn.get("means", "")
        prior = data.get("contradicts")
        conflict = None
        if not turn["corrects"]:
            if type(prior) is int and 0 < prior <= len(commitments):
                conflict = commitments[prior - 1]
            elif NOTHING.search(text):
                conflict = next((c for c in commitments if SOON.search(c.deadline)), None)
        if item and date and date.casefold() in text.casefold():
            old = next((c for c in commitments if c.item.casefold() == item.casefold()), None)
            if old and not turn["corrects"] and DAYS.search("by " + date) and DAYS.search("by " + old.deadline):
                if DAYS.search("by " + date)[1].lower() != DAYS.search("by " + old.deadline)[1].lower():
                    conflict = old
            if not conflict and (not old or old.deadline != date):
                if old:
                    commitments.remove(old)
                commitments.append(Commitment(item, date, index))
        concerns, resolved = list(self.unresolved_concerns), list(self.resolved_concerns)
        answered = data.get("answers_concern")
        if type(answered) is int and 0 < answered <= len(concerns) and not conflict:
            resolved.append(concerns.pop(answered - 1))
        tactics = data.get("tactics")
        used = {k for k in tactics if isinstance(k, str) and k in TACTICS} if isinstance(tactics, list) else set()
        solid = turn["push"] in ("good", "great") and not conflict
        if not solid:
            used &= {"inquiry"} if turn["push"] == "chat" else set()
        fresh = used - self.tactics
        loss = 30 if conflict else 12 if turn["push"] == "bad" else 0
        earned = 6 if solid and (fresh or len(resolved) > len(self.resolved_concerns)) else 0
        pressure = 0
        if scenario["kind"] == "number" and solid:
            pressure = 22 * len(fresh & {"alternative", "payment"}) + 10 * len(fresh & {"plan", "trade", "evidence"})
        contradictions = self.contradictions
        if conflict:
            contradictions += (f"Turn {index} conflicts with {conflict.item} by {conflict.deadline}",)
        memory = Memory(tuple(commitments[-10:]), tuple(resolved), tuple(concerns), contradictions,
                        clamp(self.trust + earned - loss, 0, 100), clamp(self.pressure + pressure, 0, 100),
                        self.tactics.union(used))
        return memory, conflict, fresh
