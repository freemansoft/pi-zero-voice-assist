# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The assistant goes by the Pi's hostname."""
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import assistant  # noqa: E402
import local  # noqa: E402
import whoami  # noqa: E402


class NameTest(unittest.TestCase):
    def test_how_a_hostname_is_said(self):
        for hostname, said in {"sparky": "Sparky", "sparky2": "Sparky 2", "living-room": "Living Room", "123": "123", "---": "the assistant"}.items():
            self.assertEqual(whoami.spoken(hostname), said)

    def test_how_it_can_be_heard(self):
        for text in ("sparky2", "sparky 2", "sparky two", "sparky-2", "sparky too"):
            self.assertTrue(re.fullmatch(whoami.pattern("sparky2"), text), text)
        for text in ("sparky", "sparky 3", "", "kitchen"):
            self.assertFalse(re.fullmatch(whoami.pattern("sparky2"), text), text)
        self.assertFalse(re.fullmatch(whoami.pattern("---"), ""))

    def test_requests_use_this_ones_name(self):
        with mock.patch("whoami.PATTERN", whoami.pattern("kitchen2")):
            stays = local.compile_phrase("what stays on {name}")
            self.assertTrue(stays.fullmatch("what stays on kitchen 2 "))
            self.assertFalse(stays.fullmatch("what stays on sparky "))
            self.assertEqual(local.without_politeness("Hey kitchen two, turn the light on."), "turn the light on")

    def test_the_ai_service_is_told_it(self):
        self.assertIn(f"You are {whoami.SPOKEN}, a voice assistant", assistant.INSTRUCTIONS)


if __name__ == "__main__":
    unittest.main()
