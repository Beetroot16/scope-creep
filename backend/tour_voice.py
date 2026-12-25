"""The voices in the guided tour: recorded once, with the same voice model the callers use, and kept with the page.

The tour (frontend/src/screens/Tutorial.jsx) plays one call with Raju without the game server, so its lines cannot
be made as they are needed. Run this after changing a line or a voice:

    python tour_voice.py            every line
    python tour_voice.py bad deal   only these

It writes frontend/public/tour/<name>.mp3 and the length of each in frontend/src/tour-clips.json. What each line
says on screen is in Tutorial.jsx; keep the two in step.
"""
import io
import json
import os
import re
import sys
from pathlib import Path

import numpy as np
import soundfile
from dotenv import load_dotenv
from sarvamai import SarvamAI

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "frontend" / "public" / "tour"
LENGTHS = ROOT.parent / "frontend" / "src" / "tour-clips.json"
RATE = 24000
MODELS = ("bulbul:v4-pro", "bulbul:v4-flash")      # the second reads a feeling tag aloud, so it gets the line without one

GUIDE = "shreya_hi_conversational"      # explains each step
PLAYER = "manan_hi_conversational"      # the made-up player, in the two examples
RAJU = "sunny_hi_reels"                 # the voice Raju has in his call (scenarios.py)

LINES = {
    # The guide: one thing at a time, in as few words as it takes.
    "pick": (GUIDE, "Pick a call."),
    "goal": (GUIDE, "First, you see your goal."),
    "caller": (GUIDE, "The caller speaks first."),
    "turn": (GUIDE, "Green means your turn. Talk out loud."),
    "dont": (GUIDE, "Don't complain."),
    "drops": (GUIDE, "His mood drops. The price stays."),
    "do": (GUIDE, "Give a reason."),
    "falls": (GUIDE, "The price comes down. You win."),
    "coach": (GUIDE, "Then a coach gives you a better line."),
    "yours": (GUIDE, "Your turn. Raju is calling."),
    # The call.
    "open": (RAJU, "अरे भैया, आ गए! ये लो आपकी cutting chai। पंद्रह रुपये हुए।"),
    "bad": (PLAYER, "पंद्रह? ये तो लूट है यार!"),
    "hold": (RAJU, "<angry> लूट? दूध महंगा हो गया भैया। पंद्रह ही लगेंगे।"),
    "good": (PLAYER, "रोज़ आता हूँ भैया। Exact change है, दस में दे दो।"),
    "deal": (RAJU, "चलो ठीक है, 10 रुपये। कल फिर आना।"),
}


def speak(client, speaker, text):
    """One line as sound: 16-bit samples at RATE."""
    error = None
    for model in MODELS:
        said = text if model == MODELS[0] else re.sub(r"<\w+>\s*|\[\w+\]\s*", "", text)
        try:
            audio = b"".join(client.text_to_speech.convert_stream(
                text=said, speaker=speaker, model=model, request_options={"timeout_in_seconds": 20, "max_retries": 1},
                language_code="hi-IN" if re.search(r"[^\x00-\x7f]", said) else "en-IN",
                output_audio_codec="linear16", speech_sample_rate=RATE))
            return np.frombuffer(audio[:len(audio) // 2 * 2], np.int16), model
        except Exception as problem:
            error = problem
    raise error


def trimmed(samples, quiet=350, lead=0.04, tail=0.12):
    """Without the silence before and after, so one line follows the last without a gap."""
    loud = np.flatnonzero(np.abs(samples.astype(np.int32)) > quiet)
    if not len(loud):
        return samples
    return samples[max(0, loud[0] - int(lead * RATE)):loud[-1] + int(tail * RATE)]


def main(names):
    load_dotenv(ROOT / ".env")
    if not os.environ.get("SARVAM_API_KEY"):
        sys.exit("Put your key in .env first: SARVAM_API_KEY=...")
    unknown = [name for name in names if name not in LINES]
    if unknown:
        sys.exit(f"No such line: {', '.join(unknown)}. The lines are: {', '.join(LINES)}")
    client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"], timeout=30)
    OUT.mkdir(parents=True, exist_ok=True)
    lengths = json.loads(LENGTHS.read_text()) if LENGTHS.exists() else {}
    for name in names or LINES:
        speaker, text = LINES[name]
        samples, model = speak(client, speaker, text)
        samples = trimmed(samples)
        buffer = io.BytesIO()
        soundfile.write(buffer, samples, RATE, format="MP3")
        (OUT / f"{name}.mp3").write_bytes(buffer.getvalue())
        lengths[name] = round(len(samples) / RATE, 2)
        print(f"{name:7} {lengths[name]:5.2f} s  {len(buffer.getvalue()) // 1024:3} KB  {speaker}  {model}")
    LENGTHS.write_text(json.dumps({name: lengths[name] for name in LINES if name in lengths}, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
