# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
import io
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import Future
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import speech  # noqa: E402

SENTENCE = SimpleNamespace(sample_rate=16000, audio_int16_bytes=b"\1\0" * 10)


class FakePiper:
    def __init__(self, *sentences):
        self.sentences = sentences

    def synthesize(self, _):
        for item in self.sentences:
            if isinstance(item, Exception):
                raise item
            yield item


class SpeechTest(unittest.TestCase):
    def speak(self, piper, player_status=0, rhvoice=RuntimeError("not installed"), text="Hello."):
        speech.stopped.clear()
        self.addCleanup(speech.stopped.clear)
        player = mock.Mock(returncode=player_status)
        with mock.patch.object(speech, "piper", piper), \
                mock.patch.object(speech.subprocess, "Popen", return_value=player) as popen, \
                mock.patch.object(speech, "speak_with_flite") as flite, \
                mock.patch.object(speech, "make_with_rhvoice", side_effect=rhvoice), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            speech.speak(text)
        return popen.call_count, player.stdin.write.call_count, flite.call_count

    def test_sentences_share_one_player(self):
        self.assertEqual(self.speak(FakePiper(SENTENCE), text="One. Two."), (1, 2, 0))
        self.assertEqual(self.speak(FakePiper(SENTENCE, SENTENCE)), (1, 1, 0))  # when Piper finds two in a piece

    def test_long_sentences_are_split_at_commas(self):
        self.assertEqual(speech.pieces("Today is Wednesday, December 23. The light is on, and I am well."),
                         ["Today is Wednesday,", "December 23.", "The light is on, and I am well."])
        self.assertEqual(speech.pieces("The moon is Earth's only natural satellite, and its gravity causes tides, too."),
                         ["The moon is Earth's only natural satellite,", "and its gravity causes tides, too."])
        self.assertEqual(speech.pieces("No commas " * 10), [("No commas " * 10).strip()])
        self.assertEqual(speech.pieces("It is 3.5 degrees."), ["It is 3.5 degrees."])
        self.assertEqual(speech.pieces(" "), [])

    def test_long_phrases_are_split_for_piper(self):
        self.assertEqual(speech.phrases("lakes, French colonial buildings and landmarks such as the Ho Chi Minh Mausoleum and Temple of Literature."),
                         ["lakes, French colonial buildings and landmarks", "such as the Ho Chi Minh Mausoleum and Temple of Literature."])
        for whole in ("It is in the park.", "x" * 100, "to " + "x" * 80, "x" * 80 + " to it."):
            self.assertEqual(speech.phrases(whole), [whole])
        long = "The river runs from the hills to the sea and past the town in which many people work with boats " * 3
        self.assertEqual(" ".join(speech.phrases(long.strip())), long.strip())
        self.assertLessEqual(max(map(len, speech.phrases(long.strip()))), speech.LONG_PHRASE)

        said = []
        piper = SimpleNamespace(synthesize=lambda phrase: said.append(phrase) or [SENTENCE])
        text = "Paris is a small city in Georgia that serves as the county seat of Lamar County."
        self.assertEqual(self.speak(piper, text=text), (1, 3, 0))
        self.assertEqual(" ".join(said), text)

    @staticmethod
    def for_piper(text):
        """How it is split, if each letter is one sound and each figure is ten."""
        piper = SimpleNamespace(phonemize=lambda phrase: [list(phrase) + [""] * 9 * sum(c.isdigit() for c in phrase)])
        with mock.patch.object(speech, "piper", piper):
            return speech.for_piper(text)

    def test_piper_starts_with_a_short_phrase(self):
        for split in (["The largest planet", "in the solar system is Jupiter."],
                      ["The capital of France", "is the old city of Paris."],
                      ["It has a header that is", "(on most of the boards) quite long."],
                      ["A Raspberry Pi", "has lots of GPIO pins", "on its big header."]):
            self.assertEqual(self.for_piper(" ".join(split)), split)

    def test_the_time_to_start_includes_the_splitting(self):
        piper = SimpleNamespace(phonemize=lambda _: speech.time.sleep(0.05) or [[]], synthesize=lambda _: [SENTENCE])
        self.speak(piper, text="Hi.")
        self.assertGreaterEqual(speech.started_after, 0.05)

    def test_the_next_phrase_must_be_ready_in_time(self):
        self.assertEqual(self.for_piper("The tall Eiffel Tower was completed in 1889."), ["The tall Eiffel Tower was completed", "in 1889."])
        self.assertEqual(self.for_piper("The old tower was 1234567 inches tall then."), ["The old tower was 1234567 inches tall then."])

    def test_some_phrases_are_left_whole(self):
        for whole in ("It is 10:47 AM.", "", "I couldn't find that on Wikipedia.", "I really couldn't find that anywhere all day today.",
                      "Everybody knows quite well there is nothing."):
            self.assertEqual(self.for_piper(whole), [whole])

    def test_rhvoice_makes_a_piece_at_a_time(self):
        made = [(24000, b"\1\0"), (24000, b"\1\0")]
        self.assertEqual(self.speak(None, rhvoice=made, text="One. Two."), (1, 2, 0))

    def test_rhvoice_when_piper_fails(self):
        self.assertEqual(self.speak(FakePiper(RuntimeError("broken")), rhvoice=[(24000, b"\1\0")]), (1, 1, 0))

    def test_flite_option_skips_rhvoice(self):
        with mock.patch.object(speech, "rhvoice", False):
            self.assertEqual(self.speak(None, rhvoice=[(24000, b"\1\0")]), (0, 0, 1))

    def test_flite_when_piper_is_missing_or_fails(self):
        self.assertEqual(self.speak(None), (0, 0, 1))
        self.assertEqual(self.speak(FakePiper(RuntimeError("broken"))), (0, 0, 1))
        self.assertEqual(self.speak(FakePiper(SENTENCE), player_status=1), (1, 1, 1))

    def test_later_failure_does_not_repeat_what_was_said(self):
        def sentences(piece):
            if piece == "Two.":
                raise RuntimeError("broken")
            yield SENTENCE
        self.assertEqual(self.speak(SimpleNamespace(synthesize=sentences), text="One. Two."), (1, 1, 0))

    def test_piece_without_sound_is_skipped(self):
        def sentences(piece):
            return [] if piece == "..." else [SENTENCE]
        self.assertEqual(self.speak(SimpleNamespace(synthesize=sentences), text="One. ... Two."), (1, 2, 0))
        self.assertEqual(self.speak(FakePiper()), (0, 0, 1))

    def test_piper_makes_the_next_piece_while_one_is_played(self):
        made, last_made = [], threading.Event()

        def sentences(piece):
            made.append(piece)
            if len(made) == 3:
                last_made.set()
            yield SENTENCE
        player = mock.Mock(returncode=0)
        player.stdin.write.side_effect = lambda _: self.assertTrue(last_made.wait(5))  # as if playing the first
        speech.stopped.clear()
        with mock.patch.object(speech, "piper", SimpleNamespace(synthesize=sentences)), \
                mock.patch.object(speech.subprocess, "Popen", return_value=player), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as errors:
            speech.speak("One. Two. Three.")
        self.assertEqual((made, errors.getvalue()), (["One.", "Two.", "Three."], ""))

    def test_the_light_is_told_when_sound_starts_and_ends(self):
        for piper, expected in ((FakePiper(SENTENCE), ["start", "end"]), (None, ["end"])):  # None: only the fake Flite
            told = []
            with mock.patch.multiple(speech, on_start=lambda: told.append("start"), on_end=lambda: told.append("end")):
                self.speak(piper, text="One. Two.")
            self.assertEqual(told, expected)

    def test_stopping(self):
        """The rest is not said, and not by another voice either."""
        said = []

        def make(piece):
            said.append(piece)
            if len(said) == 1:
                speech.stop()  # before there is a player
            return 24000, b"\1\0"
        self.assertEqual(self.speak(None, rhvoice=make, text="One. Two. Three."), (0, 0, 0))

        def sentences(piece):
            if piece == "Two.":
                time.sleep(0.2)
                speech.stop()  # while the first is playing
            yield SENTENCE
        self.assertEqual(self.speak(SimpleNamespace(synthesize=sentences), player_status=1, text="One. Two. Three."), (1, 1, 0))
        self.assertIsNone(speech.player)
        speech.stop()  # when nothing is being said
        self.assertEqual(self.speak(FakePiper(SENTENCE), text="One. Two."), (1, 2, 0))

    def test_stopping_ends_a_real_player_at_once(self):
        popen = subprocess.Popen
        with mock.patch.object(speech.subprocess, "Popen", lambda _, **more: popen(["sleep", "20"], **more)), \
                redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as errors:
            start = time.monotonic()
            timer = threading.Timer(0.3, speech.stop)
            self.addCleanup(speech.stopped.clear)
            timer.start()
            self.assertTrue(speech.play([(16000, bytes(10**6))], 0))  # more than a pipe holds
        self.assertLess(time.monotonic() - start, 5)
        self.assertEqual((errors.getvalue(), "Stopped speaking" in out.getvalue()), ("", True))

    def test_stopping_does_not_wait_for_the_next_piece(self):
        self.addCleanup(speech.stopped.clear)
        slow = Future()
        threading.Timer(0.2, speech.stop).start()
        start = time.monotonic()
        self.assertEqual(list(speech.as_made([slow])), [])
        self.assertLess(time.monotonic() - start, 2)

    def test_piper_is_chosen_only_with_enough_memory(self):
        with tempfile.TemporaryDirectory() as folder:
            memory, model = Path(folder) / "meminfo", Path(folder) / "voice.onnx"
            with mock.patch.object(speech, "MEMORY_FILE", memory):
                self.assertFalse(speech.should_use_piper(model))  # unknown memory
                memory.write_text("MemTotal:  948304 kB\nMemFree:  1 kB\n")
                self.assertFalse(speech.should_use_piper(model))  # not installed
                model.touch()
                self.assertTrue(speech.should_use_piper(model))
                memory.write_text("MemTotal:  425400 kB\nMemFree:  1 kB\n")
                self.assertFalse(speech.should_use_piper(model))

    def test_missing_voice_is_not_fatal(self):
        with redirect_stdout(io.StringIO()) as out:
            speech.load_piper(Path("/nowhere/voice.onnx"))
        self.assertIsNone(speech.piper)
        self.assertIn("using RHVoice", out.getvalue())


if __name__ == "__main__":
    unittest.main()
