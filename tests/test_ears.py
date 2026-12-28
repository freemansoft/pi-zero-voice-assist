# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The ears, with files in place of the Pi's hardware PWM."""
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import ears  # noqa: E402


class EarsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.chip = Path(folder.name)
        self.log = []
        for patcher in (mock.patch("ears.time.sleep"), mock.patch("memory.size", lambda: "small" if self.small else "medium")):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.small = False

    def pwm(self):
        """Ears with hardware PWM. What they write is added to the log."""
        (self.chip / "export").touch()
        for name in ("pwm0", "pwm1"):
            (self.chip / name).mkdir()
            (self.chip / name / "enable").touch()
        made = ears.Ears(self.chip)
        made._write = lambda file, value: self.log.append((file.parent.name, file.name, value))
        return made

    def wiggle(self, made):
        self.assertTrue(made.wiggle())
        self.assertEqual(self.log, [])  # not before the reply has ended
        made.reply_ended().join(5)
        self.assertFalse(made.moving.locked())

    def pulses(self, channel):
        return [value / 1000 for name, file, value in self.log if (name, file) == (channel, "duty_cycle")]

    def test_nothing_moves_without_hardware_pwm(self):
        made = ears.Ears(self.chip)
        self.assertFalse(made.wiggle())
        self.assertIsNone(made.reply_ended())

    def test_a_small_pi_does_not_move_them(self):
        made, self.small = self.pwm(), True
        self.assertFalse(made.can_move())
        self.assertFalse(made.wiggle())
        self.assertIsNone(made.reply_ended())

    def test_they_move_once_and_only_when_asked(self):
        made = self.pwm()
        self.assertIsNone(made.reply_ended())
        self.wiggle(made)
        self.assertIsNone(made.reply_ended())

    def test_stopping_the_reply_stops_the_wiggle(self):
        made = self.pwm()
        made.wiggle()
        self.assertIsNone(made.reply_ended(stopped=True))
        self.assertIsNone(made.reply_ended())  # nor after the next reply
        self.assertEqual(self.log, [])

    def test_both_ears_go_the_same_way(self):
        self.wiggle(self.pwm())
        servo4, servo2 = self.pulses("pwm0"), self.pulses("pwm1")
        self.assertEqual({round(a + b) for a, b in zip(servo4, servo2)}, {2 * ears.MIDDLE_US})
        # Back is a longer pulse for servo 4, and comes first.
        self.assertGreater(servo4[1], ears.MIDDLE_US)
        self.assertEqual((servo4[0], servo4[-1]), (ears.MIDDLE_US, ears.MIDDLE_US))

    def test_pulses_stay_in_the_range_that_was_tried(self):
        self.assertLessEqual(max(map(abs, ears.WIGGLE)), 1)
        self.wiggle(self.pwm())
        for channel in ("pwm0", "pwm1"):
            pulses = self.pulses(channel)
            self.assertGreaterEqual(min(pulses), 600)
            self.assertLessEqual(max(pulses), 2400)
            fastest = ears.QUARTER_US * ears.STEP_S / ears.QUARTER_S
            self.assertLessEqual(max(abs(b - a) for a, b in zip(pulses, pulses[1:])), fastest * 1.1)

    def test_the_signal_is_only_on_while_they_move(self):
        self.wiggle(self.pwm())
        for channel in ("pwm0", "pwm1"):
            self.assertEqual([entry[2] for entry in self.log if entry[:2] == (channel, "enable")], [1, 0])
        self.assertEqual([entry[1:] for entry in self.log[-2:]], [("enable", 0)] * 2)

    def test_a_failure_turns_the_signal_off(self):
        made = self.pwm()
        write = made._write

        def fail(file, value):
            write(file, value)
            if len(self.pulses("pwm0")) == 5:
                raise OSError("broken")
        made._write = fail
        with mock.patch("ears.print", create=True) as said:
            self.wiggle(made)
        self.assertIn("broken", said.call_args.args[0])
        self.assertFalse(made.moving.locked())

    def test_asking_twice_moves_them_once(self):
        made, carry_on = self.pwm(), threading.Event()
        with mock.patch.object(made, "_on", side_effect=lambda: carry_on.wait(5)) as on:
            made.wiggle()
            first = made.reply_ended()
            made.wiggle()
            self.assertIsNone(made.reply_ended())  # still busy
            carry_on.set()
            first.join(5)
        self.assertEqual(on.call_count, 1)


if __name__ == "__main__":
    unittest.main()
