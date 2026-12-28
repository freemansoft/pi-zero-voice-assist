# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The Mac's scripts need the name of a Pi, so that they can't change the wrong one."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
from speech import SMALL_SYSTEM_MB  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
FOR_A_PI = [file for file in sorted(SCRIPTS.glob("*.sh")) if "user@host" in file.read_text(encoding="utf-8")]


class NameTest(unittest.TestCase):
    def run_script(self, script, *options):
        """With stand-ins that fail, in case it goes too far."""
        with tempfile.TemporaryDirectory() as folder:
            for command in ("ssh", "scp", "rsync", "ssh-copy-id", "curl"):
                file = Path(folder, command)
                file.write_text(f"#!/bin/sh\necho reached {command} $*\nexit 99\n", encoding="utf-8")
                file.chmod(0o755)
            return subprocess.run(["bash", str(script), *options], capture_output=True, text=True, timeout=20,
                                  stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{folder}:{os.environ['PATH']}"})

    def test_every_script_is_checked(self):
        self.assertEqual(len(FOR_A_PI), 8)
        for file in SCRIPTS.glob("*.sh"):
            self.assertNotIn(":-zap@", file.read_text(encoding="utf-8"), file.name)

    def test_nothing_happens_without_one_name(self):
        for script in FOR_A_PI:
            for options in ((), ("",), ("--help",), ("a@one", "b@two")):
                with self.subTest(script=script.name, options=options):
                    result = self.run_script(script, *options)
                    self.assertEqual((result.returncode, result.stdout), (2, ""))
                    self.assertIn("user@host" if options != ("a@one", "b@two") else "Pi", result.stderr)

    def test_deploy_uses_the_name(self):
        for options in (("a@one",), ("--restart", "a@one"), ("a@one", "--restart")):
            self.assertIn("reached ssh a@one", self.run_script(SCRIPTS / "deploy-program.sh", *options).stdout)


class SetupAlexaTest(unittest.TestCase):
    """The part for the Pi really runs, in a folder that stands in for the Pi's home."""

    def run_script(self, *options, deployed=True, h2=True, mp3=True, status=0, connected=True,
                   memory=f"MemTotal: {SMALL_SYSTEM_MB * 1024 + 1} kB\nMemFree: 1 kB\n"):
        with tempfile.TemporaryDirectory() as folder:
            home, commands, on_pi = (Path(folder, name) for name in ("home", "commands", "on_pi"))
            python = home / "voice" / "venv" / "bin" / "python"
            for made in (python.parent, commands, on_pi):
                made.mkdir(parents=True)
            if deployed:
                (home / "voice" / "alexa.py").touch()

            if memory is not None:
                (home / "meminfo").write_text(memory, encoding="utf-8")

            def command(file, text):
                file.write_text(f"#!/bin/sh\n{text}\n", encoding="utf-8")
                file.chmod(0o755)
            command(python, f'[ "$1" != -c ] || exit {0 if h2 else 1}\necho "ran $*"\nexit {status}')
            command(on_pi / "sox", f'echo "AUDIO FILE FORMATS: 8svx mp2 {"mp3 " if mp3 else ""}ogg wav"')
            # Only what is in on_pi can be found there, so a real sox on this computer doesn't count.
            command(commands / "ssh", f'[ "$1 $2" = "-t a@one" ] && [ $# = 3 ] || exit 98\n'
                    + (f'cd "{home}" && PATH="{on_pi}" exec /bin/sh -c "$3"' if connected else "exit 255"))
            return subprocess.run(["bash", str(SCRIPTS / "setup-alexa.sh"), *options], capture_output=True, text=True, timeout=20,
                                  stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{commands}:{os.environ['PATH']}",
                                                                 "MEMORY_FILE": str(home / "meminfo")})

    def test_success(self):
        for options, action in ((("a@one",), "--setup"), (("--check", "a@one"), "--check"), (("a@one", "--check"), "--check")):
            with self.subTest(options=options):
                done = self.run_script(*options)
                self.assertEqual((done.returncode, done.stderr), (0, ""))
                self.assertIn(f"ran voice/alexa.py {action}\nAlexa works.", done.stdout)
                self.assertIn("ssh -t a@one 'sudo systemctl restart voice'", done.stdout)

    def test_only_the_spoken_question_failed(self):
        done = self.run_script("a@one", status=4)
        self.assertEqual(done.returncode, 4)
        self.assertIn("The login works and is saved", done.stderr)
        self.assertIn("scripts/setup-alexa.sh --check a@one", done.stderr)
        self.assertNotIn("Alexa works", done.stdout)

    def test_other_failures(self):
        for more in ({"status": 1}, {"status": 2}, {"status": 1, "options": ("--check", "a@one")}, {"connected": False}):
            with self.subTest(more):
                options = more.pop("options", ("a@one",))
                done = self.run_script(*options, **more)
                self.assertEqual(done.returncode, more.get("status", 255))
                self.assertIn("FAILED", done.stderr)
                self.assertNotIn("Alexa works", done.stdout)
                self.assertNotIn("is saved", done.stderr)

    def test_a_small_pi_is_refused_before_anything_is_asked(self):
        """At the same limit as the program itself, which also takes unknown memory for too little."""
        for memory in (f"MemTotal: {SMALL_SYSTEM_MB * 1024} kB\n", "MemTotal:         425048 kB\n", "", None):
            for options in (("a@one",), ("--check", "a@one")):
                with self.subTest(memory=memory, options=options):
                    done = self.run_script(*options, memory=memory)
                    self.assertEqual(done.returncode, 3)
                    self.assertIn("1 GB", done.stdout)
                    self.assertNotIn("ran ", done.stdout)
                    self.assertIn("not set up", done.stderr)

    def test_what_has_to_be_there_first(self):
        for missing, script in (("deployed", "scripts/deploy-program.sh a@one"), ("h2", "scripts/install-downloads.sh a@one"),
                                ("mp3", 'ssh -t a@one "sudo bash install-system.sh --packages-only"')):
            for options in (("a@one",), ("--check", "a@one")):
                with self.subTest(missing=missing, options=options):
                    done = self.run_script(*options, **{missing: False})
                    self.assertEqual(done.returncode, 1)
                    self.assertIn(script, done.stdout)
                    self.assertNotIn("ran ", done.stdout)
                    self.assertIn("FAILED", done.stderr)


if __name__ == "__main__":
    unittest.main()
