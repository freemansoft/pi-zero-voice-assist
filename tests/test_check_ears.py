# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The check for the ears, with files in place of the Pi's hardware PWM."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "voice")]
import check_ears  # noqa: E402
import ears  # noqa: E402


class CheckEarsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.chip = Path(folder.name)
        self.log = []
        (self.chip / "export").touch()
        for name in ("pwm0", "pwm1"):
            (self.chip / name).mkdir()
            (self.chip / name / "enable").touch()

    def run_check(self, what, power=0, enter=lambda _: "", broken=False):
        """The exit code, and what it said. `power` is one answer, or one for each time that it asks."""
        def write(file, value):
            if broken:
                raise OSError("broken")
            self.log.append((file.parent.name, file.name, value))
        said = io.StringIO()
        answers = mock.Mock(side_effect=power) if isinstance(power, list) else mock.Mock(return_value=power)
        with mock.patch.object(check_ears, "Ears", lambda numbers: ears.Ears(self.chip, numbers)), \
                mock.patch.object(ears.Ears, "_write", staticmethod(write)), \
                mock.patch("ears.time.sleep"), mock.patch("ears.small_system", lambda: False), \
                mock.patch.object(check_ears, "power", answers), mock.patch("builtins.input", enter), \
                mock.patch.object(check_ears.signal, "signal"), mock.patch.object(sys, "argv", ["check_ears.py", what]), \
                contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            return check_ears.main(), said.getvalue()

    def pulses(self):
        return {value for _, file, value in self.log if file == "duty_cycle"}

    def enables(self):
        return [(name, value) for name, file, value in self.log if file == "enable"]

    def test_center_holds_both_in_the_middle_until_enter(self):
        seen = []
        code, _ = self.run_check("center", enter=lambda _: seen.extend(self.enables()))
        self.assertEqual((code, seen), (0, [("pwm0", 1), ("pwm1", 1)]))
        self.assertEqual(self.pulses(), {ears.MIDDLE_US * 1000})
        self.assertEqual(self.enables()[2:], [("pwm0", 0), ("pwm1", 0)])

    def test_stopping_early_turns_the_signal_off(self):
        self.run_check("center", enter=mock.Mock(side_effect=KeyboardInterrupt))
        self.assertEqual(self.enables()[2:], [("pwm0", 0), ("pwm1", 0)])

    def test_a_header_moves_only_its_own_ear_and_back_first(self):
        for header, name, back in (("4", "pwm0", 1), ("2", "pwm1", -1)):
            with self.subTest(header):
                self.log.clear()
                self.assertEqual(self.run_check(header)[0], 0)
                self.assertEqual({entry[0] for entry in self.log}, {name})
                pulses = [value for _, file, value in self.log if file == "duty_cycle"]
                self.assertGreater((pulses[1] - pulses[0]) * back, 0)

    def test_both_moves_both(self):
        code, said = self.run_check("both")
        self.assertEqual({entry[0] for entry in self.log}, {"pwm0", "pwm1"})
        self.assertEqual((code, said), (0, "Done. The voltage was not too low.\n"))

    def test_low_voltage_is_reported(self):
        low = check_ears.LOW_SINCE_START
        self.assertIn("went too low", self.run_check("both", power=[0] + [low] * 1000)[1])
        self.assertIn("low before this", self.run_check("both", power=low)[1])
        self.assertIn("can't say", self.run_check("both", power=None)[1])

    def test_a_failure_is_reported(self):
        for what in ("center", "both"):
            code, said = self.run_check(what, broken=True)
            self.assertEqual(code, 1)
            self.assertIn("broken", said)
            self.assertNotIn("Done", said)

    def test_it_explains_missing_hardware_pwm(self):
        (self.chip / "export").unlink()
        code, said = self.run_check("center")
        self.assertEqual((code, self.log), (1, []))
        self.assertIn("install-system.sh", said)

    def test_it_reads_the_power(self):
        for answer, power in (("throttled=0x50005\n", 0x50005), ("throttled=0x0\n", 0), ("", None)):
            with mock.patch.object(check_ears.subprocess, "run", return_value=mock.Mock(stdout=answer)):
                self.assertEqual(check_ears.power(), power)
        with mock.patch.object(check_ears.subprocess, "run", side_effect=FileNotFoundError):
            self.assertIsNone(check_ears.power())


if __name__ == "__main__":
    unittest.main()
