"""The voices in the guided tour: recorded once, with the same voice model the callers use, and kept with the page.

The tour (frontend/src/screens/Tutorial.jsx) and the call on the home page (bossCall.js) play without the game server, so its lines cannot
be made as they are needed. Run this after changing a line or a voice:

    python tour_voice.py                              every line
    python tour_voice.py bad deal                     only these
    python tour_voice.py --guide simran_en_edtech     every line of the guide, in another voice

It writes frontend/public/tour/<name>.mp3 and the length of each in frontend/src/tour-clips.json. What each line
says on screen is in tourScript.js; keep the two in step.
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

# A voice is made for one language, and sounds wrong in another: the guide speaks English, so it is an English voice
# (Sarvam's pick for a tutor), and the two in the call speak Hindi, so they are Hindi voices.
GUIDE = "aparna_en_edtech"              # explains each step
PLAYER = "manan_hi_conversational"      # the made-up player, in the two examples
MEHTA = "aditya_hi_sales"               # the voice Mehta has in his call (scenarios.py)
VIKRAM = "sunny_hi_reels"               # the founder, in his call and at the end of the home page's
PACE = {GUIDE: 1.19, PLAYER: 1.25, MEHTA: 1.12, VIKRAM: 1.1}
LEVEL = 0.11                            # how loud every line is made (RMS of the speech, of full scale), so no voice jumps out

LINES = {
    # The guide: one thing at a time, in as few words as it takes.
    "pick": (GUIDE, "First, pick a call."),
    "goal": (GUIDE, "Your goal is thirty days."),
    "caller": (GUIDE, "The caller speaks first."),
    "turn": (GUIDE, "When it turns green, it's your turn. Talk out loud."),
    "dont": (GUIDE, "Don’t say yes just to end the call."),
    "drops": (GUIDE, "Two days. You gave in, so you lose."),
    "do": (GUIDE, "Call him back. Say the better line."),
    "falls": (GUIDE, "One good reason got you to fifteen. Keep going."),
    "coach": (GUIDE, "After the call, a coach gives you a better line."),
    "yours": (GUIDE, "Now it's your turn. Mehta is calling!"),
    # The endings of the call on the home page.
    "bill": (GUIDE, "It was thirty days of work. You just promised it in two."),
    "right": (GUIDE, "You had a point. But he stopped listening."),
    "short": (GUIDE, "Better than two days. Still not enough."),
    "won": (GUIDE, "Thirty days. And he’s still on your side."),
    # The call.
    "open": (MEHTA, "Client को नया dashboard चाहिए। दो दिन में हो जाएगा ना? बस हाँ बोल दे।"),
    "bad": (PLAYER, "हाँ sir... हो जाएगा।"),
    "hold": (MEHTA, "शाबाश! Client को बोल दिया, दो दिन में done!"),
    "good": (PLAYER, "Sir, demo दस दिन में हो जाएगा। पूरा dashboard तीस दिन में। Client को सबसे पहले क्या चाहिए?"),
    "deal": (MEHTA, "हम्म... ठीक है। दस दिन में demo, तीस दिन में पूरा dashboard। Done."),
    "seven": (MEHTA, "हम्म... चल, सात दिन। पर client को मैं क्या बोलूँ?"),
    "tone": (MEHTA, "<angry> Tone देख अपनी! दो दिन बोला है। Client को मैं क्या बोलूँ?"),
    "fifteen": (MEHTA, "अच्छा, पंद्रह दिन। अब team player बन ना, यार।"),
    "final": (MEHTA, "सात दिन। उससे ज़्यादा नहीं। Team player बन ना, यार।"),
    "settles": (MEHTA, "Done! Client को अभी बोल देता हूँ।"),
    "bas": (MEHTA, "ठीक है, पंद्रह दिन। बस, अब और नहीं।"),
    "hangs": (MEHTA, "<angry> बस! अब founder से ही बात करना।"),
    "founder": (VIKRAM, "Hey, Vikram here। Mehta का काम दो दिन में किया था ना? ये वाला कल तक कर दो।"),
    "design": (PLAYER, "Sir, दो दिन में सिर्फ design ready होगा। पूरा dashboard बड़ा काम है।"),
    "rude": (PLAYER, "<angry> दो दिन? पागल हो गए हो क्या?"),
    "flat": (PLAYER, "नहीं sir। तीस दिन चाहिए।"),
    "takeSeven": (PLAYER, "ठीक है sir, सात दिन।"),
    "phases": (PLAYER, "बोलिए दस दिन में demo मिलेगा, और हर हफ़्ते एक update।"),
    "recover": (PLAYER, "Sorry sir। Client को पहले design दिखा देते हैं, बाकी उसके बाद।"),
    "snap": (PLAYER, "<angry> तो आप खुद ही बना लो!"),
    "sorry": (PLAYER, "Sorry sir... दो दिन में हो जाएगा।"),
    "testing": (PLAYER, "Sir, बिना testing के demo crash होगा, और client चला जाएगा। तीस दिन में पक्का चलेगा।"),
    "drama": (PLAYER, "<angry> हर बार यही drama करते हो आप!"),
    "takeFifteen": (PLAYER, "ठीक है sir, पंद्रह दिन।"),
}


def speak(client, speaker, text, pace=1.0):
    """One line as sound: 16-bit samples at RATE."""
    error = None
    for model in MODELS:
        said = text if model == MODELS[0] else re.sub(r"<\w+>\s*|\[\w+\]\s*", "", text)
        try:
            audio = b"".join(client.text_to_speech.convert_stream(
                text=said, speaker=speaker, model=model, pace=pace, request_options={"timeout_in_seconds": 30, "max_retries": 1},
                language_code="hi-IN" if re.search(r"[\u0900-\u097f]", said) else "en-IN",
                output_audio_codec="linear16", speech_sample_rate=RATE))
            return np.frombuffer(audio[:len(audio) // 2 * 2], np.int16), model
        except Exception as problem:
            error = problem
    raise error


def finished(samples, quiet=350, lead=0.06, tail=0.3):
    """Ready to play: the silence before and after cut down to a breath, every line as loud as the others, and a soft
    start and end so that nothing clicks."""
    loud = np.flatnonzero(np.abs(samples.astype(np.int32)) > quiet)
    if not len(loud):
        return samples
    sound = samples[max(0, loud[0] - int(lead * RATE)):loud[-1] + int(tail * RATE)].astype(np.float64) / 32768
    speech = sound[np.abs(sound) > quiet / 32768]
    gain = LEVEL / max(1e-6, float(np.sqrt(np.mean(speech ** 2))))
    sound *= min(gain, 0.89 / float(np.abs(sound).max()))      # never so loud that it clips
    rise, fall = int(0.008 * RATE), int(0.08 * RATE)
    sound[:rise] *= np.linspace(0, 1, rise)
    sound[-fall:] *= np.linspace(1, 0, fall)
    return np.round(sound * 32767).astype(np.int16)


def mp3(samples):
    buffer = io.BytesIO()
    try:
        soundfile.write(buffer, samples, RATE, format="MP3", bitrate_mode="CONSTANT", compression_level=0.2)      # about 100 kbit/s: nothing of a voice is lost
    except TypeError:                                                                                                 # an older soundfile has no such setting
        buffer = io.BytesIO()
        soundfile.write(buffer, samples, RATE, format="MP3")
    return buffer.getvalue()


def main(names):
    global GUIDE
    if names[:1] == ["--guide"]:
        was, GUIDE = GUIDE, names[1]
        for name, (speaker, text) in LINES.items():
            if speaker == was:
                LINES[name] = (GUIDE, text)
        PACE[GUIDE] = PACE.pop(was, 1.0)
        names = [name for name, (speaker, _) in LINES.items() if speaker == GUIDE]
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
        samples, model = speak(client, speaker, text, PACE.get(speaker, 1.0))
        samples = finished(samples)
        sound = mp3(samples)
        (OUT / f"{name}.mp3").write_bytes(sound)
        lengths[name] = round(len(samples) / RATE, 2)
        print(f"{name:7} {lengths[name]:5.2f} s  {len(sound) // 1024:3} KB  {speaker}  {model}")
    LENGTHS.write_text(json.dumps({name: lengths[name] for name in LINES if name in lengths}, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
