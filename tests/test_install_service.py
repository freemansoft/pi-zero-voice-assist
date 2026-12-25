# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The question that install-service.sh asks. Nothing is installed."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "install-service.sh"


class InstallServiceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.saved = self.home / ".config" / "voice"
        self.saved.mkdir(parents=True)
        (self.home / "voice").symlink_to(ROOT / "voice")

    def save(self, *names):
        if "gemini" in names:
            (self.saved / "gemini.key").write_text("sekret")
        if "openai" in names:
            (self.saved / "openai.json").write_text(json.dumps({"address": "https://api.groq.com/openai/v1", "model": "a,b", "key": "sekret"}))

    def bash(self, commands, typed=""):
        setup = f'source "{SCRIPT}"; home="{self.home}"; python="{sys.executable}"; as_user() {{ HOME="$home" "$1" -B "${{@:2}}"; }}; '
        return subprocess.run(["bash", "-c", setup + commands], input=typed, capture_output=True, text=True, timeout=30)

    def ask(self, now, typed):
        done = self.bash(f'ask_destination "{now}"; echo "$destination"', typed)
        self.assertNotIn("sekret", done.stdout + done.stderr)
        return done.stdout.strip(), done.stderr

    def test_return_keeps_the_one_in_use(self):
        self.save("gemini", "openai")
        for now in ("gemini", "openai", "local", "echo"):
            chosen, shown = self.ask(now, "\n")
            self.assertEqual(chosen, now)
            self.assertEqual(shown.count("(now)"), 1)
        self.assertIn("2. OpenAI-style: api.groq.com, 2 models", shown)
        self.assertIn("4. echo   (now)", shown)
        self.assertEqual(self.ask("openai", "x\n0\n4\n1\n")[0], "gemini")

    def test_first_install_starts_with_what_is_set_up(self):
        self.assertEqual(self.ask("", "\n")[0], "local")
        self.save("openai")
        self.assertEqual(self.ask("", "\n")[0], "openai")
        self.save("gemini")
        self.assertEqual(self.ask("", "\n")[0], "gemini")

    def test_what_is_not_set_up_is_refused(self):
        chosen, shown = self.ask("gemini", "1\n2\n3\n")
        self.assertEqual(chosen, "local")
        self.assertIn("1. Gemini   (not set up)   (now)", shown)
        for hint in ("Run scripts/setup-gemini.sh", "Run scripts/setup-openai.sh"):
            self.assertIn(hint, shown)

    def test_no_answer_changes_nothing(self):
        self.assertEqual(self.ask("", "")[0], "")

    def choose(self, old, options, terminal):
        service = self.home / "voice.service"
        service.unlink(missing_ok=True)
        if old is not None:
            service.write_text(f"ExecStart=/x/python /x/voice/voice_loop.py {old}".rstrip() + "\n")
        done = self.bash(f'SERVICE="{service}"; is_terminal() {{ {str(terminal).lower()}; }}; choose_destination {options}; echo "$destination"', "3\n")
        return done.stdout.strip()

    def test_when_it_asks(self):
        for old, options, unasked in (("--destination openai --tts rhvoice", "--tts piper", "openai"), ("--tts rhvoice", "", "gemini"), ("", "", "gemini"),
                                      (None, "", "")):
            with self.subTest(old=old):
                self.assertEqual(self.choose(old, options, terminal=False), unasked)
                self.assertEqual(self.choose(old, options, terminal=True), "local")
        self.assertEqual(self.choose("--destination openai", "--destination gemini", terminal=True), "")  # nothing to add

    def test_every_option_of_the_program_is_passed_on(self):
        source = (ROOT / "voice" / "voice_loop.py").read_text(encoding="utf-8")
        options = set(re.findall(r'add_argument\("(--[a-z-]+)"', source)) - {"--wav", "--text"}
        self.assertIn("--stt", options)
        for option in options:
            option += {"--destination": " openai", "--stt": " whisper-tiny", "--tts": " rhvoice", "--wake-phrase": " nabu"}.get(option, "")
            done = self.bash(f"home=/h; python=/p; check_options {option} && unit zap {option}")
            self.assertIn(f"\nExecStart=/p /h/voice/voice_loop.py {option}\n", done.stdout, done.stderr)
        for bad in ("--destination 'x; reboot'", "--destination", "--oops", "--stt", "--stt whisper-huge", "--moonshine", "--tts", "--tts whisper", "--piper"):
            self.assertNotEqual(self.bash(f"check_options {bad}").returncode, 0, bad)

    def test_someone_has_to_answer(self):
        self.assertNotEqual(self.bash("check_someone_answers --no-local --destination local").returncode, 0)
        for options in ("--no-local --destination openai", "--destination local", ""):
            self.assertEqual(self.bash(f"check_someone_answers {options}").returncode, 0, options)

    def test_every_speech_choice_is_accepted(self):
        import voice_loop
        for option, names in (("--stt", voice_loop.SPEECH_TO_TEXT), ("--tts", voice_loop.VOICES)):
            for name in names:
                self.assertEqual(self.bash(f"check_options {option} {name}").returncode, 0, name)

    def test_old_options_are_read(self):
        service = self.home / "voice.service"
        service.write_text("User=x\nExecStart=/x/python /x/voice/voice_loop.py --tts rhvoice --destination openai\nRestart=always\n")
        done = self.bash(f'SERVICE="{service}"; old_options; destination_in $(old_options); destination_in --tts piper; SERVICE=/none; old_options')
        self.assertEqual((done.stdout, done.stderr), ("--tts rhvoice --destination openai\nopenai\n", ""))


if __name__ == "__main__":
    unittest.main()
