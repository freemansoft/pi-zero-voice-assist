# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The Mac's scripts need the name of a Pi, so that they can't change the wrong one."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
from memory import LARGE_PI_MB, MEDIUM_PI_MB  # noqa: E402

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

    def test_only_the_models_asked_for_are_downloaded(self):
        script = SCRIPTS / "install-downloads.sh"
        self.assertEqual(self.run_script(script, "a@one", "huge").returncode, 2)
        small, big, biggest = MEDIUM_PI_MB * 1024, LARGE_PI_MB * 1024, LARGE_PI_MB * 1024 + 1
        for memory, names, models, piper, sherpa in (
                (small, (), ["base"], False, False), (big, (), ["base"], True, False), ("", (), ["base"], False, False),
                (small, ("tiny", "piper"), ["base", "tiny"], True, False), (big, ("small",), ["base", "small"], True, False),
                (big, ("moonshine",), ["base"], True, True), (biggest, (), ["base"], True, True),
                (biggest, ("parakeet",), ["base"], True, True)):
            with self.subTest(memory=memory, names=names), tempfile.TemporaryDirectory() as folder:
                commands = Path(folder, "commands")
                for made in (commands, Path(folder, "scripts"), Path(folder, "voice")):
                    made.mkdir()
                shutil.copy(SCRIPTS.parent / "voice" / "memory.py", Path(folder, "voice"))
                copy = Path(folder, "scripts", script.name)  # so that it doesn't use the real build folder
                copy.write_text(script.read_text(encoding="utf-8"), encoding="utf-8")
                for command, does in (("ssh", f'case "$*" in *meminfo*) echo {memory} ;; esac'), ("rsync", ":"), ("shasum", ":"),
                                      ("tar", ":"), ("python3", ":"), ("curl", 'echo x > "$3"')):
                    file = commands / command
                    file.write_text(f'#!/bin/sh\necho "{command} $*" >> "{folder}/log"\n{does}\n', encoding="utf-8")
                    file.chmod(0o755)
                done = subprocess.run(["bash", str(copy), "a@one", *names], capture_output=True, text=True, timeout=20,
                                      stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{commands}:{os.environ['PATH']}"})
                self.assertEqual((done.returncode, done.stderr), (0, ""))
                log = Path(folder, "log").read_text(encoding="utf-8")
                copied, pip = (next(line for line in log.splitlines() if line.startswith(start)) for start in ("rsync -a ", "python3 "))
                self.assertEqual([part.split("ggml-")[1].split(".")[0] for part in copied.split() if "ggml-" in part], models)
                self.assertEqual("lessac" in copied, piper)
                self.assertEqual(copied.count("parakeet"), int(memory == biggest))
                self.assertEqual(("piper-tts" in pip, "onnxruntime" in pip, "piper_tts" in log), (piper,) * 3)
                self.assertEqual(("sherpa-onnx==" in pip, "sherpa_onnx" in log), (sherpa,) * 2)
                self.assertEqual("speaks with RHVoice" in done.stdout, not piper)

    def test_deploy_uses_the_name(self):
        for options in (("a@one",), ("--restart", "a@one"), ("a@one", "--restart")):
            self.assertIn("reached ssh a@one", self.run_script(SCRIPTS / "deploy-program.sh", *options).stdout)


class SetupAlexaTest(unittest.TestCase):
    """The part for the Pi really runs, in a folder that stands in for the Pi's home."""

    def run_script(self, *options, deployed=True, h2=True, mp3=True, status=0, connected=True,
                   memory=f"MemTotal: {MEDIUM_PI_MB * 1024 + 1} kB\nMemFree: 1 kB\n"):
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
        for memory in (f"MemTotal: {MEDIUM_PI_MB * 1024} kB\n", "MemTotal:         425048 kB\n", "", None):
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
