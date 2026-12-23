# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The "Hey Jarvis" detector. Needs the environment from scripts/install-packages.sh."""
import re

import numpy as np
from pymicro_wakeword import MicroWakeWord, MicroWakeWordFeatures, Model

PHRASE = "Hey Jarvis"

# In a live trial, 0.5 heard 14 of 15 tries at up to across the room, and 0.97
# (the model's default) heard 12. Raise it if the assistant wakes by mistake.
CUTOFF = 0.5
GAIN = 20  # the Voice HAT's microphones are very quiet


class WakeWord:
    def __init__(self, cutoff: float = CUTOFF):
        self.word = MicroWakeWord.from_builtin(Model.HEY_JARVIS)
        self.word.probability_cutoff = cutoff
        self.features = MicroWakeWordFeatures()

    def heard(self, block: bytes) -> bool:
        """Take the next block of audio. True if the phrase has just been said."""
        raw = np.frombuffer(block, np.int16).astype(np.int32)
        louder = np.clip((raw - int(raw.mean())) * GAIN, -32768, 32767).astype(np.int16)
        # A list, so that every part of the block reaches the detector.
        return any([self.word.process_streaming(f) for f in self.features.process_streaming(louder.tobytes())])

    def reset(self) -> None:
        """Forget the audio so far."""
        self.word.reset()
        self.features.reset()


def level(block: bytes) -> float:
    """Loudness in decibels below full scale, ignoring any constant offset."""
    return 20 * float(np.log10(max(1.0, np.frombuffer(block, np.int16).std()) / 32768))


def without_phrase(text: str) -> str:
    """Remove the wake phrase, as Whisper may spell it, from the start of a request."""
    return re.sub(r"^\W*(?:(?:hey|hay|he|hi|they|a|okay)\W+)?j[aeiou]+r?[vb][aeiou]+r?[sc]e?\b\W*", "", text, flags=re.IGNORECASE)
