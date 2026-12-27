"""Leaving out speech that is much quieter than the player's: a television, someone in the next room.

It learns how loud the player is from what they have said on this call, and keeps only that one number. Nothing about
the voice itself is measured or saved. When in doubt it lets speech through: being ignored is worse than one stray word.
"""
import collections

import numpy as np

QUIETER_DB = 16      # one player's own answers differ by up to 11 dB in 275 saved ones (27 December 2026), so only what is well below that is left out
LEARN_S = 3          # this much speech before anything is left out
WINDOW_S = 0.5       # a word has quiet syllables, so a frame is as loud as the loudest moment of the last half second
GIVE_UP_S = 5        # after this much speech left out with none let through, they have probably moved away from the microphone: start learning again


def loudness(frame):
    """In dB below the loudest a microphone can record."""
    sound = np.frombuffer(frame, np.int16).astype(np.float32) / 32768
    return 20 * float(np.log10(np.sqrt((sound ** 2).mean()) + 1e-6)) if len(sound) else -120.0


def near(speech, frame_ms):
    """speech(frame) gives 1 for any human voice. The function returned gives 1 only when it may be the player's."""
    recent = collections.deque(maxlen=max(1, round(WINDOW_S * 1000 / frame_ms)))
    player = collections.deque(maxlen=round(20_000 / frame_ms))      # their last 20 seconds of speech
    state = {"ignored": 0}

    def heard(frame):
        level = loudness(frame)
        recent.append(level)
        if not speech(frame):
            return 0
        if len(player) * frame_ms >= LEARN_S * 1000 and max(recent) < np.percentile(player, 75) - QUIETER_DB:
            state["ignored"] += frame_ms
            if state["ignored"] < GIVE_UP_S * 1000:
                return 0
            player.clear()
        state["ignored"] = 0
        player.append(level)
        return 1

    return heard
