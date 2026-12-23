# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The wake phrases, and removing them from a request."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "voice"))
from phrases import DEFAULT, PHRASES  # noqa: E402

try:
    import wake
except ImportError:
    wake = None

# Mostly what Whisper on the Pi made of them.
SPELLINGS = {
    "jarvis": ["Hey Jarvis, ", "They Jarvis, ", "He Jarvis. ", "Hey Jiebers, ", "hey, Jervis ", "Jarvis, "],
    "nabu": ["Okay Nabu, ", "Ok Naboo, ", "Oknebhu, ", "Oknebou, ", "O.K. Naboo. ", "Okay, now, ", "Ok, Naboo, ",
             "Okay, now, uh, "],
    "mycroft": ["Hey Mycroft, ", "Hey Microft, ", "Hey my craft, ", "A-microft. ", "Hey Microst, ", "A-micropped, "],
    "alexa": ["Alexa, ", "Hey Alexa. ", "alexa "],
}


class RemovePhraseTest(unittest.TestCase):
    def test_phrase_is_removed_however_whisper_spells_it(self):
        self.assertEqual(set(SPELLINGS), set(PHRASES))
        for name, spellings in SPELLINGS.items():
            for start in spellings:
                with self.subTest(start):
                    self.assertEqual(PHRASES[name].remove_from(start + "stop."), "stop.")
                    self.assertEqual(PHRASES[name].remove_from(start), "")

    def test_other_words_are_kept(self):
        for phrase in PHRASES.values():
            for text in ("Stop.", "Set a timer.", "Hey, what time is it?", "Jobs are hard to find.", "Who is Jarvis?",
                         "Now stop.", "Okay, stop.", "Nobody is home.", "Never mind.", "My lights are on.",
                         "Microphone test.", "Alexander who?", "Nova Scotia weather.", "Naive question.", "Who is Alexa?"):
                with self.subTest(phrase=phrase.words, text=text):
                    self.assertEqual(phrase.remove_from(text), text)

    def test_names(self):
        self.assertIn(DEFAULT, PHRASES)
        listed = re.search(r"--wake-phrase NAME +listen for (.*)", (ROOT / "scripts/install-service.sh").read_text())[1]
        self.assertEqual(set(re.findall(r"\w+", listed)) - {"or"}, set(PHRASES))


@unittest.skipUnless(wake, "the wake word packages are not installed")
class DetectorTest(unittest.TestCase):
    def test_every_phrase_has_a_model_and_ignores_silence(self):
        for phrase in PHRASES.values():
            detector = wake.WakeWord(phrase)
            self.assertFalse(any([detector.heard(bytes(2560)) for _ in range(20)]), phrase.words)


if __name__ == "__main__":
    unittest.main()
