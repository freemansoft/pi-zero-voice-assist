# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Sending to a Discord webhook, without the network."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
from discord_webhook import Discord  # noqa: E402
from outbox import Refused  # noqa: E402


class DiscordTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "discord"
        self.file.write_text("https://discord.com/api/webhooks/1/secret\n")
        self.discord = Discord(self.file, "sparky2")

    def answer(self, status):
        with mock.patch("discord_webhook.Connection") as connection:
            connection.return_value.getresponse.return_value = mock.Mock(status=status, read=lambda: b"{}")
            try:
                self.discord.send("todo: @everyone")
            finally:
                self.request = connection.return_value.request.call_args[0]

    def test_nobody_is_notified_by_a_mention(self):
        self.answer(204)
        self.assertEqual(self.request[:2], ("POST", "/api/webhooks/1/secret"))
        self.assertEqual(json.loads(self.request[2]),
                         {"username": "sparky2", "content": "todo: @everyone", "allowed_mentions": {"parse": []}})

    def test_a_refused_name_does_not_lose_the_item(self):
        with mock.patch("discord_webhook.Connection") as connection:
            connection.return_value.getresponse.side_effect = [mock.Mock(status=s, read=lambda: b"{}") for s in (400, 204)]
            self.discord.send("todo: Milk")
            sent = [json.loads(c.args[2]) for c in connection.return_value.request.call_args_list]
        self.assertEqual(["username" in post for post in sent], [True, False])
        self.assertEqual(sent[1]["content"], "todo: Milk")

    def test_the_name_is_the_hostname(self):
        with mock.patch("discord_webhook.socket.gethostname", return_value="kitchen-pi.local"):
            self.assertEqual(Discord(self.file).sender, "kitchen-pi")

    def test_problems(self):
        for status, problem in ((400, Refused), (404, OSError), (429, OSError), (500, OSError)):
            with self.assertRaises(problem) as caught:
                self.answer(status)
            self.assertNotIn("secret", str(caught.exception))

    def test_only_a_discord_webhook_will_do(self):
        self.discord.check()
        for url in ("", "https://example.com/api/webhooks/1/x", "http://discord.com/api/webhooks/1/x",
                    "https://discord.com@example.com/api/webhooks/1/x", "https://discord.com/other"):
            self.file.write_text(url)
            with self.assertRaises(OSError) as caught:
                self.discord.check()
            self.assertNotIn("example.com", str(caught.exception))
        self.file.unlink()
        self.assertRaises(OSError, self.discord.check)


if __name__ == "__main__":
    unittest.main()
