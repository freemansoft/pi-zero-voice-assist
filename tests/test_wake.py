# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Needs the wake word packages, so it is skipped where they are missing."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
try:
    import wake
except ImportError:
    wake = None


@unittest.skipUnless(wake, "the wake word packages are not installed")
class WithoutPhraseTest(unittest.TestCase):
    def test_phrase_is_removed_however_whisper_spells_it(self):
        for start in ("Hey Jarvis, ", "They Jarvis, ", "He Jarvis. ", "Hey Jiebers, ", "hey, Jervis ", "Jarvis, "):
            self.assertEqual(wake.without_phrase(start + "stop."), "stop.")
        self.assertEqual(wake.without_phrase("Hey Jarvis."), "")

    def test_other_words_are_kept(self):
        for text in ("Stop.", "Set a timer.", "Hey, what time is it?", "Jobs are hard to find.", "Who is Jarvis?"):
            self.assertEqual(wake.without_phrase(text), text)


if __name__ == "__main__":
    unittest.main()
