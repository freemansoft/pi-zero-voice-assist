# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""install-system.sh looks for the Voice HAT when it edits config.txt. Nothing is installed."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
from speech import SMALL_SYSTEM_MB  # noqa: E402

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "install-system.sh"


class SetupPiTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.product = Path(folder.name) / "product"
        self.config = Path(folder.name) / "config.txt"
        self.config.write_text("dtparam=audio=on\n")
        self.memory = Path(folder.name) / "meminfo"
        self.memory.write_text("MemTotal:         926692 kB\nMemFree:          100000 kB\n")

    def run_script(self, servos=1):
        done = subprocess.run(["bash", str(SCRIPT), "--config-only", str(self.config)], capture_output=True, text=True,
                              timeout=30, env={**os.environ, "HAT_PRODUCT": str(self.product), "MEMORY_FILE": str(self.memory)})
        self.assertEqual(done.returncode, 0, done.stderr)
        # The settings are the same, with or without a HAT.
        settings = self.config.read_text()
        self.assertTrue(settings.startswith("#dtparam=audio=on\n"))
        self.assertEqual(settings.count("dtoverlay=googlevoicehat-soundcard"), 1)
        self.assertEqual(settings.count("dtoverlay=pwm"), servos)
        return done

    def test_no_warning_with_the_hat(self):
        self.product.write_bytes(b"Google AIY audioHAT Board v1\0")  # Linux ends it with a zero
        for _ in range(2):
            done = self.run_script()
            self.assertEqual(done.stderr, "")
            self.assertIn("Found the Voice HAT", done.stdout)

    def test_servos_get_pins_that_the_sound_does_not_use(self):
        self.run_script()
        self.assertIn("[all]\n# Hardware PWM for servos on GPIO 12 and 13\n"
                      "dtoverlay=pwm-2chan,pin=12,func=4,pin2=13,func2=4\n", self.config.read_text())

    def test_a_small_pi_gets_no_servos(self):
        self.memory.write_text("MemTotal:         425048 kB\n")
        self.assertIn("Servos are not set up", self.run_script(servos=0).stdout)
        self.memory.unlink()  # so the size is unknown
        self.assertIn("Servos are not set up", self.run_script(servos=0).stdout)

    def test_servos_need_as_much_memory_as_piper(self):
        self.memory.write_text(f"MemTotal: {SMALL_SYSTEM_MB * 1024} kB\n")
        self.run_script(servos=0)
        self.memory.write_text(f"MemTotal: {SMALL_SYSTEM_MB * 1024 + 1} kB\n")
        self.run_script(servos=1)

    def test_other_pwm_settings_are_kept(self):
        self.config.write_text("dtparam=audio=on\ndtoverlay=pwm,pin=12,func=4\n")
        self.run_script()
        self.assertIn("\ndtoverlay=pwm,pin=12,func=4\n", self.config.read_text())

    def test_warns_without_a_hat(self):
        self.assertIn("WARNING: no Voice HAT was found", self.run_script().stderr)

    def test_warns_about_another_board(self):
        self.product.write_bytes(b"Some Other HAT\0")
        self.assertIn("WARNING: this is not the Voice HAT v1. The board says: Some Other HAT", self.run_script().stderr)

    def everything(self, apt):
        """The whole script, with pretend versions of what needs a Pi. Its real config.txt is swapped for ours."""
        script = SCRIPT.read_text()
        self.assertEqual(script.count("/boot/firmware/config.txt"), 1)
        script = script.replace("/boot/firmware/config.txt", str(self.config))
        pretend = f"id() {{ echo 0; }}; apt-get() {{ {apt}; }}; "
        return subprocess.run(["bash", "-c", pretend + script], capture_output=True, text=True, timeout=30,
                              env={**os.environ, "HAT_PRODUCT": str(self.product), "MEMORY_FILE": str(self.memory)})

    def test_settings_come_after_the_packages(self):
        done = self.everything(f'grep -q "^dtparam=audio=on" "{self.config}" && echo "apt $1"')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertLess(done.stdout.index("apt install"), done.stdout.index("Audio settings in"))
        self.assertEqual(done.stderr.count("WARNING"), 1)

    def test_a_failed_install_changes_no_settings(self):
        self.assertNotEqual(self.everything("return 1").returncode, 0)
        self.assertEqual(self.config.read_text(), "dtparam=audio=on\n")


if __name__ == "__main__":
    unittest.main()
