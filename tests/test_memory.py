# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The two limits that decide a Pi's defaults, and that everything uses the same ones."""
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "voice"))
import memory  # noqa: E402


class MemoryTest(unittest.TestCase):
    def test_sizes(self):
        medium, large = memory.MEDIUM_PI_MB * 1024, memory.LARGE_PI_MB * 1024
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(memory, "MEMORY_FILE", Path(folder, "meminfo")) as file:
            self.assertEqual(memory.size(), "small")  # because it is unknown
            for kilobytes, size in ((425048, "small"), (medium, "small"), (medium + 1, "medium"), (926692, "medium"),
                                    (large, "medium"), (large + 1, "large"), (3885748, "large")):
                file.write_text(f"MemTotal: {kilobytes} kB\nMemFree: 1 kB\n")
                self.assertEqual((memory.size(), memory.small(), memory.large()), (size, size == "small", size == "large"))
            file.write_text("nonsense")
            self.assertTrue(memory.small())

    def test_defined_once(self):
        """Any other file has to use the names, apart from install-system.sh, which has a copy."""
        for file in (*ROOT.glob("voice/*.py"), *ROOT.glob("scripts/*")):
            if file.is_file() and file.name != "memory.py":
                text = file.read_text(encoding="utf-8")
                self.assertNotRegex(text, r"\b(?:512|1536) ?\* ?1024|MemTotal\W+\s*\]", file.name)
                found = re.findall(r"^(MEDIUM|LARGE)_PI_MB=(\d+)", text, re.MULTILINE)
                self.assertEqual(found, [("MEDIUM", str(memory.MEDIUM_PI_MB))] if file.name == "install-system.sh" else [], file.name)

    def test_the_readme_has_them(self):
        section = (ROOT / "README.md").read_text(encoding="utf-8").split("\n## Memory\n")[1].split("\n### ")[0]
        self.assertIn(f"{memory.MEDIUM_PI_MB} MB and {memory.LARGE_PI_MB / 1024:g} GB", section)


if __name__ == "__main__":
    unittest.main()
