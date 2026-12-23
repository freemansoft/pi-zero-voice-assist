# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""When a request starts and ends. A block here is its level in decibels."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import listening  # noqa: E402
from listening import END_SILENCE, MARGIN, MAX_RECORD, PHRASE, WAIT_FOR_SPEECH, blocks  # noqa: E402

QUIET, VOICE = -80, -45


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
        self.assertEqual(self.record([QUIET] * 15 + [VOICE] * 6 + [QUIET] * (END_SILENCE - 1) + [VOICE] * 6).count(VOICE), 12)

    def test_end_of_the_phrase_is_not_a_request(self):
        self.assertIsNone(self.record([VOICE] * 4))
        self.assertEqual(self.mic.reads, WAIT_FOR_SPEECH + 1)

    def test_a_knock_is_not_a_request(self):
        self.assertIsNone(self.record([QUIET] * 20 + [VOICE]))

    def test_late_request_still_gets_the_full_length(self):
        long = self.record([QUIET] * 45 + [VOICE] * 500)
        self.assertEqual(len(long), MAX_RECORD)
        self.assertEqual(long.count(VOICE), MAX_RECORD - MARGIN)

    def test_noisy_room_still_ends(self):
        noisy = [(b"", l) for l in [-56, -58] * 20 + [VOICE] * 10]
        self.assertIsNotNone(self.record([-57] * 15 + [VOICE] * 12 + [-56, -58] * 20, noisy))
        self.assertLess(self.mic.reads, 15 + 12 + END_SILENCE + 1)


class WaitForStartTest(unittest.TestCase):
    def wait(self, states, wake=None, busy=lambda: False):
        self.mic = FakeMic([])
        return listening.wait_for_start(self.mic, FakeButton(states), wake, level, busy)

    def test_button(self):
        self.assertIsNone(self.wait([False, False, True]))
        self.assertEqual(self.mic.reads, 3)

    def test_button_still_held_from_last_time_does_not_count(self):
        self.wait([True, True, False, True])
        self.assertEqual(self.mic.reads, 4)

    def test_wake_phrase(self):
        self.assertEqual(len(self.wait([False], FakeWake(at=7))), 7)

    def test_own_voice_is_ignored(self):
        busy = iter([True] * 5 + [False] * 99)
        wake = FakeWake(at=3)
        self.assertEqual(len(self.wait([False], wake, lambda: next(busy))), 3)
        self.assertEqual((self.mic.reads, wake.resets), (8, 2))


class RecordWhileHeldTest(unittest.TestCase):
    def test_stops_after_release_and_at_the_limit(self):
        tail = listening.RELEASE_TAIL
        self.assertEqual(len(recorded(listening.record_while_held(FakeMic([]), FakeButton([True] * 10 + [False])))), 10 + tail)
        self.assertEqual(len(recorded(listening.record_while_held(FakeMic([]), FakeButton([True])))), MAX_RECORD)

    def test_limit_is_ten_seconds(self):
        self.assertEqual(blocks(10) * listening.BLOCK_BYTES, 10 * 32000)


if __name__ == "__main__":
    unittest.main()
