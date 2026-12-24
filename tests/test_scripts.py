# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The Mac's scripts need the name of a Pi, so that they can't change the wrong one."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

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
        self.assertEqual(len(FOR_A_PI), 7)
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
            self.assertIn("reached ssh a@one", self.run_script(SCRIPTS / "deploy.sh", *options).stdout)


if __name__ == "__main__":
    unittest.main()
