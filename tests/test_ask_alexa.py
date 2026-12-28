# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Which requests go to Alexa, and what becomes of the reply. Nothing here needs h2, or Amazon."""
import io
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

VOICE = Path(__file__).resolve().parent.parent / "voice"
sys.path.insert(0, str(VOICE))
import ask_alexa  # noqa: E402
import commands  # noqa: E402
import local  # noqa: E402
import speech  # noqa: E402
import tools  # noqa: E402
import voice_loop  # noqa: E402
from assistant import SpokenError  # noqa: E402
from phrases import PHRASES  # noqa: E402
from spoken import Spoken  # noqa: E402

REAL_SETTINGS = ask_alexa.SETTINGS
FOR_ALEXA = {
    "Ask Alexa to turn off the light.": "turn off the light.", "Can you please ask Alexa to play jazz?": "play jazz?",
    "Please tell Alexa to turn on the fan": "turn on the fan", "Alexa, what time is it?": "what time is it?",
    "Hey Alexa. Turn on the fan.": "Turn on the fan.", "Alexa turn on the fan": "turn on the fan",
    "Hey Jarvis, ask Alexa to stop the music": "stop the music", "Okay, ask Alexa to please dim the lamp": "dim the lamp",
    # As Whisper may write it.
    "Ask a lecture what time it is.": "what time is it?", "Ask a like, so what time it is.": "what time is it?",  # heard on a Pi
    "an Alexa to tell a joke": "tell a joke", "Hey Jarvis, an Alexa to turn off the light.": "turn off the light.",
    "Do ask Alexa what time it is.": "what time is it?",  # a Pi heard "do ask Discord"
    "Ask a lexa to turn it off": "turn it off", "Asked Alexa to turn it off": "turn it off",
    "Ask Elexa too turn it off": "turn it off", "Ask, Alexa, to turn it off": "turn it off", "Ilexa, turn it off": "turn it off",
    # Turned round.
    "Ask Alexa what the weather is.": "what is the weather?", "Ask Alexa what the weather is like in Paris": "what is the weather like in Paris?",
    "Ask Alexa what the weather will be tomorrow.": "what will the weather be tomorrow?", "Ask Alexa what time it is": "what time is it?",
    "Ask Alexa how old the king is.": "how old is the king?", "Ask Alexa if it will rain": "will it rain?",
    "Ask Alexa whether it's going to rain.": "is it going to rain?", "Ask Alexa if the front door is locked": "is the front door locked?",
    "Ask Alexa if I have any messages.": "do I have any messages.", "Ask Alexa for the news": "give me the news",
    "Ask Alexa about the moon": "tell me about the moon", "Tell Alexa that I'm home": "I'm home",
    "Ask Alexa for me what time it is.": "what time is it?", "Please ask Alexa for me to turn it off": "turn it off",
    # With something before it.
    "Hey, ask Alexa to turn it off": "turn it off", "Um, ask Alexa to turn it off": "turn it off", "Go ask Alexa to turn it off": "turn it off",
    "Okay, Alexa, turn it off": "turn it off", "Alexa, can you hear me?": "can you hear me?", "Alexa is it raining": "is it raining",
    # Left alone.
    "Ask Alexa to-do list": "to-do list", "Ask Alexa to do list.": "to do list.",
    "Ask Alexa, what's the weather?": "what's the weather?", "Ask Alexa what is on my list": "what is on my list",
    "Ask Alexa how long it takes to boil an egg": "how long it takes to boil an egg", "Tell Alexa good night.": "good night.",
    "Ask Alexa two plus two": "two plus two",
    "Ask Alexa.": "", "Can you ask Alexa?": "", "Alexa?": "",
}
NOT_FOR_ALEXA = ["An Alexa is a speaker.", "Do I need an Alexa to turn on the light?", "An Alexa to-do list.", "What can an Alexa do?",
                 "Tell a lecture hall to be quiet.", "What is a lecture?", "Ask the lecturer to call.", "Ask a lecturer to call.",
                 "Who made Alexa?", "Alexa is made by whom?", "Alexa's birthday is in June.", "Ask Alexa's mother.", "What is Alexa?",
                 "Tell me about Alexa.", "Alexa and Siri had a chat.", "Ask Alexander to call.", "How do I ask Alexa to stop?",
                 "Add ask Alexa to my list.", "Turn the light on.", "Ask Wikipedia about Alexa.", "Tell a lie.", "Tell Discord I asked Alexa.", "",
                 "Tell Alex a joke.", "Ask Alex a question.", "Tell Alexis I'll be late.", "Ask Alexis to call.", "Alexa Chung is a model.",
                 "Alexa can hear me, right?", "Alexa is the best.", "Alexa, Siri and Google are assistants.", "Alexa-enabled lamps", "Alexa.com is down.",
                 "Ask Alexa to turn it off and ask Wikipedia about Mars.", "Alexa, turn it off. Then tell Discord I'm home."]


class RequestTest(unittest.TestCase):
    def setUp(self):
        for name, value in (("alexa", True), ("wake_phrase", "Hey Jarvis")):
            patcher = mock.patch.object(ask_alexa.setup, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_what_alexa_hears(self):
        for text, request in FOR_ALEXA.items():
            self.assertEqual(ask_alexa.request_for_alexa(text), request, text)

    def test_only_mentioned(self):
        for text in NOT_FOR_ALEXA:
            self.assertIsNone(ask_alexa.request_for_alexa(text), text)

    def test_when_alexa_wakes_the_pi(self):
        """Then the name means the Pi, even if the button was used."""
        with mock.patch.object(ask_alexa.setup, "wake_phrase", PHRASES["alexa"].words):
            self.assertIsNone(ask_alexa.request_for_alexa("Alexa, turn the light on."))
            self.assertEqual(ask_alexa.request_for_alexa("Alexa, ask Alexa to turn it on"), "turn it on")


class AlexaTestCase(unittest.TestCase):
    def setUp(self):
        self.small = False
        self.alexa = mock.Mock()
        self.alexa.ask.side_effect = lambda _, answering: self.reply
        self.reply = Spoken("Okay.", b"mp3")
        self.tools = mock.Mock()
        self.tools.call.return_value = "Done."
        self.light = self.tools.light
        self.service = mock.Mock(return_value="The service answered.")
        for patcher in (mock.patch.dict(sys.modules, {"alexa": mock.Mock(**{"load.side_effect": self.load}), "h2": mock.Mock(), "h2.connection": mock.Mock()}),
                        mock.patch.object(ask_alexa, "SETTINGS", Path(__file__)),  # any file
                        mock.patch("memory.size", lambda: "small" if self.small else "medium"),
                        mock.patch.object(ask_alexa.setup, "alexa", False), mock.patch.object(ask_alexa.setup, "service", "Google"),
                        mock.patch.object(ask_alexa.setup, "wake_phrase", "Hey Jarvis")):
            patcher.start()
            self.addCleanup(patcher.stop)
        speech.stopped.clear()
        self.addCleanup(speech.stopped.clear)
        self.destination = self.make(local.LocalFirst(self.tools, self.service))

    def load(self, make_speech, cancelled):
        self.assertIs(make_speech, speech.recording)
        self.assertFalse(cancelled())
        speech.stopped.set()
        self.assertTrue(cancelled())
        speech.stopped.clear()
        return self.alexa

    def make(self, destination):
        with redirect_stdout(io.StringIO()):
            return ask_alexa.with_alexa(destination, self.light)

    def ask(self, text, destination=None):
        self.out = io.StringIO()
        with redirect_stdout(self.out), redirect_stderr(io.StringIO()):
            return voice_loop.ask(destination or self.destination, text)

    def sent(self):
        """What Alexa was asked since the last time."""
        requests = [c.args[0] for c in self.alexa.ask.call_args_list]
        self.alexa.ask.reset_mock()
        return requests


def destinations(test):
    """One of each kind."""
    first = local.LocalFirst(test.tools, test.service)
    return {"usual": first, "local only, or no key": local.LocalFirst(test.tools, None, "I can't."), "--no-local": voice_loop.without_local(first),
            "echo": voice_loop.DESTINATIONS["echo"](None)}


class RoutingTest(AlexaTestCase):
    def test_goes_to_alexa_before_anything_else(self):
        for name, destination in destinations(self).items():
            with self.subTest(name):
                self.assertIs(self.ask("Ask Alexa to set the volume to 50.", self.make(destination)), self.reply)
                self.assertEqual(self.sent(), ["set the volume to 50."])
                self.tools.call.assert_not_called()
                self.service.assert_not_called()

    def test_the_rest_goes_where_it_did(self):
        self.assertEqual(self.ask("Set the volume to 50."), "Done.")
        self.assertEqual(self.ask("Who made Alexa?"), "The service answered.")
        self.assertEqual(self.ask("Never mind."), "")
        no_local = self.make(voice_loop.without_local(local.LocalFirst(self.tools, self.service)))
        self.assertEqual(self.ask("Set the volume to 50.", no_local), "The service answered.")
        self.assertEqual(self.sent(), [])

    def test_never_mind(self):
        for text in ("Ask Alexa to turn it off, never mind.", "Alexa, never mind.", "Tell Alexa to forget it."):
            self.assertEqual(self.ask(text), "", text)
        self.assertEqual(self.sent(), [])

    def test_h2_is_not_needed_to_start(self):
        """Nor is alexa.py loaded, or anything printed, if she isn't set up."""
        code = ("import sys, pathlib; sys.modules['h2'] = None; import ask_alexa, voice_loop; ask_alexa.SETTINGS = pathlib.Path('/nowhere/alexa.json'); "
                "ask_alexa.memory.size = lambda: 'medium'; "
                "voice_loop.with_alexa(print, None); assert 'alexa' not in sys.modules")
        done = subprocess.run([sys.executable, "-c", code], cwd=VOICE, check=True, capture_output=True)
        self.assertEqual((done.stdout, done.stderr), (b"", b""))

    def test_the_program_uses_it(self):
        with mock.patch.dict(sys.modules, gpiozero=mock.Mock()), mock.patch("voice_loop.signal.signal"), \
                mock.patch("sys.argv", ["voice_loop.py", "--destination", "local", "--text", "Ask Alexa to turn it off."]), \
                redirect_stdout(io.StringIO()):
            voice_loop.main()
        self.assertEqual(self.sent(), ["turn it off."])

    def test_the_summary_says_what_goes_to_amazon(self):
        for destination in (self.destination, self.make(local.LocalFirst(self.tools, None))):
            said = self.ask("What can you do locally?", destination)
            self.assertIn("goes to Amazon", said)
            self.assertTrue(said.endswith((commands.GOES_TO_GOOGLE, commands.STAYS_HERE)))  # so it wasn't cut short

    def test_the_light(self):
        self.alexa.ask.side_effect = lambda _, **more: self.assertEqual(self.light.mock_calls, [mock.call.waiting()])
        self.ask("Ask Alexa to stop the music.")
        self.assertEqual(self.light.mock_calls, [mock.call.waiting(), mock.call.working()])
        self.light.reset_mock()
        self.alexa.ask.side_effect = SpokenError("No.")
        self.ask("Ask Alexa to stop the music.")
        self.assertEqual(self.light.mock_calls, [mock.call.waiting(), mock.call.working()])

    def test_failures(self):
        self.alexa.ask.side_effect = SpokenError("I can't reach Alexa.")
        self.assertEqual(self.ask("Ask Alexa to turn it off."), "I can't reach Alexa.")
        self.assertEqual(self.ask("Say that again."), "I can't reach Alexa.")
        self.alexa.ask.side_effect = KeyError("directive")
        self.assertEqual(self.ask("Ask Alexa to turn it off."), "Sorry, I couldn't get a reply.")
        self.assertEqual(self.ask("Say that again."), "I couldn't get a reply.")
        self.assertEqual(self.ask("Why is the sky blue?"), "The service answered.")


class PartlyForAlexaTest(AlexaTestCase):
    """The Pi must not do part of a request for Alexa as if it was for the Pi."""

    def test_passed_on_as_a_whole(self):
        for text in ("Ask Wikipedia about Mars and ask Alexa to turn off the lights.", "Ask Wikipedia about Mars. Alexa, turn off the light.",
                     "Turn the light on. Alexa, turn the light off.", "Tell Discord that I'm home and ask Alexa to turn on the lamp.",
                     "Take a note. Buy milk. Ask Alexa to turn the light off.", "Ask Alexa to turn it off and ask Wikipedia about Mars."):
            self.assertEqual(self.ask(text), "The service answered.", text)
            self.service.assert_called_once_with(text)
            self.service.reset_mock()
        self.tools.call.assert_not_called()
        self.assertEqual(self.sent(), [])

    def test_alexa_can_still_wake_the_pi(self):
        with mock.patch.object(ask_alexa.setup, "wake_phrase", "Alexa"):
            self.assertEqual(self.ask("Alexa, turn the light on."), "Done.")


class WithoutAlexaTest(AlexaTestCase):
    """She isn't set up, as for most people, or can't be used."""

    ASKING = ("Ask Alexa to turn off the lights.", "Hey Jarvis, can you ask Alexa what time it is?", "Tell Alexa I'm home.", "Ask Alexa.",
              "Ask Alexa to turn it off and ask Wikipedia about Mars.")

    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(ask_alexa, "SETTINGS", Path("/nowhere/alexa.json"))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.destination = self.make(local.LocalFirst(self.tools, self.service))

    def test_one_short_reply_and_nothing_is_sent(self):
        for name, destination in destinations(self).items():
            for text in self.ASKING:
                with self.subTest(name, text=text):
                    self.assertEqual(self.ask(text, self.make(destination)), "Alexa isn't set up on this device.")
        self.service.assert_not_called()
        self.tools.call.assert_not_called()
        self.assertEqual(self.sent(), [])

    def test_it_is_not_a_question(self):
        for reply in (ask_alexa.NOT_SET_UP, ask_alexa.TOO_SMALL, ask_alexa.NOT_AVAILABLE):
            self.assertFalse(voice_loop.is_question(reply))

    def test_the_rest_goes_where_it_did(self):
        self.assertFalse(hasattr(self.destination, "take_answer"))  # so the loop treats answers as before
        self.assertEqual(self.ask("Alexa, turn the light on."), "Done.")  # the name may mean the Pi
        for text in ("Alexa, why is the sky blue?", "Who made Alexa?", "Alexa's birthday is in June."):
            self.assertEqual(self.ask(text), "The service answered.")
            self.service.assert_called_with(text)
        self.assertEqual(self.ask("Never mind."), "")
        self.assertEqual(self.ask("Ask Alexa to turn it off, never mind."), "")

    def test_what_was_heard(self):
        for destination in map(self.make, destinations(self).values()):
            self.ask("Ask Alexa to turn it off.", destination)
            self.assertEqual(self.ask("Say that again.", destination), ask_alexa.NOT_SET_UP)
            self.assertEqual(self.ask("What did you hear?", destination),
                             "I heard: Ask Alexa to turn it off. Alexa isn't set up on this device.")
        self.service.assert_not_called()
        self.ask("Turn the light on.")
        self.assertEqual(self.ask("Say that again."), "Done.")

    def test_she_is_not_mentioned(self):
        self.assertFalse(ask_alexa.setup.alexa)
        said = self.ask("What can you do locally?") + "".join(map(ask_alexa.setup.describe, ("ai_model", "all")))
        self.assertNotIn("Alexa", said)
        self.assertNotIn("Amazon", said)

    def test_set_up_but_broken(self):
        """Then one line is logged, by load() itself if that returns nothing."""
        for modules, logged in (({"h2": None, "h2.connection": None}, 1), ({"alexa": mock.Mock(**{"load.side_effect": ValueError("secret")})}, 1),
                                ({"alexa": mock.Mock(**{"load.return_value": None})}, 0)):
            with mock.patch.dict(sys.modules, modules), mock.patch.object(ask_alexa, "SETTINGS", Path(__file__)), \
                    redirect_stderr(io.StringIO()) as errors:
                destination = ask_alexa.with_alexa(self.service, self.light)
                self.assertEqual(errors.getvalue().count("\n"), logged)
                self.assertNotIn("secret", errors.getvalue())
                self.assertFalse(ask_alexa.setup.alexa)
                self.assertEqual(self.ask("Ask Alexa to turn it off.", destination), "Alexa isn't available right now.")
            self.service.assert_not_called()

    def test_set_up_since_the_start(self):
        """Then nobody has to restart the service."""
        for name, destination in destinations(self).items():
            with self.subTest(name), mock.patch.object(ask_alexa, "SETTINGS", Path("/nowhere/alexa.json")):
                destination = self.make(destination)
                self.assertEqual(self.ask("Ask Alexa to turn it off.", destination), ask_alexa.NOT_SET_UP)
                with mock.patch.object(ask_alexa, "SETTINGS", Path(__file__)):
                    self.ask("Why is the sky blue?", destination)
                    self.assertFalse(ask_alexa.setup.alexa)  # so other requests don't wait for her
                    self.assertEqual(self.ask("Ask Alexa to turn it off.", destination), self.reply)
                    self.assertEqual(self.sent(), ["turn it off."])
                    self.assertTrue(ask_alexa.setup.alexa)
                    self.assertTrue(hasattr(destination, "take_answer"))
                    self.assertEqual(self.ask("What did you hear?", destination), "I heard: Ask Alexa to turn it off. I sent it to Alexa.")
                    self.assertIs(destination.to_check(), self.alexa.reach)
        self.small = True
        destination = self.make(self.service)
        with mock.patch.object(ask_alexa, "load_alexa", side_effect=AssertionError("looked")):
            self.assertIsNone(destination.to_check())

    def test_too_little_memory(self):
        """Then nothing of hers is loaded, even if she was set up."""
        unusable = mock.Mock(**{"load.side_effect": AssertionError("loaded")})
        for small, set_up, reply in ((True, True, "Alexa needs a Pi with more memory."), (True, False, "Alexa needs a Pi with more memory."),
                                     (False, True, None), (False, False, "Alexa isn't set up on this device.")):
            self.small = small
            for name, destination in destinations(self).items():
                with self.subTest(name, small=small, set_up=set_up), redirect_stderr(io.StringIO()) as errors, \
                        mock.patch.dict(sys.modules, {"alexa": unusable, "h2": None, "h2.connection": None} if reply else {}), \
                        mock.patch.object(ask_alexa, "SETTINGS", Path(__file__ if set_up else "/nowhere/alexa.json")):
                    destination = ask_alexa.with_alexa(destination, self.light)
                    self.assertEqual((errors.getvalue(), ask_alexa.setup.alexa), ("", reply is None))
                    self.assertEqual(self.ask("Ask Alexa to turn it off.", destination), reply or self.reply)
                    self.assertEqual(self.sent(), [] if reply else ["turn it off."])
        self.service.assert_not_called()

    def test_the_settings_file_is_the_same_one(self):
        self.assertIn('FILE = Path.home() / ".config" / "voice" / "alexa.json"', (VOICE / "alexa.py").read_text(encoding="utf-8"))
        self.assertEqual(REAL_SETTINGS, Path.home() / ".config" / "voice" / "alexa.json")


class AnswerTest(AlexaTestCase):
    """Conversations through the voice loop, where only the microphone, speaker and Whisper are not real."""

    def setUp(self):
        super().setUp()
        self.which = Spoken("Alexa answered.", b"which", expects_answer=True)
        self.replies = []
        self.alexa.ask.side_effect = lambda _, answering: self.replies.pop(0) if self.replies else self.reply

    def converse(self, *conversations, destination=None, phrase=PHRASES["jarvis"], by_button=False, speak=lambda _: True):
        """Each conversation has what is heard: a request, and then each answer. None is silence, and "tap" is a tap."""
        waiting, heard, said, button = [list(c) for c in conversations], [], [], mock.Mock()

        def wait_for_start(*_):
            self.assertEqual(heard, [])  # or the loop did not listen for an answer
            if not waiting:
                raise EOFError
            heard.extend(waiting.pop(0))
            return by_button, [(b"", -40)]

        def record(*_, **__):
            self.assertTrue(heard, "nobody was to be listened to")
            if (words := heard.pop(0)) == "tap":
                button.when_pressed()
            return None if words in (None, "tap") else words.encode()

        def say(reply):
            said.append(reply)
            return speak(reply)
        whisper = mock.Mock()
        whisper.transcribe.side_effect = lambda wav: wav.decode()
        with mock.patch.multiple(voice_loop, Microphone=mock.MagicMock(), load_wake_word=mock.DEFAULT, wait_for_start=wait_for_start,
                                 record_after_press=record, record_until_quiet=record, record_answer=record, speak=say,
                                 boost=lambda pcm: (pcm, 1), to_wav=lambda pcm: pcm), \
                mock.patch.object(voice_loop.setup, "whisper", "tiny"), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                self.assertRaises(EOFError):
            voice_loop.run_loop(whisper, destination or self.destination, button, self.light, mock.Mock(), phrase)
        return said[1:]  # after "Ready."

    def asked(self):
        """What Alexa was asked, and whether as an answer, since the last time."""
        requests = [(c.args[0], c.kwargs["answering"]) for c in self.alexa.ask.call_args_list]
        self.alexa.ask.reset_mock()
        return requests

    LAMP = "Ask Alexa to turn on the lamp."
    FIRST = ("turn on the lamp.", False)

    def test_the_answer_goes_to_alexa_if_she_was_just_set_up(self):
        with mock.patch.object(ask_alexa, "SETTINGS", Path("/nowhere/alexa.json")):
            destination = self.make(local.LocalFirst(self.tools, self.service))
        self.replies = [self.which]
        self.assertEqual(self.converse([self.LAMP, "The kitchen."], destination=destination), [self.which, "Okay."])
        self.assertEqual(self.asked(), [self.FIRST, ("The kitchen.", True)])

    def test_the_answer_goes_to_alexa(self):
        for by_button in (False, True):
            for answer in ("The kitchen.", "No.", "Turn the light on."):
                self.replies = [self.which]
                self.assertEqual(self.converse([self.LAMP, answer], by_button=by_button), [self.which, "Okay."])
                self.assertEqual(self.asked(), [self.FIRST, (answer, True)])
        self.replies = [self.which]
        self.converse([self.LAMP, "Alexa, the kitchen."])
        self.assertEqual(self.asked(), [self.FIRST, ("the kitchen.", True)])
        self.tools.call.assert_not_called()

    def test_an_unanswered_question_never_captures_a_request(self):
        for silence in (None, "tap", "[BLANK_AUDIO]"):
            for by_button in (False, True):
                with self.subTest(silence, by_button=by_button):
                    self.replies = [self.which]
                    said = self.converse([self.LAMP, silence], ["Read my last note."], by_button=by_button)
                    self.assertEqual(said, [self.which, "Done."])
                    self.assertEqual(self.asked(), [self.FIRST])

    def test_a_question_that_was_cut_short(self):
        self.replies = [self.which]
        speak = lambda reply: reply is self.which and speech.stop()  # noqa: E731
        self.assertEqual(self.converse([self.LAMP], ["Read my last note."], speak=speak), [self.which, "Done."])
        self.assertEqual(self.asked(), [self.FIRST])

    def test_after_the_last_answer_in_a_row(self):
        self.replies = [self.which] * 3
        self.converse([self.LAMP, "The kitchen.", "The big one."], ["Read my last note."])
        self.assertEqual(self.asked(), [self.FIRST, ("The kitchen.", True), ("The big one.", True)])

    def test_no_listening_after_a_statement(self):
        self.reply = Spoken("Anything else?", b"mp3")
        self.assertEqual(self.converse([self.LAMP]), ["Anything else?"])

    def test_no_listening_if_the_question_could_not_be_played(self):
        self.replies = [self.which]
        self.assertEqual(self.converse([self.LAMP], speak=lambda _: False), [self.which])

    def test_the_answer_is_for_something_else(self):
        for answer, request in (("Ask Wikipedia about Mars.", None), ("Um, tell Discord I'm home.", None),
                                ("The kitchen. And ask Wikipedia about Mars.", None), ("Hey Jarvis, read my last note.", None),
                                ("Ask Alexa to stop the music.", ("stop the music.", False))):
            self.replies = [self.which]
            self.converse([self.LAMP, answer])
            self.assertEqual(self.asked(), [self.FIRST] + [request] * bool(request), answer)

    def test_never_mind(self):
        for answer in ("Never mind.", "Alexa, never mind.", "The kitchen, never mind."):
            self.replies = [self.which]
            self.assertEqual(self.converse([self.LAMP, answer]), [self.which])
            self.assertEqual(self.asked(), [self.FIRST])

    def test_only_the_wake_phrase(self):
        self.replies = [self.which]
        self.assertEqual(self.converse([self.LAMP, "Hey Jarvis."]), [self.which])
        self.assertEqual(self.asked(), [self.FIRST])

    def test_nothing_after_the_name(self):
        self.assertEqual(self.converse(["Ask Alexa.", "What's the weather?"]), [ask_alexa.NOTHING_ASKED, "Okay."])
        self.assertEqual(self.asked(), [("What's the weather?", False)])
        self.assertEqual(self.converse(["Ask Alexa.", None], ["Read my last note."]), [ask_alexa.NOTHING_ASKED, "Done."])
        self.assertEqual(self.asked(), [])

    def test_hearing_the_question_again(self):
        self.replies = [self.which]
        said = self.converse([self.LAMP, "Say that again.", "The kitchen."])
        self.assertEqual([r.audio for r in said], [b"which", b"which", b"mp3"])
        self.assertEqual(self.asked(), [self.FIRST, ("The kitchen.", True)])
        self.replies = [self.which]
        said = self.converse([self.LAMP, None], ["Say that again."])  # too late to answer, so it doesn't listen
        self.assertEqual([r.audio for r in said], [b"which", b"which"])

    def test_questions_from_elsewhere(self):
        """The service still gets the answers to its own, without the wake phrase."""
        self.service.side_effect = ["How long?", "Set."]
        no_local = self.make(voice_loop.without_local(local.LocalFirst(self.tools, self.service)))
        self.assertEqual(self.converse(["Start it.", "Hey Jarvis, ten."], destination=no_local), ["How long?", "Set."])
        self.assertEqual([c.args[0] for c in self.service.call_args_list], ["Start it.", "ten."])
        self.assertEqual(self.asked(), [])
        # Even if Alexa's own was left unanswered.
        self.replies, self.service.side_effect = [self.which], ["How long?", "Set."]
        self.converse([self.LAMP, None], ["Start it.", "Ten."], destination=no_local)
        self.assertEqual(self.asked(), [self.FIRST])


class RecallTest(AlexaTestCase):
    def test_after_alexa(self):
        no_local = self.make(voice_loop.without_local(local.LocalFirst(self.tools, self.service)))
        for destination in (self.destination, no_local):
            self.ask("Ask Alexa to turn it off.", destination)
            self.assertIn("Sent to Alexa: turn it off.", self.out.getvalue())
            again = self.ask("Say that again.", destination)
            self.assertIsInstance(again, Spoken)
            self.assertEqual((again, again.audio), ("Okay.", b"mp3"))
            self.assertEqual(self.ask("What did you hear?", destination), "I heard: Ask Alexa to turn it off. I sent it to Alexa.")
        self.assertEqual(len(self.sent()), 2)

    def test_after_a_dismissal(self):
        self.ask("Ask Alexa to turn it off.")
        self.assertEqual(self.ask("Never mind."), "")
        self.assertEqual(self.ask("Say that again.").audio, b"mp3")

    def test_nothing_to_say(self):
        self.reply = ""
        self.assertEqual(self.ask("Ask Alexa to turn it off."), "")
        self.assertEqual(self.ask("Say that again."), "Alexa had nothing to say.")

    def test_another_request_is_the_last_one(self):
        self.ask("Ask Alexa to turn it off.")
        self.ask("Turn the light on.")
        self.assertEqual(self.ask("Say that again."), "Done.")
        self.assertIn("I handled it myself", self.ask("What did you hear?"))

    def test_the_pi_does_not_follow_up_an_older_request(self):
        self.ask("Turn the light on.")
        self.ask("Ask Alexa to turn off the lamp.")
        self.tools.call.reset_mock()
        self.assertEqual(self.ask("Do it again."), "The service answered.")
        self.tools.call.assert_not_called()


if __name__ == "__main__":
    unittest.main()
