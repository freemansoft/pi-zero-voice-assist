# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""When a request starts and ends. A block here is its level in decibels."""
import array
import math
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import listening  # noqa: E402
from listening import EARLY, END_SILENCE, KEEP, MARGIN, MAX_RECORD, PHRASE, SPEECH, WAIT_FOR_SPEECH, blocks  # noqa: E402

QUIET, VOICE = -80, -45


def setUpModule():
    quiet = mock.patch("listening.print", create=True)
    quiet.start()
    unittest.addModuleCleanup(quiet.stop)


def level(block):
    return int(block)


class FakeMic:
    """Plays levels, then quiet for ever. Blocks are fixed-width text."""

    def __init__(self, levels):
        self.levels = list(levels)
        self.reads = 0

    def read(self):
        self.reads += 1
        return f"{self.levels.pop(0) if self.levels else QUIET:4}".encode()


class FakeButton:
    def __init__(self, states):
        self.states = list(states)

    @property
    def is_pressed(self):
        return self.states.pop(0) if len(self.states) > 1 else self.states[0]


class FakeWake:
    def __init__(self, at):
        self.at, self.count, self.resets = at, 0, 0

    def heard(self, _):
        self.count += 1
        return self.count == self.at

    def reset(self):
        self.resets += 1


def recorded(pcm):
    return [int(pcm[i:i + 4]) for i in range(0, len(pcm), 4)]


class RecordUntilQuietTest(unittest.TestCase):
    recent = [(f"{l:4}".encode(), l) for l in [QUIET] * 40 + [VOICE] * 10]

    def record(self, levels, recent=None):
        self.mic = FakeMic(levels)
        pcm = listening.record_until_quiet(self.mic, level, recent or self.recent)
        return None if pcm is None else recorded(pcm)

    def test_request_after_a_pause_leaves_out_the_phrase(self):
        self.assertEqual(self.record([QUIET] * 15 + [VOICE] * 12),
                         [QUIET] * MARGIN + [VOICE] * 12 + [QUIET] * MARGIN)
        self.assertEqual(self.mic.reads, 15 + 12 + END_SILENCE)

    def test_request_in_one_breath_keeps_every_word(self):
        self.assertEqual(self.record([VOICE] * 12), [QUIET] * (PHRASE - 10) + [VOICE] * 22 + [QUIET] * MARGIN)

    def test_short_pause_does_not_end_the_request(self):
        for said in (6, 30):
            for quiet, heard in ((END_SILENCE - 1, said + 6), (END_SILENCE, said)):
                with self.subTest(said=said, quiet=quiet):
                    self.assertEqual(self.record([QUIET] * 15 + [VOICE] * said + [QUIET] * quiet + [VOICE] * 6).count(VOICE), heard)

    def test_short_noises_do_not_keep_it_listening(self):
        """But they are kept, in case one was a short word. SPEECH loud blocks count as more talking."""
        said = [QUIET] * 15 + [VOICE] * 6
        for size in range(1, SPEECH + 1):
            with self.subTest(size=size):
                heard = self.record(said + ([QUIET] * 10 + [VOICE] * size) * 5)
                self.assertEqual(heard.count(VOICE), 6 + size * (5 if size >= SPEECH else 2))
                extra = self.mic.reads - len(said) - END_SILENCE
                if size >= SPEECH:
                    self.assertEqual(extra, 5 * (10 + size))
                else:
                    self.assertLess(extra, MARGIN)  # which it waits after a noise, so as not to cut a word short

    def test_a_noise_just_before_the_end_is_not_cut_short(self):
        heard = self.record([QUIET] * 15 + [VOICE] * 6 + [QUIET] * (END_SILENCE - 2) + [VOICE])
        self.assertEqual(heard[-MARGIN - 1:], [VOICE] + [QUIET] * MARGIN)
        self.assertEqual(self.mic.reads, 21 + END_SILENCE - 1 + MARGIN)

    def test_short_noises_are_logged(self):
        with mock.patch("listening.print") as shown:
            self.record([QUIET] * 15 + [VOICE] * 6 + [QUIET] * 10 + [VOICE] * 2)
        self.assertIn("Short noises in that: 0.2 s", [c.args[0] for c in shown.call_args_list])

    def test_the_middle_of_a_long_pause_is_left_out(self):
        """The quiet blocks here are numbered, to see which are kept."""
        for pause in (0, 2 * KEEP, 2 * KEEP + 1, END_SILENCE - 1):
            quiet = [-100 - i for i in range(pause)]
            with self.subTest(pause=pause):
                kept = quiet if pause <= 2 * KEEP else quiet[:KEEP] + quiet[-KEEP:]
                self.assertEqual(self.record([QUIET] * 15 + [VOICE] * 6 + quiet + [VOICE] * 6),
                                 [QUIET] * MARGIN + [VOICE] * 6 + kept + [VOICE] * 6 + [QUIET] * MARGIN)

    def test_several_long_pauses(self):
        for start in ([QUIET] * 15, []):  # without the wake phrase, and with it
            heard = self.record(start + ([VOICE] * 6 + [QUIET] * 15) * 3 + [VOICE] * 6)
            self.assertEqual(heard.count(VOICE), 24 if start else 34)
            self.assertEqual(heard[-(MARGIN + 6 + 2 * KEEP + 6):], [VOICE] * 6 + [QUIET] * 2 * KEEP + [VOICE] * 6 + [QUIET] * MARGIN)

    def test_levels_are_logged(self):
        with mock.patch("listening.print") as shown:
            self.record([QUIET] * 15 + [VOICE] * 12 + [-70] * 5)
        self.assertEqual(shown.call_args.args[0], "Stopped after 2.0 s of quiet, at up to -70 dB. Speech is above -66 dB")

    def test_end_of_the_phrase_is_not_a_request(self):
        self.assertIsNone(self.record([VOICE] * 4))
        self.assertEqual(self.mic.reads, WAIT_FOR_SPEECH + 1)

    def test_a_knock_is_not_a_request(self):
        self.assertIsNone(self.record([QUIET] * 20 + [VOICE]))

    def test_late_request_still_gets_the_full_length(self):
        long = self.record([QUIET] * 45 + [VOICE] * 500)
        self.assertEqual(len(long), MAX_RECORD)
        self.assertEqual(long.count(VOICE), MAX_RECORD - MARGIN)

    def test_cancelling_stops_at_once(self):
        for record in (lambda mic, cancelled: listening.record_until_quiet(mic, level, self.recent, cancelled),
                       lambda mic, cancelled: listening.record_after_press(mic, FakeButton([True, False]), level, self.recent, cancelled)):
            mic = FakeMic([QUIET] * 5 + [VOICE] * 100)
            self.assertIsNone(record(mic, lambda: mic.reads == 20))
            self.assertEqual(mic.reads, 20)

    @staticmethod
    def head_start(begin, drop=lambda: None):
        return mock.Mock(after=EARLY, begin=begin, drop=drop)

    def early(self, levels, record=None):
        """What is returned, and what was given to early() before that."""
        given, self.mic = [], FakeMic(levels)
        record = record or (lambda **options: listening.record_until_quiet(self.mic, level, self.recent, **options))
        pcm = record(early=self.head_start(lambda guess: given.append((self.mic.reads, guess))))
        return pcm, given

    def test_early_audio_is_what_is_returned(self):
        self.assertGreaterEqual(EARLY, MARGIN)
        self.assertLess(EARLY, END_SILENCE)
        for levels in ([QUIET] * 15 + [VOICE] * 6, [VOICE] * 12, [QUIET] * 15 + [VOICE] * 40):
            pcm, given = self.early(levels)
            self.assertEqual(given, [(len(levels) + EARLY, pcm)])

    def test_early_again_after_a_pause(self):
        pcm, given = self.early([QUIET] * 15 + [VOICE] * 6 + [QUIET] * (EARLY + 2) + [VOICE] * 6)
        self.assertEqual(len(given), 2)
        self.assertNotEqual(given[0][1], pcm)
        self.assertEqual(given[1][1], pcm)

    def test_early_audio_leaves_out_pauses_too(self):
        for levels in ([QUIET] * 15 + [VOICE] * 6 + [QUIET] * 20 + [VOICE] * 6, [VOICE] * 6 + [QUIET] * 20 + [VOICE] * 6):
            pcm, given = self.early(levels)
            self.assertEqual(given[-1][1], pcm)

    def test_early_audio_has_short_noises_too(self):
        pcm, given = self.early([QUIET] * 15 + [VOICE] * 6 + [QUIET] * 10 + [VOICE])
        self.assertEqual(given[-1][1], pcm)

    def test_early_is_tried_until_it_is_not_busy(self):
        levels, tries = [QUIET] * 15 + [VOICE] * 6, []
        mic = FakeMic(levels)

        def early(guess):
            tries.append((mic.reads, guess))
            return len(tries) == 4
        pcm = listening.record_until_quiet(mic, level, self.recent, early=self.head_start(early))
        self.assertEqual(tries, [(len(levels) + EARLY + i, pcm) for i in range(4)])

    def test_busy_when_the_speaker_carries_on(self):
        levels = [QUIET] * 15 + [VOICE] * 6 + [QUIET] * (EARLY + 2) + [VOICE] * 6
        mic, tries = FakeMic(levels), []
        listening.record_until_quiet(mic, level, self.recent, early=self.head_start(lambda guess: tries.append(mic.reads) or False))
        self.assertEqual([t for t in tries if t <= len(levels)], [21 + EARLY + i for i in range(3)])
        self.assertEqual(min(t for t in tries if t > len(levels)), len(levels) + EARLY)

    def test_dropped_when_the_speaker_carries_on(self):
        for pause, calls in ((EARLY + 2, ["begin", "drop", "begin"]), (EARLY - 1, ["begin"])):
            mic, seen = FakeMic([QUIET] * 15 + [VOICE] * 6 + [QUIET] * pause + [VOICE] * 6), []
            listening.record_until_quiet(mic, level, self.recent, early=self.head_start(
                lambda _: seen.append("begin"), lambda: seen.append("drop")))
            self.assertEqual(seen, calls)

    def test_a_shorter_pause_is_not_early(self):
        self.assertEqual(len(self.early([QUIET] * 15 + [VOICE] * 6 + [QUIET] * (EARLY - 1) + [VOICE] * 6)[1]), 1)

    def test_early_after_a_tap(self):
        pcm, given = self.early([QUIET] * 15 + [VOICE] * 12, lambda **options: listening.record_after_press(
            self.mic, FakeButton([False]), level, self.recent, **options))
        self.assertEqual([guess for _, guess in given], [pcm])

    def test_never_early_without_a_wait(self):
        self.assertEqual(self.early([]), (None, []))
        self.assertEqual(self.early([VOICE] * 500)[1], [])
        held = self.early([VOICE] * 20, lambda **options: listening.record_after_press(
            self.mic, FakeButton([True] * 40 + [False]), level, self.recent, **options))
        self.assertEqual(held[1], [])

    def test_pauses_are_logged(self):
        with mock.patch("listening.print") as shown:
            self.record([QUIET] * 15 + [VOICE] * 6 + [QUIET] * 10 + [VOICE] * 6 + [QUIET] * 2 + [VOICE])
        self.assertEqual([c.args[0] for c in shown.call_args_list if "pause" in c.args[0]], ["Carried on after a pause of 0.8 s", "Left out 0.3 s of pauses"])

    def test_noisy_room_still_ends(self):
        noisy = [(b"", l) for l in [-56, -58] * 20 + [VOICE] * 10]
        self.assertIsNotNone(self.record([-57] * 15 + [VOICE] * 12 + [-56, -58] * 20, noisy))
        self.assertLess(self.mic.reads, 15 + 12 + END_SILENCE + 1)


class WaitForStartTest(unittest.TestCase):
    def wait(self, press_at=(), wake=None, busy=lambda: False, before=False):
        """press_at has the reads during which the button is pressed."""
        pressed = threading.Event()
        if before:
            pressed.set()
        mic = self.mic = FakeMic([])
        read = mic.read

        def read_and_press():
            block = read()
            if mic.reads in press_at:
                pressed.set()
            return block
        mic.read = read_and_press
        return listening.wait_for_start(mic, pressed, wake, level, busy)

    def test_button(self):
        by_button, recent = self.wait([7])
        self.assertEqual((by_button, len(recent), self.mic.reads), (True, 7, 7))

    def test_early_press_waits_to_hear_the_room(self):
        self.assertTrue(self.wait([], before=True)[0])
        self.assertEqual(self.mic.reads, listening.SETTLE)

    def test_wake_phrase(self):
        by_button, recent = self.wait(wake=FakeWake(at=7))
        self.assertEqual((by_button, len(recent)), (False, 7))

    def test_own_voice_is_ignored(self):
        busy = iter([True] * 5 + [False] * 99)
        wake = FakeWake(at=3)
        by_button, recent = self.wait([], wake, lambda: next(busy))
        self.assertEqual((by_button, len(recent)), (False, 3))
        self.assertEqual((self.mic.reads, wake.resets), (8, 2))


class RecordAnswerTest(unittest.TestCase):
    CLICK = -50  # as the microphone is turned on

    def record(self, levels, cancelled=lambda: False):
        self.mic = FakeMic([self.CLICK] * 2 + levels)
        pcm = listening.record_answer(self.mic, level, [(b"", QUIET)] * 40 + [(b"", VOICE)] * 10, cancelled)
        return None if pcm is None else recorded(pcm)

    def test_answer(self):
        self.assertEqual(self.record([QUIET] * 15 + [VOICE] * 6), [QUIET] * MARGIN + [VOICE] * 6 + [QUIET] * MARGIN)

    def test_quick_answer_is_kept_without_the_click(self):
        answer = self.record([QUIET] * 2 + [VOICE] * 6)
        self.assertEqual((answer.count(VOICE), answer.count(self.CLICK)), (6, 0))

    def test_nobody_answers(self):
        self.assertIsNone(self.record([]))
        self.assertEqual(self.mic.reads, listening.MIC_START + WAIT_FOR_SPEECH + 1)

    def test_cancelling(self):
        self.assertIsNone(self.record([VOICE] * 6, lambda: True))


class RecordAfterPressTest(unittest.TestCase):
    CLICK = -30

    def record(self, held, levels, room=QUIET):
        self.mic = FakeMic(levels)
        recent = [(b"", room)] * 40
        pcm = listening.record_after_press(self.mic, FakeButton([True] * held + [False]), level, recent)
        return None if pcm is None else recorded(pcm)

    def test_hold_stops_after_release_and_at_the_limit(self):
        self.assertEqual(len(self.record(30, [])), 30 + listening.RELEASE_TAIL)
        self.assertEqual(len(self.record(500, [])), MAX_RECORD)

    def test_tap_then_speak(self):
        tap = [self.CLICK, QUIET, self.CLICK]
        self.assertEqual(self.record(3, tap + [QUIET] * 15 + [VOICE] * 12),
                         [QUIET] * MARGIN + [VOICE] * 12 + [QUIET] * MARGIN)
        self.assertEqual(self.mic.reads, 3 + 15 + 12 + END_SILENCE)

    def test_very_quick_tap(self):
        self.assertEqual(self.record(0, [self.CLICK] + [QUIET] * 10 + [VOICE] * 12).count(VOICE), 12)

    def test_tap_and_silence(self):
        self.assertIsNone(self.record(3, [self.CLICK, QUIET, self.CLICK, self.CLICK]))
        self.assertEqual(self.mic.reads, 3 + WAIT_FOR_SPEECH + 1)

    def test_speaking_straight_after_a_tap(self):
        self.assertEqual(self.record(2, [self.CLICK] * 2 + [VOICE] * 14).count(VOICE), 14)

    def test_short_word_during_a_short_hold(self):
        held = listening.TAP - 1
        words = [self.CLICK] + [QUIET] * 2 + [VOICE] * (held - 5) + [QUIET, self.CLICK]
        self.assertEqual(self.record(held, words).count(VOICE), held - 5)
        self.assertLess(self.mic.reads, held + END_SILENCE + 1)

    def test_speaking_on_past_a_short_hold(self):
        self.assertEqual(self.record(8, [self.CLICK, QUIET] + [VOICE] * 25).count(VOICE), 25)

    def test_a_loud_knock_does_not_hide_the_voice(self):
        for knock in ([-12], [-12, -15]):
            heard = self.record(3, [self.CLICK, QUIET, self.CLICK] + [QUIET] * 8 + knock + [QUIET] * 5 + [VOICE] * 20)
            self.assertEqual(heard.count(VOICE), 20)

    def test_short_word_straight_after_a_tap(self):
        self.assertIsNotNone(self.record(3, [self.CLICK, QUIET, self.CLICK] + [QUIET] * 2 + [VOICE] * 3))

    def test_noisy_room(self):
        noise = [-57, -52] * 60
        self.assertIsNone(self.record(3, noise, room=-57))
        self.assertIsNotNone(self.record(3, noise[:20] + [VOICE] * 12 + noise, room=-57))
        self.assertLess(self.mic.reads, 3 + 20 + 12 + END_SILENCE + 1)

    def test_level(self):
        block = array.array("h", [1000, 1000, 1000, 1000, -800, -800, -800, -800] * 160).tobytes()
        self.assertAlmostEqual(listening.level(block), 20 * math.log10(900 / 32768), places=3)
        self.assertLess(listening.level(bytes(2560)), -90)

    def test_limit_is_ten_seconds(self):
        self.assertEqual(blocks(10) * listening.BLOCK_BYTES, 10 * 32000)


if __name__ == "__main__":
    unittest.main()
