# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Saving, sending and trying again, with a fake service."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import outbox  # noqa: E402

class Service:
    name = "Discord"
    ready = True

    def __init__(self):
        self.sent, self.problems = [], []

    def check(self):
        if not self.ready:
            raise OSError("no file")

    def send(self, item):
        if self.problems and (problem := self.problems.pop(0)):
            raise problem
        self.sent.append(item)


class OutboxTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.waiting = Path(folder.name) / "new" / "waiting"
        self.service = Service()
        self.sent = self.service.sent
        self.posts = outbox.Outbox(self.service, self.waiting)
        for patcher in (mock.patch("outbox.time.sleep", self.naps.append),
                        mock.patch("outbox.threading.Thread", self.Thread),
                        mock.patch("outbox.print", create=True)):
            patcher.start()
            self.addCleanup(patcher.stop)

    naps = []

    class Thread:
        """Holds the background work until run() is called."""
        made = []

        def __init__(self, target, daemon):
            self.run = target
            self.made.append(self)

        def start(self):
            pass

    def left(self):
        return self.waiting.read_text().splitlines()

    def test_item_is_posted(self):
        self.assertEqual(self.posts.post("todo", " buy\n milk "), "I posted that to Discord: Buy milk")
        self.assertEqual((self.sent, self.left()), (["todo: Buy milk"], []))

    def test_items_wait_in_order_while_discord_is_away(self):
        self.naps.clear()
        self.Thread.made.clear()
        self.service.problems = [OSError("down"), OSError("down")]
        self.assertIn("later: Tea", self.posts.post("todo", "tea"))
        self.assertIn("later: Jam", self.posts.post("note", "jam"))
        self.assertEqual((self.sent, self.left()), ([], ["todo: Tea", "note: Jam"]))
        self.assertEqual(self.waiting.stat().st_mode & 0o777, 0o600)
        self.assertEqual(len(self.Thread.made), 1)
        self.Thread.made[0].run()
        self.assertEqual((self.sent, self.left(), self.naps), (["todo: Tea", "note: Jam"], [], [1, 60, 1]))
        self.assertIn("I posted", self.posts.post("todo", "bread"))

    def test_waiting_items_are_sent_after_a_restart(self):
        self.Thread.made.clear()
        self.posts.resume()
        self.assertEqual(self.Thread.made, [])
        self.service.problems = [OSError("down")]
        self.posts.post("todo", "tea")
        outbox.Outbox(self.service, self.waiting).resume()
        self.Thread.made[-1].run()
        self.assertEqual(self.sent, ["todo: Tea"])

    def test_refused_item_does_not_block_the_others(self):
        self.service.problems = [outbox.Refused("400")]
        self.assertIn("refused", self.posts.post("todo", "bad"))
        self.assertEqual(self.left(), [])

    def test_not_set_up(self):
        self.service.ready = False
        self.assertIn("isn't set up", self.posts.post("todo", "tea"))
        self.assertEqual((self.sent, self.waiting.exists()), ([], False))

    def test_bad_arguments(self):
        for kind, text in (("other", "x"), ("todo", " "), ("todo", "x" * 1501)):
            with self.assertRaises(ValueError):
                self.posts.post(kind, text)


if __name__ == "__main__":
    unittest.main()
