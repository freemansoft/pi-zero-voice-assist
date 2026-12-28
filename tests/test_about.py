# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""What the assistant says about its own setup."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import about  # noqa: E402
import discord_reader  # noqa: E402
import discord_webhook  # noqa: E402
import gemini  # noqa: E402
import openai_style  # noqa: E402
import outbox  # noqa: E402
import speech  # noqa: E402
import tools  # noqa: E402
import voice_loop  # noqa: E402
from assistant import speakable  # noqa: E402


class AboutTest(unittest.TestCase):
    def setUp(self):
        self.setup = about.Setup()

    def test_whisper(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(voice_loop, "BASE", Path(folder)), \
                mock.patch.object(voice_loop, "setup", self.setup):
            (Path(folder) / "models").mkdir()
            for file in voice_loop.WHISPER_MODELS.values():
                (Path(folder) / "models" / file).write_bytes(bytes(3 * 10**6))
            voice_loop.describe_whisper("base")
            self.assertEqual(self.setup.describe("speech_to_text"),
                             "I turn speech into text with Whisper's base English model, which is 3 megabytes. "
                             "Its window is 6.4 seconds for recordings up to 4, 7.7 seconds for recordings up to 6, "
                             "and 10.2 seconds for longer ones. A request can last 10 seconds.")
            voice_loop.describe_whisper("tiny")
            self.assertIn("Its window is 10.2 seconds. A request", self.setup.describe("speech_to_text"))

    def test_moonshine(self):
        with mock.patch.object(voice_loop, "setup", self.setup), mock.patch.object(voice_loop, "size_mb", return_value=141):
            voice_loop.describe_moonshine()
        self.assertEqual(self.setup.describe("speech_to_text"),
                         "I turn speech into text with Moonshine's base English model, which is 141 megabytes. "
                         "It has no fixed window. A request can last 10 seconds.")
        self.assertIn("hear you with Moonshine's base model", self.setup.describe("all"))
        with mock.patch.object(voice_loop, "setup", self.setup), mock.patch.object(voice_loop, "size_mb", return_value=141), \
                mock.patch("parakeet.size_mb", return_value=661):
            voice_loop.describe_parakeet()
        self.assertIn("with Parakeet's v2 English model, which is 661 megabytes. It has no fixed", self.setup.describe("speech_to_text"))
        self.setup.current = about.Request(recorded=2.04, whisper=1.3, reply=0.5)
        self.setup.finished(1.1)
        self.assertIn("2.0 seconds long. Waiting for the text took 1.3", self.setup.describe("timing"))

    def test_voice(self):
        with mock.patch.multiple(speech, piper=None, rhvoice=True):
            self.assertEqual(self.setup.describe("voice"), "I am speaking with R H Voice, using the voice S L T.")
        with mock.patch.multiple(speech, piper=None, rhvoice=False):
            self.assertIn("Flite", self.setup.describe("voice"))
        with mock.patch.multiple(speech, piper=object()):
            self.assertEqual(self.setup.describe("voice"), "I am speaking with Piper, using the voice Lessac.")

    def test_timing_is_of_the_request_before(self):
        self.assertIn("no timings yet", self.setup.describe("timing"))
        self.setup.current = about.Request(recorded=2.04, window=6.4, whisper=3.7, reply=0.5)
        self.setup.finished(1.1)
        self.setup.current = about.Request(recorded=9, whisper=9)
        self.assertEqual(self.setup.describe("timing"),
                         "Your last request took 5.3 seconds. The recording was 2.0 seconds long, in a window of 6.4. "
                         "Waiting for the text took 3.7, finding the answer 0.5, and starting to speak 1.1.")

    def test_without_google(self):
        with mock.patch.object(gemini, "MODELS", ["gemini-3-flash-preview", "gemini-flash-lite-latest"]):  # GEMINI_MODEL changes them
            self.setup.models = gemini.Gemini.describe()
        self.assertIn("I ask Google's Gemini 3 Flash Preview, and then", self.setup.describe("ai_model"))
        self.setup.service = ""
        self.assertIn("don't ask an A I service", self.setup.describe("ai_model"))
        self.assertIn("work without an A I service", self.setup.describe("all"))

    def test_alexa_is_mentioned_if_set_up(self):
        for service in ("Google", ""):
            self.setup.service = service
            self.setup.alexa = False
            self.assertNotIn("Alexa", self.setup.describe("ai_model"))
            self.setup.alexa = True
            self.assertTrue(self.setup.describe("ai_model").endswith("I only ask Alexa if you tell me to."))

    def test_connections(self):
        self.assertIn("I'm also set up with Wikipedia, and Open Meteo for the weather.", self.setup.describe("all"))
        self.setup.discord, self.setup.alexa = "Discord", True
        self.assertIn("set up with Discord, Alexa, Wikipedia, and Open Meteo", self.setup.describe("all"))

    def test_discord_is_looked_up_each_time(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(about, "setup", self.setup):
            webhook, token = Path(folder) / "discord", Path(folder) / "discord-bot"
            discord = discord_webhook.Discord(webhook)
            tool = tools.Tools(mock.Mock(), mock.Mock(), mock.Mock(), poster=outbox.Outbox(discord, Path(folder) / "waiting"),
                               reader=discord_reader.Reader(token, discord))
            token.write_text("secret")
            self.assertNotIn("Discord", tool.get_setup())  # a bot alone can't do anything
            webhook.write_text("https://discord.com/api/webhooks/1/secret")
            self.assertIn("set up with Discord, Wikipedia", tool.get_setup())
            self.assertNotIn("secret", tool.get_setup())
            token.unlink()
            self.assertIn("set up with Discord for posting only, Wikipedia", tool.get_setup())

    def test_another_service(self):
        service = openai_style.OpenAIStyle("https://api.openai.com/v1", "openai/gpt-9:mini")
        self.setup.service, self.setup.models = service.name, service.describe()
        self.assertTrue(self.setup.describe("ai_model").endswith("I ask OpenAI, with the model openai gpt 9 mini."))
        service = openai_style.OpenAIStyle("https://api.groq.com/openai/v1", "a/b-1,c")
        self.assertEqual(service.describe(), "Groq, with the model a b 1, and then c if it can't answer")
        self.assertIn("ask OpenAI when I need help", self.setup.describe("all"))

    def test_every_topic_can_be_spoken(self):
        for topic in about.TOPICS:
            text = self.setup.describe(topic)
            self.assertEqual(speakable(text), text)
        self.assertRaises(ValueError, self.setup.describe, "password")


if __name__ == "__main__":
    unittest.main()
