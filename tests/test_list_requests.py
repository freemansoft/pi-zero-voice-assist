# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""docs/local-requests.md has every wording, and its examples work."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "voice"), str(ROOT / "scripts")]
import list_requests  # noqa: E402
import local  # noqa: E402


class ListRequestsTest(unittest.TestCase):
    def test_page_is_up_to_date(self):
        self.assertEqual(list_requests.PAGE.read_text(encoding="utf-8"), list_requests.page(),
                         "Run python3 scripts/list_requests.py")

    def test_mishearings_are_left_out(self):
        for phrase, said in {"(ask|~that is) me": "(ask) me", "(a|~b c|d)": "(a|d)", "(a|~(b|c) (d|e))": "(a)", "(~a|b)": "(|b)", "~a (b|c)": ""}.items():
            self.assertEqual(list_requests.to_say(phrase), said)
        page = list_requests.page().lower()
        for misheard in ("~", "years", "todas", "doors", "grok", "grock", "wiki pedia", "that is /", "that's wikipedia", "/ and /"):
            self.assertNotIn(misheard, page)

    def test_examples_work(self):
        for tool, args, phrases in list_requests.COMMANDS:
            for phrase in phrases:
                said = list_requests.sentence(phrase)
                with self.subTest(said):
                    found = local.command(said)
                    self.assertEqual(found and found[0], tool)
                    self.assertLessEqual(args.items(), found[1].items())


if __name__ == "__main__":
    unittest.main()
