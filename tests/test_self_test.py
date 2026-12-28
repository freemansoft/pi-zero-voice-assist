# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Whether the self-test says what can be reached, without asking or posting anything."""
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import ask_alexa  # noqa: E402
import discord_reader  # noqa: E402
import discord_webhook  # noqa: E402
import gemini  # noqa: E402
import local  # noqa: E402
import openai_style  # noqa: E402
import outbox  # noqa: E402
import self_test  # noqa: E402
import tools  # noqa: E402
import weather  # noqa: E402
import wikipedia  # noqa: E402
from assistant import SpokenError  # noqa: E402


def connection(*replies):
    """Stands in for Connection. Each reply is a status and what is sent."""
    made = mock.Mock()
    made.return_value.getresponse.side_effect = [
        mock.Mock(status=status, read=mock.Mock(return_value=json.dumps(data).encode()), getheader=mock.Mock(return_value=None))
        for status, data in replies]
    return made


def requests(made) -> list:
    return [call.args[:2] for call in made.return_value.request.call_args_list]


class SelfTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.webhook, self.token = Path(folder.name) / "discord", Path(folder.name) / "discord-bot"
        discord = discord_webhook.Discord(self.webhook)
        self.light = mock.Mock()
        self.tools = tools.Tools(self.light, mock.Mock(), mock.Mock(), forecaster=mock.Mock(),
                                 poster=outbox.Outbox(discord, Path(folder.name) / "waiting"),
                                 reader=discord_reader.Reader(self.token, discord))
        for place in ("wikipedia.reach", "self_test.print"):
            patch = mock.patch(place, create=True)
            setattr(self, place.split(".")[0], patch.start())
            self.addCleanup(patch.stop)

    def set_up_everything(self):
        self.webhook.write_text("https://discord.com/api/webhooks/1/secret")
        self.token.write_text("secret")
        self.tools.service = mock.Mock()
        self.tools.service.name = "Groq"
        self.tools.reader.reach = mock.Mock()
        self.alexa = mock.Mock()
        self.tools.look_for_alexa = lambda: self.alexa

    def test_all_well(self):
        self.assertEqual(self.tools.call("run_self_test", {}), "I can reach everything I'm set up with: the weather and Wikipedia.")
        self.set_up_everything()
        self.assertEqual(self.tools.run_self_test(),
                         "I can reach everything I'm set up with: Groq, Alexa, Discord, the weather and Wikipedia.")
        self.tools.service.ask.assert_not_called()
        self.assertEqual([c[0] for c in self.light.method_calls], ["waiting", "working"] * 2)

    def test_problems(self):
        self.set_up_everything()
        self.tools.service.check.side_effect = SpokenError("Groq didn't accept my key.")
        self.tools.reader.reach.side_effect = discord_reader.Problem("Discord can't find that webhook or channel.")
        self.tools.forecaster.reach.side_effect = OSError("no network")
        self.assertEqual(self.tools.run_self_test(),
                         "I can reach Alexa and Wikipedia. Groq didn't accept my key. "
                         "Discord can't find that webhook or channel. I can't reach the weather right now.")

    def test_no_network(self):
        self.set_up_everything()
        for check in (self.tools.service.check, self.tools.reader.reach, self.tools.forecaster.reach, self.wikipedia):
            check.side_effect = OSError("no network")
        self.alexa.side_effect = type("AlexaError", (SpokenError,), {"kind": "network"})("I can't reach Alexa.")
        self.assertIn("check the internet connection", self.tools.run_self_test())
        self.tools.service.check.side_effect = SpokenError("Groq didn't accept my key.")  # so there is a network
        self.assertTrue(self.tools.run_self_test().startswith("Groq didn't accept my key. I can't reach Alexa."))

    def test_one_that_hangs(self):
        hang = threading.Event()
        self.addCleanup(hang.set)
        self.wikipedia.side_effect = hang.wait
        with mock.patch.object(self_test, "WITHIN_S", 0.2):
            self.assertEqual(self.tools.run_self_test(), "I can reach the weather. I got no answer from Wikipedia in time.")

    def test_wordings(self):
        for words in ("Run a self-test.", "Self-test", "Can you do a quick self test?", "Test your connections", "Run diagnostics",
                      "Are all your integrations working?"):
            self.assertEqual(local.understand(words), [("run_self_test", {})], words)
        for words in ("Run a test", "Test", "Check the weather", "Test my patience"):
            self.assertNotEqual(local.understand(words), [("run_self_test", {})], words)

    def test_alexa(self):
        alexa = mock.Mock()
        self.assertIs(ask_alexa.AlexaFirst(alexa, None, None).to_check(), alexa.reach)
        for problem in (ask_alexa.NOT_SET_UP, ask_alexa.NOT_AVAILABLE):
            with mock.patch.object(ask_alexa, "load_alexa", return_value=(None, problem)):
                check = ask_alexa.WithoutAlexa(None, problem).to_check()
            if problem == ask_alexa.NOT_SET_UP:
                self.assertIsNone(check)
            else:
                self.assertRaises(SpokenError, check)  # set up but broken


class EachCheckTest(unittest.TestCase):
    """They only use GET, which changes nothing."""

    def test_openai_style(self):
        def check(*reply, model="a/b,c"):
            made = connection(reply)
            with mock.patch.object(openai_style, "Connection", made), mock.patch.object(openai_style, "print", create=True):
                openai_style.OpenAIStyle("https://api.groq.com/openai/v1", model, "secret").check()
            self.assertEqual(requests(made), [("GET", "/openai/v1/models")])
            self.assertEqual(made.return_value.request.call_args.args[3]["Authorization"], "Bearer secret")
        check(200, {"data": [{"id": "a/b"}]})
        check(200, {"data": [{"id": "llama3:latest"}]}, model="llama3")
        check(404, {})
        self.assertRaisesRegex(SpokenError, "didn't accept my key", check, 401, {})
        self.assertRaisesRegex(SpokenError, "doesn't list the models", check, 200, {"data": [{"id": "other"}]})

    def test_gemini(self):
        def check(*reply):
            made = connection(reply)
            with mock.patch.object(gemini, "Connection", made):
                gemini.Gemini("secret").check()
            self.assertEqual(requests(made), [("GET", "/v1beta/models?pageSize=1000")])  # the key isn't in the address
            self.assertIsNone(made.return_value.request.call_args.args[2])
        check(200, {"models": [{"name": f"models/{gemini.MODELS[0]}"}]})
        self.assertRaisesRegex(SpokenError, "didn't accept my key", check, 400, {})
        self.assertRaisesRegex(SpokenError, "doesn't list", check, 200, {})
        self.assertRaises(OSError, check, 503, {})

    def test_discord(self):
        with tempfile.TemporaryDirectory() as folder:
            webhook, token = Path(folder) / "discord", Path(folder) / "discord-bot"
            webhook.write_text("https://discord.com/api/webhooks/1/secret")
            reader = discord_reader.Reader(token, discord_webhook.Discord(webhook))
            first = ("GET", "/api/webhooks/1/secret")
            for has_token, replies, wanted in ((False, [(200, {"channel_id": "7"})], [first]),
                                               (True, [(200, {"channel_id": "7"}), (200, {})], [first, ("GET", "/api/v10/channels/7")])):
                if has_token:
                    token.write_text("token")
                made = connection(*replies)
                with mock.patch.object(discord_reader, "Connection", made):
                    reader.reach()
                self.assertEqual(requests(made), wanted)
            with mock.patch.object(discord_reader, "Connection", connection((404, {}))), \
                    mock.patch.object(discord_reader, "print", create=True):
                self.assertRaisesRegex(discord_reader.Problem, "can't find that webhook", reader.reach)

    def test_weather_and_wikipedia(self):
        for module, reach in ((weather, weather.Weather(Path("/nowhere")).reach), (wikipedia, wikipedia.reach)):
            made = connection((200, {}), (503, {}))
            with mock.patch.object(module, "Connection", made):
                reach()
                self.assertRaises(OSError, reach)
            self.assertEqual([method for method, _ in requests(made)], ["GET", "GET"])


if __name__ == "__main__":
    unittest.main()
