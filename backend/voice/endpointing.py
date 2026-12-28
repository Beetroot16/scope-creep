"""Per-call endpointing. Never carry a person's cadence across calls."""
import re

TRAILING = set("and but so because or if the a to with that then और लेकिन मगर पर क्योंकि कि अगर या मतलब तो".split())


# A connector before a short pause often means another clause is coming.
TRAILING.update("""
आणि पण कारण किंवा जर म्हणजे
এবং কিন্তু কারণ যদি অথবা আর
ਅਤੇ ਪਰ ਕਿਉਂਕਿ ਜੇ ਜਾਂ
અને પણ પરંતુ કારણ કે જો અથવા
ଏବଂ କିନ୍ତୁ କାରଣ ଯଦି କିମ୍ବା
மற்றும் ஆனால் ஏனெனில் அல்லது ஏன்னா அப்புறம்
మరియు కానీ ఎందుకంటే లేదా అయితే
ಮತ್ತು ಆದರೆ ಏಕೆಂದರೆ ಅಥವಾ ವೇಳೆ
കൂടാതെ പക്ഷേ കാരണം അല്ലെങ്കിൽ എന്നാൽ
aur lekin kyunki matlab aani karan kintu jodi kyonki matrum aana yenna
kani endukante mattu aadare yakendare pakshe karanam
""".split())


def trailing(text):
    words = re.findall(r"[\w\u0900-\u0963\u0980-\u0dff']+", (text or "").lower())
    return bool(words) and not re.search(r"[.?!\u0964\u0965]\s*$", text) and words[-1] in TRAILING


class Pauses:
    def __init__(self):
        self.pause_ms = 0
        self.base_ms = 850

    def resumed(self, silence_ms):
        self.pause_ms = min(1400, max(self.pause_ms, silence_ms + 180))

    def spoke(self, text, seconds):
        if seconds > 0 and len(text.split()) >= 3:
            rate = len(text.split()) / seconds
            desired = min(1200, max(650, 1200 - rate * 150))
            self.base_ms = round(.65 * self.base_ms + .35 * desired)
        self.pause_ms *= .96

    def wait(self, text):
        return max(self.base_ms, self.pause_ms) + (650 if trailing(text) else 0)
