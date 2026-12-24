# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Reading a Discord channel, without the network."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import discord_reader  # noqa: E402
from discord_reader import Post, Problem, Reader, parse  # noqa: E402
from discord_webhook import Discord  # noqa: E402


def message(content, number=1, **more):
    return {"id": str(number), "type": 0, "content": content, **more}


class ParseTest(unittest.TestCase):
    def test_kinds(self):
        for content, post in {
            "todo: Milk": Post("todo", "Milk"), "Note: a: b": Post("note", "a: b"), "message: Hi": Post("message", "Hi"),
            "Deploy finished": Post("message", "Deploy finished"), "Warning: hot": Post("message", "Warning: hot"),
            "note: see https://example.com/x?y=1 <@123> <:wave:45>": Post("note", "see a link someone wave"),
        }.items():
            self.assertEqual(parse(message(content)), post)

    def test_left_out(self):
        for left_out in (message(""), message("todo:"), message("Sam", type=7), message("~~todo: Milk~~"), message("todo: ~~Milk~~"),
                         message("todo: Milk", reactions=[{"emoji": {"id": None, "name": "\u2705"}}]),
                         message("todo: Milk", reactions=[{"emoji": {"id": None, "name": "\u2714\ufe0f"}}])):
            self.assertIsNone(parse(left_out))
        self.assertTrue(parse(message("todo: Milk", reactions=[{"emoji": {"id": None, "name": "\U0001f525"}}])))

    def test_long_posts_are_cut(self):
        self.assertLess(len(parse(message("word " * 300)).text), discord_reader.MAX_CHARS + 20)


class ReaderTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.webhook, self.token = Path(folder.name) / "discord", Path(folder.name) / "discord-bot"
        self.webhook.write_text("https://discord.com/api/webhooks/1/secret")
        self.token.write_text("to.k-en\n")
        self.reader = Reader(self.token, Discord(self.webhook))
        self.hook = (200, {"channel_id": "9", "guild_id": "8"})

    def run_with(self, action, *answers):
        with mock.patch("discord_reader.Connection") as connection, mock.patch("discord_reader.print", create=True):
            connection.return_value.getresponse.side_effect = [
                mock.Mock(status=status, read=lambda body=body: json.dumps(body).encode()) for status, body in answers]
            try:
                return action()
            finally:
                self.requests = [(c.args[1], c.kwargs["headers"].get("Authorization"))
                                 for c in connection.return_value.request.call_args_list]
                self.assertTrue(connection.return_value.close.called)

    def test_latest_of_a_kind(self):
        page = [message("note: B", 3), message("todo: A", 2), message("note: C", 1)]
        self.assertEqual(self.run_with(lambda: self.reader.latest(1, "note"), self.hook, (200, page)), [Post("note", "B")])
        self.assertEqual(self.requests, [("/api/webhooks/1/secret", None), ("/api/v10/channels/9/messages?limit=100", "Bot to.k-en")])
        self.assertEqual(len(self.run_with(lambda: self.reader.latest(5), self.hook, (200, page))), 3)

    def test_latest_from_a_sender(self):
        page = [message("todo: A", 4, author={"username": "sparky2"}), message("todo: B", 3, author={"username": "sparky"}),
                message("Hi", 2, author={"username": "sam_91", "global_name": "Sam"}), message("todo: C", 1)]
        for sender, texts in {"sparky 2": ["A"], "Sparky two": ["A"], "sparky too": ["A"], "sparky do": ["A"], "Sparky": ["B"], "sam": ["Hi"],
                              "Sam 91": ["Hi"], "sparky 3": [], None: ["A", "B", "Hi", "C"]}.items():
            found = self.run_with(lambda: self.reader.latest(5, None, sender), self.hook, (200, page))
            self.assertEqual([post.text for post in found], texts, sender)
        self.assertEqual(self.run_with(lambda: self.reader.latest(5, "note", "sparky"), self.hook, (200, page)), [])

    def test_older_pages(self):
        full = [message("todo: A", n) for n in range(200, 100, -1)]
        found = self.run_with(lambda: self.reader.latest(2, "note"), self.hook, (200, full), (200, [message("note: Old", 5)]))
        self.assertEqual(found, [Post("note", "Old")])
        self.assertIn("&before=101", self.requests[-1][0])
        self.assertEqual(self.run_with(lambda: self.reader.latest(1, "note"), self.hook, *[(200, full)] * 5), [])

    def test_problems(self):
        for status, problem in ((401, Problem), (403, Problem), (404, Problem), (429, OSError), (500, OSError)):
            with self.assertRaises(problem) as caught:
                self.run_with(lambda: self.reader.latest(1), self.hook, (status, {}))
            self.assertNotIn("k-en", str(caught.exception))
        with self.assertRaisesRegex(Problem, "Message Content Intent"):
            self.run_with(lambda: self.reader.latest(1), self.hook, (200, [message("")]))
        self.assertEqual(self.run_with(lambda: self.reader.latest(1), self.hook, (200, [message("", attachments=[{}])])), [])

    def test_not_set_up(self):
        for token in ("", "two words", "a\r\nHost: b"):
            self.token.write_text(token)
            with self.assertRaisesRegex(Problem, "needs a bot"):
                self.run_with(lambda: self.reader.latest(1), self.hook)
        self.webhook.unlink()
        with self.assertRaisesRegex(Problem, "isn't set up"):
            self.run_with(lambda: self.reader.latest(1))

    def test_set_up_steps(self):
        link = self.run_with(self.reader.invite, self.hook, (200, {"id": "7"}))
        self.assertEqual(link, "https://discord.com/oauth2/authorize?client_id=7&scope=bot&permissions=66560&guild_id=8")
        with self.assertRaisesRegex(Problem, "Turn on Message Content Intent"):
            self.run_with(self.reader.check, (200, {"id": "7", "flags": 0}))
        on = (200, {"id": "7", "flags": 1 << 19})
        self.assertEqual(self.run_with(self.reader.check, on, self.hook, (200, [message("Hi")])), "The bot can read the channel.")
        self.assertIn("nothing to read", self.run_with(self.reader.check, on, self.hook, (200, [])))


if __name__ == "__main__":
    unittest.main()
