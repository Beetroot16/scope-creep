"""Find moments in the saved calls, by word and by meaning. Runs on this machine; no LLM.

By word: BM25. Words also match by sound, so "paise" finds the Devanagari spelling.
By meaning: a small multilingual sentence-embedding model (about 220 MB, downloaded
once) and cosine similarity. Without the fastembed package, only word search runs.
"""
import math
import re
import threading
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path

import numpy as np

PRIVATE = Path(__file__).resolve().parent / "private"
MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CLOSE_ENOUGH = 0.38        # cosine; unrelated questions score about 0.25 or less on our calls

LETTERS = dict(zip("कखगघचछजझटठडढणतथदधनपफबभमयरलवशषसहळ",
                   "k kh g gh ch ch j jh t th d dh n t th d dh n p f b bh m y r l v sh sh s h l".split()))
LETTERS |= dict(zip("इईउऊएऐओऔिीुूेैोौऑॉऍॅऋृ", "i i u u e e o o i i u u e e o o o o e e ri ri".split()))
LETTERS |= {"ं": "n", "ँ": "n", "ङ": "n", "ञ": "n"}


def words(text):
    return re.findall(r"[\u0900-\u0963\u0966-\u097f]+|[a-z0-9]+(?:'[a-z]+)?", unicodedata.normalize("NFC", text).lower())


@lru_cache(50_000)
def key(word):
    """How a word sounds, roughly, whichever script it is written in."""
    if word.isdigit():
        return word
    if re.search(r"[\u0900-\u097f]", word):
        out = "".join(LETTERS.get(c, c if c.isdigit() else "") for c in unicodedata.normalize("NFD", word))
    else:
        out = word.replace("'", "")
        for a, b in (("chh", "ch"), ("ph", "f"), ("ai", "e"), ("ay", "e"), ("au", "o"), ("ee", "i"), ("oo", "u"), ("w", "v"), ("z", "j"), ("q", "k"), ("a", "")):
            out = out.replace(a, b)
    out = re.sub(r"(ch|[a-z])\1+", r"\1", out)
    if len(out) > 2 and out.endswith("n"):        # nahi and nahin
        out = out[:-1]
    return out if len(out) > 1 else word


class Search:
    def __init__(self):
        self.lock, self.lines, self.model, self.status = threading.Lock(), [], None, "loading"
        self.vectors, self.file = {}, PRIVATE / "search_vectors.npz"
        self.chunks, self.matrix = [], None
        threading.Thread(target=self._load_model, daemon=True).start()

    def _load_model(self):
        try:
            from fastembed import TextEmbedding
        except ImportError:
            self.status = "off"
            return
        try:
            folder = str(PRIVATE / "models")
            try:
                model = TextEmbedding(MODEL, cache_dir=folder, local_files_only=True)
            except Exception:                      # first run: download it
                model = TextEmbedding(MODEL, cache_dir=folder)
            if self.file.exists():
                saved = np.load(self.file)
                self.vectors = dict(zip(saved["texts"].tolist(), saved["vectors"]))
            with self.lock:
                self.model = model
                self._embed_lines()
            self.status = "ready"
        except Exception as error:
            print(f"Meaning search is off: {str(error)[-200:]}", flush=True)
            self.status = "off"

    def _embed(self, texts):
        out = np.array(list(self.model.embed(texts)), np.float32)
        return out / np.linalg.norm(out, axis=1, keepdims=True)

    def update(self, calls):
        """Index every spoken line of every call."""
        lines = []
        for c in calls:
            for t in c["turns"]:
                if t["heard"]:
                    lines.append({"call": c["id"], "turn": t["turn"], "who": "player", "name": "Player", "text": t["heard"]})
                lines += [{"call": c["id"], "turn": t["turn"], "who": "character", "name": l["name"], "text": l["say"]} for l in t["lines"]]
        with self.lock:
            self.lines = lines
            self.exact = [Counter(words(l["text"])) for l in lines]
            self.sound = [Counter(key(w) for w in words(l["text"])) for l in lines]
            self.common = Counter(k for s in self.sound for k in s)
            self.average = sum(s.total() for s in self.sound) / max(1, len(lines))
            if self.model:
                self._embed_lines()

    def _embed_lines(self):
        # Whole turns blur several points together, so each longer sentence is indexed as well.
        self.chunks = []
        for i, line in enumerate(self.lines):
            parts = [p.strip() for p in re.split(r"(?<=[.?!।])\s+", line["text"])]
            self.chunks += [(i, text) for text in dict.fromkeys([line["text"], *(p for p in parts if len(words(p)) >= 4)])]
        new = list(dict.fromkeys(text for _, text in self.chunks if text not in self.vectors))
        if new:
            self.vectors.update(zip(new, self._embed(new)))
            np.savez(self.file, texts=np.array(list(self.vectors)), vectors=np.array(list(self.vectors.values())))
        self.matrix = np.array([self.vectors[text] for _, text in self.chunks]) if self.chunks else None

    def _by_word(self, query):
        phrases = [p.lower() for p in re.findall(r'"([^"]+)"', query)]
        terms = list(dict.fromkeys(words(query)))
        scores = {}
        for i, line in enumerate(self.lines):
            if any(p not in line["text"].lower() for p in phrases):
                continue
            score, hits = 0.0, 0
            for term in terms:
                k = key(term)
                count = self.sound[i][k]
                if count:
                    hits += 1
                    rare = math.log(1 + (len(self.lines) - self.common[k] + 0.5) / (self.common[k] + 0.5))
                    length = 0.25 + 0.75 * self.sound[i].total() / self.average
                    score += rare * count * 2.2 / (count + 1.2 * length) * (1.25 if self.exact[i][term] else 1)
            if hits and hits >= len(terms) / 2:
                scores[i] = score * hits / len(terms)
        return scores

    def _by_meaning(self, query):
        if not self.model or self.matrix is None:
            return {}
        best = {}
        for (i, _), score in zip(self.chunks, self.matrix @ self._embed([query])[0]):
            if score >= CLOSE_ENOUGH and score > best.get(i, 0):
                best[i] = float(score)
        return best

    def find(self, query, mode="both", who="", limit=40):
        with self.lock:
            by_word = self._by_word(query) if mode != "meaning" else {}
            # One or two words say little about meaning, so literal matches win when there are any.
            literal = '"' in query or (by_word and len(words(query)) <= 2)
            by_meaning = self._by_meaning(query) if mode == "meaning" or (mode == "both" and not literal) else {}
            rank = Counter()                       # reciprocal rank fusion: the two scores are not comparable
            for scores in (by_word, by_meaning):
                for place, i in enumerate(sorted(scores, key=scores.get, reverse=True)):
                    rank[i] += 1 / (20 + place)
            wanted = {key(w) for w in words(query)}
            found = [i for i, _ in rank.most_common() if not who or self.lines[i]["who"] == who]
            return {"total": len(found), "meaning": self.status, "results": [
                {**self.lines[i], "word": i in by_word, "similarity": round(by_meaning[i], 2) if i in by_meaning else None,
                 "marks": [w for w in self.exact[i] if key(w) in wanted] if i in by_word else []} for i in found[:limit]]}
