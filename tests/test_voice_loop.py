# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Tests that need no Pi hardware: python3 -m unittest discover tests"""
import array
import email
import http.server
import io
import json
import sys
import threading
import tempfile
import unittest
import wave
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import moonshine  # noqa: E402
import parakeet  # noqa: E402
import voice_loop  # noqa: E402
from assistant import SpokenError  # noqa: E402
from spoken import Spoken  # noqa: E402

NO_ALEXA = mock.Mock(**{"load.return_value": None})  # so that main() never finds a real one


class FakeWhisper:
    def __init__(self, text):
        self.text = text

    def transcribe(self, wav):
        return self.text


class VoiceLoopTest(unittest.TestCase):
    def test_sound_labels_are_not_speech(self):
        for text in ("", " [BLANK_AUDIO]\n", "(wind blowing)", " ... ", " You\n", "you.", "So", " And...\n"):
            self.assertEqual(voice_loop.clean_transcript(text), "")

    def test_speech_is_kept_on_one_line(self):
        self.assertEqual(voice_loop.clean_transcript(" Hello\n there. [MUSIC]"), "Hello there.")

    def test_tomorrow_as_two_words(self):
        for heard, meant in (("Remind me to go to Lowes to morrow.", "Remind me to go to Lowes tomorrow."),
                             ("To morrow's weather", "Tomorrow's weather"), ("Is it far to Morrow?", "Is it far to Morrow?")):
            self.assertEqual(voice_loop.clean_transcript(heard), meant)

    def test_sentences_with_noise_words_are_kept(self):
        for text in ("Who are you?", "So what's the weather?", "And tomorrow?", "So so"):
            self.assertEqual(voice_loop.clean_transcript(text), text)

    def test_wav_format_with_odd_trailing_byte(self):
        with wave.open(io.BytesIO(voice_loop.to_wav(b"\0" * 3201))) as w:
            self.assertEqual((w.getframerate(), w.getnchannels(), w.getnframes()), (16000, 1, 1600))

    def test_quiet_speech_is_boosted_despite_offset_and_click(self):
        quiet = array.array("h", [9 + (400 if i % 2 else -400) for i in range(16000)])
        quiet[100] = 32000  # button click
        louder, gain = voice_loop.boost(quiet.tobytes())
        self.assertAlmostEqual(gain, 40, delta=1)
        self.assertAlmostEqual(max(array.array("h", louder)[200:]), 16000, delta=400)

    def test_boost_is_capped_and_never_lowers_or_overflows(self):
        self.assertEqual(voice_loop.boost(array.array("h", [1, -1] * 800).tobytes())[1], voice_loop.MAX_BOOST)
        self.assertEqual(voice_loop.boost(array.array("h", [32767, -32768] * 800).tobytes())[1], 1.0)
        self.assertEqual(voice_loop.boost(b""), (b"", 1.0))

    def test_text_goes_to_destination(self):
        self.assertEqual(voice_loop.answer(FakeWhisper(" Hi."), b"", voice_loop.DESTINATIONS["echo"](None)),
                         "You said: Hi.")

    def test_silence_never_reaches_destination(self):
        reply = voice_loop.answer(FakeWhisper("[BLANK_AUDIO]"), b"", self.fail)
        self.assertIn("didn't catch", reply)

    def test_false_alarm_says_nothing(self):
        self.assertEqual(voice_loop.answer(FakeWhisper("Hey Jarvis."), b"", self.fail, lambda text: ""), "")
        remove = voice_loop.PHRASES["jarvis"].remove_from
        for text in ("So", "Hey Jarvis. And"):  # both made out of noise
            self.assertEqual(voice_loop.answer(FakeWhisper(text), b"", self.fail, remove), "")
        self.assertIn("didn't catch", voice_loop.answer(FakeWhisper("So"), b"", self.fail))  # after a tap

    def test_failing_destination_gives_a_spoken_error(self):
        def broken(_):
            raise OSError("no network")
        self.assertIn("couldn't get a reply", voice_loop.answer(FakeWhisper("Hi."), b"", broken))

    def test_explained_failure_is_spoken(self):
        def refuse(_):
            raise SpokenError("Google didn't accept my key.")
        self.assertEqual(voice_loop.answer(FakeWhisper("Hi."), b"", refuse), "Google didn't accept my key.")


class DestinationTest(unittest.TestCase):
    def test_gemini_is_the_default(self):
        made = mock.Mock(side_effect=SystemExit)
        with mock.patch.dict(voice_loop.DESTINATIONS, gemini=made), mock.patch("sys.argv", ["voice_loop.py", "--text", "Hi."]), \
                mock.patch.dict(sys.modules, gpiozero=mock.Mock()), \
                self.assertRaises(SystemExit):
            voice_loop.main()
        made.assert_called_once()

    def test_missing_key_means_local_only(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch("gemini.KEY_FILE", Path(folder) / "key"), \
                mock.patch("destinations.setup") as setup, mock.patch("destinations.print", create=True):
            for content in (None, " \n"):
                if content:
                    (Path(folder) / "key").write_text(content)
                setup.service = "Google"
                ask = voice_loop.DESTINATIONS["gemini"](mock.Mock())
                self.assertIn("without a Gemini key", ask("Why is the sky blue?"))
                self.assertEqual(setup.service, "")
            (Path(folder) / "key").write_text("k")
            setup.service = "Google"
            self.assertIsNotNone(voice_loop.DESTINATIONS["gemini"](mock.Mock()).other)
            self.assertEqual(setup.service, "Google")
            self.assertIn("no A I service", voice_loop.DESTINATIONS["local"](mock.Mock())("Why is the sky blue?"))


    def test_no_local_sends_everything_to_the_service(self):
        local, service = voice_loop.DESTINATIONS["local"](mock.Mock()), mock.Mock(return_value="Hi.")
        first = type(local)(mock.Mock(), service)
        self.assertEqual(voice_loop.without_local(first)("Never mind."), "Hi.")
        self.assertEqual(first("Never mind."), "")
        with mock.patch("destinations.print", create=True) as shown:
            self.assertIs(voice_loop.without_local(local), local)  # or nothing would answer
        shown.assert_called_once()
        echo = voice_loop.DESTINATIONS["echo"](None)
        self.assertIs(voice_loop.without_local(echo), echo)

    def test_no_local_option(self):
        local_first = type(voice_loop.DESTINATIONS["local"](mock.Mock()))
        for options, asked in (([], 0), (["--no-local"], 1)):
            service = mock.Mock(return_value="Hi.")
            with mock.patch.dict(voice_loop.DESTINATIONS, openai=lambda tools: local_first(tools, service)), \
                    mock.patch("sys.argv", ["voice_loop.py", "--destination", "openai", *options, "--text", "Never mind."]), \
                    mock.patch.dict(sys.modules, gpiozero=mock.Mock(), alexa=NO_ALEXA), mock.patch("voice_loop.signal.signal"), mock.patch("sys.stdout"):
                voice_loop.main()
            self.assertEqual(service.call_count, asked)
        with mock.patch("sys.argv", ["voice_loop.py", "--destination", "local", "--no-local"]), \
                mock.patch("sys.stderr"), self.assertRaises(SystemExit):
            voice_loop.main()


class FailureTest(unittest.TestCase):
    def test_one_failure_is_spoken_unless_whisper_stopped(self):
        whisper = mock.Mock()
        whisper.transcribe.side_effect = TimeoutError("slow")
        ask = lambda: voice_loop.respond_safely(whisper, self.fail, mock.Mock(), bytes(3200), None)  # noqa: E731
        with mock.patch.object(voice_loop.setup, "whisper", "tiny", create=True), mock.patch("voice_loop.sys.stderr"):
            self.assertIn("went wrong", ask())
            whisper.check_running.side_effect = RuntimeError("whisper-server stopped")
            with self.assertRaises(RuntimeError):
                ask()


class HeadStartTest(unittest.TestCase):
    def setUp(self):
        for name in ("print", "sys.stderr"):
            patcher = mock.patch(f"voice_loop.{name}", create=True)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.whisper = mock.Mock()
        self.whisper.transcribe.side_effect = lambda wav: f"{len(wav)} bytes"
        self.head_start = voice_loop.HeadStart(self.whisper)

    @staticmethod
    def wav(pcm):
        """As respond() makes it."""
        return voice_loop.to_wav(voice_loop.boost(pcm)[0])

    def test_same_audio_is_transcribed_once(self):
        pcm = array.array("h", [100, -100] * 1600).tobytes()
        self.head_start.begin(pcm)
        self.assertEqual(self.head_start.transcribe(self.wav(pcm)), "6444 bytes")
        self.whisper.transcribe.assert_called_once_with(self.wav(pcm))

    def test_begins_again_once_free(self):
        self.head_start.begin(bytes(3200))
        self.head_start.thread.join()
        self.assertTrue(self.head_start.begin(bytes(6400)))
        self.assertEqual(self.head_start.transcribe(self.wav(bytes(6400))), "6444 bytes")
        self.assertEqual(self.whisper.transcribe.call_count, 2)

    def test_an_answer_is_used_only_once(self):
        self.head_start.begin(bytes(3200))
        for _ in range(2):
            self.head_start.transcribe(self.wav(bytes(3200)))
        self.assertEqual(self.whisper.transcribe.call_count, 2)

    def test_without_an_early_start(self):
        self.assertEqual(self.head_start.transcribe(self.wav(bytes(3200))), "3244 bytes")

    def test_a_failure_is_tried_again(self):
        self.whisper.transcribe.side_effect = [TimeoutError("slow"), "Hi."]
        self.head_start.begin(bytes(3200))
        self.assertEqual(self.head_start.transcribe(self.wav(bytes(3200))), "Hi.")

    def test_never_two_at_once(self):
        carry_on, running, most = threading.Event(), [], []

        def transcribe(wav):
            running.append(wav)
            most.append(len(running))
            self.assertTrue(carry_on.wait(5))
            running.pop()
            return f"{len(wav)} bytes"
        self.whisper.transcribe.side_effect = transcribe
        self.assertTrue(self.head_start.begin(bytes(3200)))
        self.assertFalse(self.head_start.begin(bytes(6400)))  # because the first is still going
        threading.Timer(0.05, carry_on.set).start()
        self.assertEqual(self.head_start.transcribe(self.wav(bytes(6400))), "6444 bytes")
        self.assertEqual(most, [1, 1])

    def test_dropping_frees_whisper_at_once(self):
        stopped = threading.Event()

        def transcribe(wav, dropped=None):
            if len(wav) == 3244:
                self.assertTrue(stopped.wait(5))
                self.assertTrue(dropped())
                raise ConnectionError("stopped")
            return "all of it"
        self.whisper.transcribe.side_effect = transcribe
        self.whisper.restart.side_effect = stopped.set
        head_start = voice_loop.HeadStart(self.whisper, can_drop=True)
        self.assertLess(head_start.after, self.head_start.after)
        head_start.begin(bytes(3200))
        head_start.drop()
        head_start.thread.join()
        self.assertTrue(head_start.begin(bytes(6400)))
        self.assertEqual(head_start.transcribe(self.wav(bytes(6400))), "all of it")
        head_start.drop()  # nothing is running
        self.whisper.restart.assert_called_once()

    def test_dropped_and_then_nothing_more_begins(self):
        """The rest is transcribed after the wait, as with no early start."""
        stopped = threading.Event()
        self.whisper.transcribe.side_effect = lambda wav, dropped=None: stopped.wait(5) and f"{len(wav)} bytes"
        self.whisper.restart.side_effect = stopped.set
        head_start = voice_loop.HeadStart(self.whisper, can_drop=True)
        head_start.begin(bytes(3200))
        head_start.drop()
        self.assertEqual(head_start.transcribe(self.wav(bytes(6400))), "6444 bytes")

    def test_dropped_before_it_was_sent(self):
        go = threading.Event()
        head_start = voice_loop.HeadStart(self.whisper, can_drop=True)
        with mock.patch.object(voice_loop, "boost", side_effect=lambda pcm: go.wait(5) and (pcm, 1.0)):
            head_start.begin(bytes(3200))
            head_start.drop()
            go.set()
            head_start.thread.join()
        self.whisper.transcribe.assert_not_called()

    def test_not_dropped_if_restarting_is_slow(self):
        go = threading.Event()
        self.whisper.transcribe.side_effect = lambda wav: go.wait(5) and ""
        self.head_start.begin(bytes(3200))
        self.head_start.drop()
        go.set()
        self.whisper.restart.assert_not_called()

    def test_a_stopped_whisper_is_still_noticed(self):
        self.whisper.transcribe.side_effect = OSError("refused")
        self.whisper.check_running.side_effect = RuntimeError("whisper-server stopped")
        self.head_start.begin(bytes(3200))
        with mock.patch.object(voice_loop.setup, "whisper", "tiny", create=True), self.assertRaises(RuntimeError):
            voice_loop.respond_safely(self.head_start, self.fail, mock.Mock(), bytes(3200), None)


class ButtonTest(unittest.TestCase):
    def setUp(self):
        speech = self.speech = voice_loop.speech
        speech.stopped.clear()
        self.addCleanup(speech.stopped.clear)
        self.pressed = threading.Event()

    def test_first_tap_ends_a_reply_and_the_next_asks(self):
        with voice_loop.conversation:
            voice_loop.on_press(self.pressed)
            self.assertEqual((self.speech.stopped.is_set(), self.pressed.is_set()), (True, False))
            voice_loop.on_press(self.pressed)
            self.assertTrue(self.pressed.is_set())

    def test_tap_when_idle_asks(self):
        voice_loop.on_press(self.pressed)
        self.assertEqual((self.speech.stopped.is_set(), self.pressed.is_set()), (False, True))

    def test_tap_during_transcription_means_nothing_is_done(self):
        whisper = mock.Mock()
        whisper.transcribe.side_effect = lambda _: self.speech.stop() or "Turn the light on."
        with mock.patch("sys.stdout"):
            self.assertEqual(voice_loop.answer(whisper, b"", self.fail), "")

    def requests(self, by_button, *taps):
        """Run the loop once for each request. taps has whether the button is tapped while it listens."""
        light, ears, button, taps = mock.Mock(), mock.Mock(), mock.Mock(), list(taps)

        def record(*args, early):
            self.assertFalse(args[-1]())  # a tap from before doesn't count
            if taps.pop(0):
                button.when_pressed()
                return None if args[-1]() else b"not cancelled"
            return b"request"

        class Done(Exception):
            pass
        with mock.patch.multiple(voice_loop, Microphone=mock.MagicMock(), load_wake_word=mock.DEFAULT, speak=mock.DEFAULT, setup=mock.DEFAULT,
                                 record_after_press=record, record_until_quiet=record,
                                 respond_safely=mock.DEFAULT, print=mock.DEFAULT, create=True) as made, \
                mock.patch.object(voice_loop, "wait_for_start", side_effect=[(by_button, [(b"", -40)])] * len(taps) + [Done]), \
                self.assertRaises(Done):
            made["respond_safely"].return_value = "Hi."
            voice_loop.run_loop(mock.Mock(), mock.Mock(), button, light, ears, mock.Mock(words="Hey Jarvis"))
        self.assertFalse(voice_loop.conversation.locked())
        self.assertEqual(light.listening.call_count, light.idle.call_count)
        self.assertEqual(light.mock_calls[-1], mock.call.idle())
        self.ears_stopped = [c.args[0] for c in ears.reply_ended.call_args_list]
        return [c.args[3] for c in made["respond_safely"].call_args_list], [c.args[0] for c in made["speak"].call_args_list][1:]

    def test_tap_while_listening_cancels_only_that_request(self):
        for by_button in (False, True):
            with self.subTest(by_button=by_button):
                self.assertEqual(self.requests(by_button, True), ([], []))
                self.assertEqual(self.ears_stopped, [True])
                self.assertEqual(self.requests(by_button, True, False), ([b"request"], ["Hi."]))
                self.assertEqual(self.requests(by_button, False, True, False), ([b"request"] * 2, ["Hi."] * 2))
                self.assertEqual(self.ears_stopped, [False, True, False])

    def converse(self, replies, answers, by_button=False):
        """Run the loop for one request. Returns what was passed on, and what was said."""
        light, ears, button, answers = mock.Mock(), mock.Mock(), mock.Mock(), list(answers)

        def answer(*args, early):
            self.assertTrue(voice_loop.conversation.locked())  # so no timer talks over the user
            if (heard := answers.pop(0)) == "tap":
                button.when_pressed()
                return None
            return heard

        class Done(Exception):
            pass
        with mock.patch.multiple(voice_loop, Microphone=mock.MagicMock(), load_wake_word=mock.DEFAULT, speak=mock.DEFAULT, setup=mock.DEFAULT,
                                 record_after_press=mock.DEFAULT, record_until_quiet=mock.DEFAULT, record_answer=answer,
                                 respond_safely=mock.DEFAULT, print=mock.DEFAULT, create=True) as made, \
                mock.patch.object(voice_loop, "wait_for_start", side_effect=[(by_button, [(b"", -40)]), Done]), \
                self.assertRaises(Done):
            made["record_after_press"].return_value = made["record_until_quiet"].return_value = b"request"
            made["respond_safely"].side_effect = replies
            voice_loop.run_loop(mock.Mock(), mock.Mock(), button, light, ears, mock.Mock(words="Hey Jarvis"))
        self.assertEqual(answers, [])
        self.assertEqual(light.mock_calls[-1], mock.call.idle())
        ears.reply_ended.assert_called_once()
        return [c.args[3] for c in made["respond_safely"].call_args_list], [c.args[0] for c in made["speak"].call_args_list][1:]

    def test_a_question_can_be_answered(self):
        for by_button in (False, True):
            self.assertEqual(self.converse(["How long?", "Set."], [b"ten"], by_button), ([b"request", b"ten"], ["How long?", "Set."]))

    def test_nobody_answers(self):
        self.assertEqual(self.converse(["How long?", ""], [None]), ([b"request", None], ["How long?"]))

    def test_a_tap_ends_the_wait_for_an_answer(self):
        self.assertEqual(self.converse(["How long?"], ["tap"]), ([b"request"], ["How long?"]))

    def test_only_two_answers_in_a_row(self):
        self.assertEqual(self.converse(["A?", "B?", "C?"], [b"1", b"2"]), ([b"request", b"1", b"2"], ["A?", "B?", "C?"]))

    def test_what_is_a_question(self):
        for reply, question in (("How long?", True), ('Did you mean "pins?"', True), ("Which one? ", True), ("It is noon.", False),
                                ("Why? Nobody knows.", False), ("", False)):
            self.assertEqual(voice_loop.is_question(reply), question, reply)

    def test_a_reply_with_its_own_sound_says_whether_it_is_a_question(self):
        for words in ("Which one?", "Alexa answered."):
            for expects_answer in (True, False):
                self.assertEqual(voice_loop.is_question(Spoken(words, b"mp3", expects_answer)), expects_answer)
        question = Spoken("Alexa answered.", b"mp3", expects_answer=True)
        self.assertEqual(self.converse([question, "Set."], [b"ten"]), ([b"request", b"ten"], [question, "Set."]))
        self.assertEqual(self.converse([Spoken("Which one?", b"mp3")], []), ([b"request"], ["Which one?"]))

    def test_no_answer_is_wanted_if_the_question_was_not_heard(self):
        for speak in (mock.Mock(side_effect=lambda _: self.speech.stop()), mock.Mock(side_effect=OSError)):
            self.speech.stopped.clear()
            with mock.patch.multiple(voice_loop, speak=speak, setup=mock.DEFAULT, print=mock.DEFAULT, create=True):
                self.assertFalse(voice_loop.say("How long?"))
            speak.assert_called_once()

    def announce(self, *taps):
        """taps has how long each announcement is heard before a tap, or None for no tap."""
        clock, taps, said = [100.0], list(taps), []

        def speak(text):
            said.append(text)
            if (tap := taps.pop(0)) is not None:
                clock[0] += tap
                self.speech.stop()
        with mock.patch.object(voice_loop, "speak", speak), mock.patch.object(self.speech, "started_after", 0), \
                mock.patch.object(voice_loop.time, "monotonic", lambda: clock[0]), \
                mock.patch.object(voice_loop.time, "sleep"), mock.patch("sys.stdout"):
            voice_loop.announce("Reminder: check the oven.")
        return len(said)

    def test_a_tap_from_before_does_not_hide_a_reminder(self):
        self.speech.stop()
        heard = []
        with mock.patch.object(voice_loop, "speak", lambda _: heard.append(self.speech.stopped.is_set())), mock.patch("sys.stdout"):
            voice_loop.announce("Reminder: check the oven.")
        self.assertEqual(heard, [False])

    def test_a_reminder_that_fails_does_not_block_the_next(self):
        speak = mock.Mock(side_effect=[OSError("no sound"), True])
        with mock.patch.object(voice_loop, "speak", speak), mock.patch("sys.stdout"):
            self.assertRaises(OSError, voice_loop.announce, "Reminder: check the oven.")
            self.assertFalse(voice_loop.conversation.locked())
            voice_loop.announce("Reminder: call Sam.")
        self.assertEqual(speak.call_args.args, ("Reminder: call Sam.",))

    def test_reminder_cut_off_at_once_is_said_again(self):
        self.assertEqual(self.announce(None), 1)
        self.assertEqual(self.announce(3), 1)
        self.assertEqual(self.announce(0.3, None), 2)
        self.assertEqual(self.announce(0.3, 0.3), 2)


class MoonshineTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.model = Path(folder.name)
        self.library = mock.MagicMock()
        for patcher in (mock.patch("moonshine.MODEL", self.model), mock.patch.dict(sys.modules, sherpa_onnx=self.library)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_transcribes_the_samples(self):
        for file in moonshine.FILES.values():
            (self.model / file).touch()
        recognizer = self.library.OfflineRecognizer.from_moonshine_v2.return_value
        recognizer.create_stream.return_value.result.text = " Hi."
        hears = moonshine.Moonshine()
        self.assertEqual(hears.transcribe(voice_loop.to_wav(array.array("h", [0, 16384, -32768]).tobytes())), " Hi.")
        recognizer.create_stream.return_value.accept_waveform.assert_called_with(16000, [0, 0.5, -1])

    def test_not_installed(self):
        with self.assertRaisesRegex(RuntimeError, "encoder_model.ort.*install-downloads"):
            moonshine.Moonshine()
        with mock.patch.dict(sys.modules, sherpa_onnx=None), self.assertRaisesRegex(RuntimeError, "install-downloads"):
            moonshine.Moonshine()

    def test_parakeet(self):
        with mock.patch("parakeet.MODEL", self.model):
            for file in parakeet.FILES.values():
                (self.model / file).touch()
            with self.assertRaisesRegex(RuntimeError, "Parakeet model not found: encoder.int8.weights.*install-downloads.sh USER@HOST parakeet"):
                parakeet.Parakeet()
            with mock.patch("parakeet.find_spec"):
                self.assertFalse(parakeet.installed())
                (self.model / parakeet.WEIGHTS).touch()
                self.assertTrue(parakeet.installed())
            made = self.library.OfflineRecognizer.from_transducer
            made.return_value.create_stream.return_value.result.text = " Hi."
            hears = parakeet.Parakeet()
            self.assertEqual(hears.transcribe(voice_loop.to_wav(bytes(3200))), " Hi.")
            self.assertEqual(made.call_args.kwargs["joiner"], str(self.model / "joiner.int8.onnx"))
        self.assertEqual(voice_loop.HeadStart(hears).after, voice_loop.EARLY)

    def start(self, *options, small, size="large", parakeet_installed=False, parakeet_error=None):
        """Which one main() loads."""
        with mock.patch.dict(sys.modules, gpiozero=mock.MagicMock(), alexa=NO_ALEXA), mock.patch.object(sys, "argv", ["voice_loop.py", *options]), \
                mock.patch("parakeet.Parakeet", side_effect=parakeet_error) as heavy, mock.patch("parakeet.installed", return_value=parakeet_installed), mock.patch.object(voice_loop, "describe_parakeet"), \
                mock.patch.multiple(voice_loop, Moonshine=mock.DEFAULT, Whisper=mock.DEFAULT, run_loop=mock.DEFAULT,
                                    describe_moonshine=mock.DEFAULT, describe_whisper=mock.DEFAULT, Tools=mock.DEFAULT,
                                    choose_model=mock.DEFAULT, load_piper=mock.DEFAULT, print=mock.DEFAULT, create=True) as made, \
                mock.patch("voice_loop.signal.signal"), mock.patch("memory.size", return_value="small" if small else size), \
                mock.patch("speech.should_use_piper", return_value=not small), mock.patch("speech.rhvoice", True):
            voice_loop.main()
            self.voices = [name for name, used in (("piper", made["load_piper"].called), ("rhvoice", voice_loop.speech.rhvoice)) if used]
        self.model_asked_for = made["choose_model"].call_args and made["choose_model"].call_args.args[0]
        return [name for name in ("Moonshine", "Whisper") if made[name].called] + ["Parakeet"] * heavy.called

    def test_voices(self):
        """RHVoice is also there in case Piper fails."""
        for options, small, voices in (((), False, ["piper", "rhvoice"]), ((), True, ["rhvoice"]),
                                       (("--tts", "piper"), True, ["piper", "rhvoice"]), (("--tts", "rhvoice"), False, ["rhvoice"]),
                                       (("--tts", "flite"), False, [])):
            with self.subTest(options=options, small=small):
                self.start("--destination", "echo", *options, small=small)
                self.assertEqual(self.voices, voices)

    def test_whisper_models(self):
        for options, model in (((), None), (("--stt", "whisper"), None), (("--stt", "whisper-base"), "base"),
                               (("--stt", "whisper-tiny"), "tiny"), (("--stt", "whisper-small"), "small")):
            with self.subTest(options):
                self.assertEqual(self.start("--destination", "echo", *options, small=False), ["Whisper"])
                self.assertEqual(self.model_asked_for, model)

    def test_only_with_enough_memory(self):
        self.assertEqual(self.start("--destination", "echo", "--stt", "moonshine", small=False), ["Moonshine"])
        self.assertEqual(self.start("--destination", "echo", "--stt", "moonshine", small=True), ["Whisper"])
        self.assertEqual(self.start("--destination", "echo", "--stt", "parakeet", small=False), ["Parakeet"])
        self.assertEqual(self.start("--destination", "echo", "--stt", "parakeet", small=True), ["Whisper"])
        for options in ((), ("--stt", "parakeet")):
            self.assertEqual(self.start("--destination", "echo", *options, small=False, size="medium", parakeet_installed=True), ["Whisper"])
        for options, small, installed, used in (((), False, True, "Parakeet"), ((), False, False, "Whisper"), ((), True, True, "Whisper"),
                                                (("--stt", "whisper"), False, True, "Whisper")):
            with self.subTest(options=options, small=small, installed=installed):
                self.assertEqual(self.start("--destination", "echo", *options, small=small, parakeet_installed=installed), [used])
        broken = {"small": False, "parakeet_installed": True, "parakeet_error": RuntimeError("half a model")}
        with redirect_stderr(io.StringIO()):
            self.assertEqual(self.start("--destination", "echo", **broken), ["Whisper", "Parakeet"])
        with self.assertRaises(RuntimeError):  # because it was asked for
            self.start("--destination", "echo", "--stt", "parakeet", **broken)
        self.start("--destination", "echo", "--stt", "whisper-small", small=True)
        self.assertIsNone(self.model_asked_for)
        self.assertEqual(self.start("--destination", "echo", small=False), ["Whisper"])


class WhisperTest(unittest.TestCase):
    def test_restart(self):
        with mock.patch.object(voice_loop.subprocess, "Popen", side_effect=[mock.Mock(), mock.Mock()]) as made:
            whisper = voice_loop.Whisper("base")
            first = whisper.ready_process = whisper.process
            self.assertTrue(whisper.ready)
            whisper.restart()
        first.kill.assert_called_once()
        self.assertIsNot(whisper.process, first)
        self.assertFalse(whisper.ready)  # so the next request waits until it is
        self.assertEqual(made.call_args_list[0], made.call_args_list[1])

    def test_the_old_process_does_not_make_the_new_one_ready(self):
        """If it is restarted while it says that it is ready."""
        whisper, polled = object.__new__(voice_loop.Whisper), []
        whisper.url, whisper.ready_process = "http://127.0.0.1", None
        whisper.process, new = (mock.Mock(**{"poll.return_value": None}) for _ in range(2))

        def health(*_, **__):
            polled.append(whisper.process)
            whisper.process = new
            return mock.MagicMock()
        with mock.patch.object(voice_loop.urllib.request, "urlopen", health):
            whisper.wait_ready()
        self.assertEqual(len(polled), 2)
        self.assertIs(whisper.ready_process, new)

    def server(self):
        """A pretend whisper-server, a Whisper that uses it, and what it was sent: (path, headers, body)."""
        sent = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.reply(b"{}")

            def do_POST(self):
                sent.append((self.path, self.headers, self.rfile.read(int(self.headers["Content-Length"]))))
                self.reply(json.dumps({"text": " What time is it?\n"}).encode())

            def reply(self, body):
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_):
                pass
        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        whisper = object.__new__(voice_loop.Whisper)
        whisper.url, whisper.model = f"http://127.0.0.1:{server.server_port}", "base"
        whisper.process, whisper.ready_process = mock.Mock(**{"poll.return_value": None}), None
        return whisper, sent

    def test_what_the_server_is_sent(self):
        whisper, sent = self.server()
        for seconds, steps in ((2, 320), (8, 512)):
            wav = voice_loop.to_wav(b"\1\2" * 16000 * seconds)
            self.assertEqual(whisper.transcribe(wav), " What time is it?\n")
            path, headers, body = sent.pop()
            form = email.message_from_bytes(b"Content-Type: " + headers["Content-Type"].encode() + b"\r\n\r\n" + body)
            parts = {part.get_param("name", header="Content-Disposition"): part.get_payload(decode=True) for part in form.get_payload()}
            self.assertEqual(path, "/inference")
            self.assertEqual(parts.pop("file"), wav)
            self.assertEqual({name: value.decode() for name, value in parts.items()},
                             {**voice_loop.WHISPER_FIELDS, "audio_ctx": str(steps), "max_tokens": str(voice_loop.most_tokens(seconds))})
        self.assertTrue(whisper.ready)
        self.assertEqual(sent, [])

    def test_a_server_that_stopped(self):
        whisper, sent = self.server()
        whisper.process.poll.return_value, whisper.log = 1, io.BytesIO(b"out of memory")
        for use in (whisper.wait_ready, lambda: whisper.transcribe(voice_loop.to_wav(bytes(3200)))):
            self.assertRaisesRegex(RuntimeError, "out of memory", use)
        self.assertEqual(sent, [])

    def test_a_server_that_never_gets_ready(self):
        whisper, _ = self.server()
        with mock.patch.object(voice_loop.urllib.request, "urlopen", side_effect=OSError), self.assertRaisesRegex(RuntimeError, "ready"):
            whisper.wait_ready(timeout=0.1)

    def test_dropped_audio_is_not_sent_to_the_new_process(self):
        whisper, dropped = object.__new__(voice_loop.Whisper), []
        whisper.process, whisper.ready_process = mock.Mock(**{"poll.return_value": None}), None
        whisper.wait_ready = lambda: dropped.append(True)  # meanwhile
        with mock.patch.object(voice_loop.urllib.request, "urlopen") as send, self.assertRaises(RuntimeError):
            whisper.transcribe(voice_loop.to_wav(bytes(3200)), lambda: bool(dropped))
        send.assert_not_called()

    def hears(self, *texts):
        whisper = object.__new__(voice_loop.Whisper)
        whisper.request = mock.Mock(side_effect=texts)
        return whisper

    def test_stuck(self):
        for text in ("W W", " W W W W W W W W W", "W U" + " U" * 20, "Set the" + " the" * 8,
                     "to check, to check, to check, to check", "Look up, look up, look up, look up, look up"):
            self.assertTrue(voice_loop.stuck(text), text)
        for text in ("", "No, no, no.", "Stop, stop, stop, stop!", "Never mind, never mind.", "What is a W?",
                     "Look up Duran Duran", "Look up W. W. Jacobs", "Set a timer for 2 minutes and 2 seconds",
                     "Add bye bye to my list.", "I"):
            self.assertFalse(voice_loop.stuck(text), text)

    def test_good_text_is_made_once(self):
        whisper = self.hears(" What time is it?")
        self.assertEqual(whisper.transcribe(voice_loop.to_wav(bytes(3200))), " What time is it?")
        whisper.request.assert_called_once()

    def test_tries_again_after_getting_stuck(self):
        whisper = self.hears("W W W W", " Wiggle your ears.")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(whisper.transcribe(voice_loop.to_wav(b"\1\0" * 1600)), " Wiggle your ears.")
        again = whisper.request.call_args_list[1].args[0]
        self.assertEqual(again, voice_loop.to_wav(bytes(9600) + b"\1\0" * 1600))

    def test_asks_again_if_trying_again_does_not_help(self):
        for second in ("W W W W", "", " [BLANK_AUDIO]", " So"):
            for tidy in (None, str.strip, voice_loop.PHRASES["jarvis"].remove_from):
                whisper = self.hears("W W W W", second)
                with redirect_stdout(io.StringIO()) as log:
                    reply = voice_loop.answer(whisper, voice_loop.to_wav(bytes(3200)), self.fail, tidy)
                self.assertIn("didn't catch", reply)
                self.assertTrue(voice_loop.is_question(reply))  # so that it listens again
                self.assertIn("(no speech)", log.getvalue())

    def test_room_for_fast_speech(self):
        self.assertEqual(voice_loop.most_tokens(1.6), 21)
        self.assertEqual(voice_loop.most_tokens(10), 80)
        for seconds in range(1, 11):  # five tokens a second is fast
            self.assertGreater(voice_loop.most_tokens(seconds), 5 * seconds)

    def test_window_has_room_to_spare(self):
        for seconds, steps in ((0.5, 320), (4.0, 320), (4.1, 384), (6.0, 384), (6.1, 512), (10.0, 512)):
            self.assertEqual(voice_loop.window(seconds, "base"), steps)
            self.assertGreaterEqual(voice_loop.window(seconds, "base") * 0.02, seconds)
            self.assertEqual(voice_loop.window(seconds, "tiny"), 512)

    def test_model(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(voice_loop, "BASE", Path(folder)):
            self.assertRaises(RuntimeError, voice_loop.choose_model, None)
            models = Path(folder) / "models"
            models.mkdir()
            (models / voice_loop.WHISPER_MODELS["tiny"]).touch()
            self.assertEqual(voice_loop.choose_model(None), "tiny")
            self.assertRaises(RuntimeError, voice_loop.choose_model, "base")
            (models / voice_loop.WHISPER_MODELS["base"]).touch()
            self.assertEqual(voice_loop.choose_model(None), "base")
            self.assertEqual(voice_loop.choose_model("tiny"), "tiny")
            self.assertEqual(voice_loop.choose_model(None, prefer_small=True), "tiny")
            self.assertEqual(voice_loop.choose_model("base", prefer_small=True), "base")
            self.assertRaises(RuntimeError, voice_loop.choose_model, "small")
            (models / voice_loop.WHISPER_MODELS["small"]).touch()  # only used if it is asked for
            self.assertEqual([voice_loop.choose_model(None, small) for small in (False, True)], ["base", "tiny"])
            self.assertEqual(voice_loop.choose_model("small"), "small")


if __name__ == "__main__":
    unittest.main()
