# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The wake phrase detector. Needs the environment from scripts/install-downloads.sh."""
import numpy as np
from pymicro_wakeword import MicroWakeWord, MicroWakeWordFeatures, Model

from phrases import Phrase

GAIN = 20  # the Voice HAT's microphones are very quiet


class WakeWord:
    def __init__(self, phrase: Phrase):
        self.word = MicroWakeWord.from_builtin(Model(phrase.model))
        self.word.probability_cutoff = phrase.cutoff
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
