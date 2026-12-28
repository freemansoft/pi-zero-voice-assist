# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Tests with fake Gemini replies: no network, key or Pi needed."""
import copy
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import assistant  # noqa: E402
import discord_reader  # noqa: E402
import fallback  # noqa: E402
import gemini  # noqa: E402
import net  # noqa: E402
import outbox  # noqa: E402
import tools  # noqa: E402
import volume  # noqa: E402

REAL_SLEEP = time.sleep


class FakeLed:
    def __init__(self):
        self.log = []
        self.value = 0

    def on(self):
        self.log.append("on")

    def off(self):
        self.log.append("off")

    def blink(self, on_time, off_time, n=None, background=True):
        self.log.append(f"blink {n}")

    def pulse(self, fade_in_time, fade_out_time, n=None, background=True):
        self.log.append(f"pulse {n}")
        self.fades = fade_in_time, fade_out_time


def text(words):
    return {"parts": [{"text": words}]}


def call(name, call_id="c1", **args):
    return {"parts": [{"functionCall": {"name": name, "id": call_id, "args": args},
                       "thoughtSignature": "sig"}]}


class GeminiTest(unittest.TestCase):
    def setUp(self):
        self.led = FakeLed()
        self.said = []
        self.light = tools.Light(self.led)
        self.addCleanup(self.light.stop_signal)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.volume_file = Path(folder.name) / "voice" / "volume"
        self.loudness = volume.Volume(self.volume_file)
        self.tools = tools.Tools(self.light, self.said.append, self.loudness,
                                 poster=outbox.Outbox(mock.Mock(), Path(folder.name) / "waiting"))
        self.sent = []
        patcher = mock.patch("tools.time.sleep")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tools.cancel_timers)

    def test_posts_are_spoken_but_not_sent_to_google(self):
        self.tools.reader = mock.Mock()
        self.tools.reader.latest.return_value = [discord_reader.Post("note", "Secret plan")]
        reply = self.ask("What notes do I have, and why?", call("read_items", kind="notes"),
                         call("set_led", on=True), call("read_items", kind="note"))
        self.assertEqual(reply, "The light is on. Your latest note: Secret plan.")
        self.assertEqual(len(self.sent), 3)
        self.assertEqual(self.assistant.turns[0][-1]["from"], "model")  # or the next request would be refused
        self.ask("Thanks.", {"parts": [{"text": "Fine."}]})
        self.assertIn("read_items", str(self.sent))
        self.assertNotIn("Secret", str(self.sent))

    def test_reading_posts(self):
        self.tools.reader = mock.Mock()
        post = discord_reader.Post
        self.tools.reader.latest.return_value = [post("todo", "Milk"), post("message", "Done?")]
        self.assertEqual(self.tools.call("read_items", {}), "Your latest 2 posts, newest first. To-do: Milk. Message: Done?")
        self.tools.call("read_items", {"count": 50, "kind": "todo"})
        self.tools.reader.latest.assert_called_with(10, "todo", None)
        self.tools.reader.latest.return_value = [post("todo", "Milk")]
        self.assertEqual(self.tools.call("read_items", {"kind": "todo", "sender": "sparky 2"}), "The latest to-do from sparky 2: Milk.")
        with mock.patch("whoami.socket.gethostname", return_value="sparky"):
            self.assertEqual(self.tools.call("read_items", {"sender": "this device"}), "The latest post from sparky: To-do: Milk.")
        self.tools.reader.latest.assert_called_with(3, None, "sparky")
        self.tools.reader.latest.return_value = []
        self.assertEqual(self.tools.call("read_items", {"kind": "todo"}), "I didn't find any to-dos.")
        self.assertEqual(self.tools.call("read_items", {"kind": "todo", "sender": "Sam"}), "I didn't find any to-dos from Sam.")
        self.tools.reader.latest.side_effect = discord_reader.Problem("It needs a bot.")
        self.assertEqual(self.tools.call("read_items", {}), "It needs a bot.")
        self.tools.reader.latest.side_effect = OSError("no network")
        self.assertEqual(self.tools.call("read_items", {}), "I can't reach Discord right now.")
        for args in ({"kind": "email"}, {"count": 0}, {"count": "3"}, {"sender": ""}, {"sender": "?"}):
            self.assertRaises(ValueError, self.tools.call, "read_items", args)

    def ask(self, question, *replies):
        replies = list(replies)

        def send(key, body):
            self.sent.append(copy.deepcopy(body))
            reply = replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return {"candidates": [{"content": reply}]}
        if not hasattr(self, "assistant"):
            self.assistant = assistant.Assistant(self.tools, gemini.Gemini(key="k"))
        self.assistant.service.send = send
        answer = self.assistant(question)
        self.assertEqual(replies, [], "expected more requests")
        return answer

    def test_plain_answer_is_cleaned_for_speech(self):
        self.assertEqual(self.ask("hi", text("It’s **20°C** in the café 🙂")),
                         "It's 20 degrees Celsius in the cafe")

    def test_action_needs_one_request(self):
        self.assertEqual(self.ask("flash", call("flash_led", times=3)), "I flashed the light 3 times.")
        self.assertIn("blink 3", self.led.log)

    def test_question_beside_an_action_is_answered(self):
        self.assertEqual(self.ask("Light on, and what is the capital of France?",
                                  call("set_led", on=True), text("It's on, and it's Paris.")),
                         "It's on, and it's Paris.")
        self.assertEqual(self.light.user_state, "on")

    def test_text_beside_an_action_is_kept(self):
        both = {"parts": [{"text": "Sure."}] + call("set_led", on=True)["parts"]}
        self.assertEqual(self.ask("Light on.", both), "Sure. The light is on.")

    def test_light_the_user_turned_on_survives_the_loop_signals(self):
        self.ask("light on", call("set_led", on=True))
        self.light.working()
        self.light.idle()
        self.assertEqual(self.led.log[-1], "on")

    def test_volume_changes_in_steps_and_is_remembered(self):
        self.assertEqual(self.ask("turn it up", call("set_volume", change="up")), "The volume is 55 percent.")
        self.assertEqual(volume.Volume(self.volume_file).percent, 55)
        self.assertEqual(self.ask("set volume to 100", call("set_volume", percent=100)), "The volume is 100 percent.")
        self.assertEqual(self.ask("louder", call("set_volume", change="up")), "The volume is already at its highest.")
        self.assertEqual(self.ask("volume zero", call("set_volume", percent=0)), "The volume is 10 percent.")
        self.assertEqual(self.ask("volume level", call("get_volume")), "The volume is 10 percent.")
        for bad in ({}, {"percent": 50, "change": "up"}, {"percent": 150}, {"change": "loud"}):
            with self.assertRaises(ValueError):
                self.tools.call("set_volume", bad)

    def test_pulse_lasts_until_the_light_is_turned_off(self):
        self.assertEqual(self.ask("pulse the light", call("pulse_led")), "The light is pulsing.")
        self.light.listening()
        self.light.idle()
        self.assertEqual(self.led.log[-1], "pulse None")
        self.ask("turn it off", call("set_led", on=False))
        self.light.idle()
        self.assertEqual(self.led.log[-1], "off")

    def test_breathing_is_slower_than_pulsing(self):
        fades = {}
        for breathe in (False, True):
            for times in (None, 2):
                said = self.tools.pulse_led(times, breathe)
                self.assertIn("breath" if breathe else "puls", said)
                if times is None:
                    self.light.idle()
                fades[breathe, times] = self.led.fades
        self.assertEqual((fades[False, None], fades[True, None]), (fades[False, 2], fades[True, 2]))
        self.assertGreater(fades[True, 2], fades[False, 2])

    def test_ears_only_wiggle_if_they_can(self):
        for can, said in ((True, "Watch my ears."), (False, "My ears can't move.")):
            self.tools.ears = mock.Mock(**{"wiggle.return_value": can})
            self.assertEqual(self.ask("Wiggle them", call("wiggle_ears")), said)

    def test_ears_are_only_offered_if_they_can_move(self):
        for can in (True, False):
            self.tools.ears = mock.Mock(**{"can_move.return_value": can})
            self.ask("Hello", text("Hi."))
            self.assertEqual("wiggle_ears" in str(self.sent[-1]["tools"]), can)
            self.assertIn("set_led", str(self.sent[-1]["tools"]))

    def test_counted_pulses_leave_the_light_as_it_was(self):
        self.assertEqual(self.ask("pulse twice", call("pulse_led", times=2)), "I pulsed the light 2 times.")
        self.assertIn("pulse 2", self.led.log)
        self.assertEqual(self.light.user_state, "off")

    def test_data_goes_back_to_gemini_with_signature_and_id(self):
        reply = self.ask("time in Tokyo?", call("get_date_time", "abc", wanted="other"), text("It is noon."))
        self.assertEqual(reply, "It is noon.")
        _, model, result = self.sent[1]["contents"]
        self.assertEqual(model["parts"][0]["thoughtSignature"], "sig")
        self.assertEqual(result["parts"][0]["functionResponse"]["id"], "abc")

    def test_simple_requests_need_one_request(self):
        for question in ("What is the volume?", "Can you tell me what the volume is?"):
            self.assertEqual(self.ask(question, call("get_volume")), "The volume is 40 percent.")
        self.assertEqual(self.ask("Could you turn the light on?", call("set_led", on=True)), "The light is on.")

    def test_times_go_back_to_the_model(self):
        declared = next(d for d in tools.DECLARATIONS if d["name"] == "get_date_time")
        self.assertNotIn("wanted", str(declared))  # or it can ask for only the time here, which would be spoken
        self.assertEqual(self.ask("What time is it in Tokyo?", call("get_date_time", zone="Asia/Tokyo"), text("It is 3 AM.")), "It is 3 AM.")
        self.assertIn("JST (UTC+0900)", str(self.sent[-1]["contents"][-1]))
        for bad in ("Tokyo", "../etc/passwd", "Asia", 9):
            with self.subTest(bad), self.assertRaisesRegex(ValueError, "IANA"):
                self.tools.call("get_date_time", {"zone": bad})

    def test_lookup_with_another_question_goes_back(self):
        for question in ("What is the volume, and who wrote Hamlet?", "What is the volume? Why is the sky blue?"):
            self.assertEqual(self.ask(question, call("get_volume"), text("Both.")), "Both.")

    def test_bad_arguments_never_reach_the_hardware(self):
        for bad in (call("flash_led", times=5000), call("flash_led", times="3"), call("flash_led", times=2.5),
                    call("flash_led", times=True), call("pulse_led", times=99), call("pulse_led", breathe="yes"), call("flash_led"), call("flash_led", times=1, x=1),
                    call("set_led", on="yes"), call("set_timer", seconds=-5),
                    call("get_date_time", wanted="x"), call("_finish", timer=1), call("announce", text="x"), call("rm")):
            self.ask("x", bad, text("I can't."))
            response = self.sent[-1]["contents"][-1]["parts"][0]["functionResponse"]["response"]
            self.assertIn("error", response)
        self.assertEqual((set(self.led.log), self.said, self.light.user_state), (set(), [], "off"))

    def test_endless_tool_calls_stop(self):
        with self.assertRaises(assistant.SpokenError):
            self.ask("x", *[call("get_date_time", wanted="other")] * assistant.MAX_ROUNDS)

    def test_history_is_kept_limited_and_expires(self):
        for i in range(assistant.HISTORY_TURNS + 2):
            self.ask(f"q{i}", text("ok"))
        self.assertEqual(self.sent[-1]["contents"][0]["parts"][0]["text"], "q1")
        self.assistant.last_used = time.monotonic() - assistant.HISTORY_EXPIRES_S - 1
        self.ask("new", text("ok"))
        self.assertEqual(len(self.sent[-1]["contents"]), 1)

    def test_failed_turn_is_forgotten(self):
        with self.assertRaises(assistant.SpokenError):
            self.ask("a", call("get_date_time", wanted="other"), assistant.SpokenError("down"))
        self.ask("b", text("ok"))
        self.assertEqual(len(self.sent[-1]["contents"]), 1)

    def test_what_was_done_is_said_when_a_later_request_fails(self):
        for problem in (assistant.SpokenError("Google is busy."), text("")):
            self.assertIn("Timer set for 5 minutes.",
                          self.ask("Set a timer for 5 minutes and tell me a joke.", call("set_timer", seconds=300), problem))
            self.addCleanup(self.tools.cancel_timers)
        self.assertEqual([m["from"] for m in self.assistant.turns[0]], ["user", "model", "tools", "model"])

    def test_symbols_are_put_into_words(self):
        for symbols, words in {
            "Use ½ cup and 2¼ cups.": "Use a half cup and 2 and a quarter cups.",
            "It is −5 °C.": "It is minus 5 degrees Celsius.",
            "£20 or €2.5 million.": "20 pounds or 2.5 million euros.",
            "50 m² and 10⁶, or 10⁻³": "50 m squared and 10 to the power of 6, or 10 to the power of minus 3",
            "3 × 4, π ≈ 3.14": "3 times 4, pi about 3.14",
            "It is 03\u202f:\u202f47, a 3 : 1 mix.": "It is 03:47, a 3 : 1 mix.",
            "Plain café, 5-6 - fine.": "Plain cafe, 5-6 - fine.",
        }.items():
            self.assertEqual(assistant.speakable(symbols), words)

    def test_every_kind_of_hyphen_is_kept(self):
        for hyphen in "-\u2010\u2011\u2012\u2013":
            self.assertEqual(assistant.speakable(f"A 14,115{hyphen}foot, French{hyphen}colonial peak."), "A 14,115-foot, French-colonial peak.")

    def test_a_fault_in_a_tool_is_not_blamed_on_the_arguments(self):
        with mock.patch.object(self.tools, "get_volume", lambda: None + 1), self.assertRaises(TypeError):
            self.tools.call("get_volume", {})
        with self.assertRaisesRegex(ValueError, "Wrong arguments"):
            self.tools.call("get_volume", {"loud": 1})

    def test_timer_is_announced_and_cancelled_ones_are_not(self):
        self.tools.set_timer(60, "tea")
        timer = next(iter(self.tools.timers))
        timer.cancel()
        self.tools._finish(timer)
        self.tools._finish(timer)
        self.assertEqual(self.said, ["Your tea timer is done."])
        self.assertEqual(self.tools.set_timer(90), "Timer set for 1 minute and 30 seconds.")
        self.assertEqual(self.tools.list_timers(), "Your timer has 1 minute and 30 seconds left.")
        self.assertEqual(self.tools.cancel_timers(), "Cancelled 1 timer.")
        self.assertEqual(self.tools.list_timers(), "No timers are running.")

    def test_a_timer_goes_off_by_itself(self):
        done = threading.Event()
        self.tools.announce = lambda text: self.said.append(text) or done.set()
        self.tools._start(0.01, "tea timer", "Your tea timer is done.")
        self.assertTrue(done.wait(5))
        self.assertEqual((self.said, self.tools.timers), (["Your tea timer is done."], {}))

    def test_a_cancelled_timer_never_goes_off(self):
        self.tools._start(0.05, "timer", "Your timer is done.")
        timer = next(iter(self.tools.timers))
        self.tools.cancel_timers()
        timer.join(5)
        self.assertFalse(timer.is_alive())
        self.assertEqual(self.said, [])

    def test_too_many_timers(self):
        for _ in range(tools.MAX_TIMERS):
            self.tools.set_timer(60)
        with self.assertRaisesRegex(ValueError, "already"):
            self.tools.set_timer(60)

    def test_reminders(self):
        self.tools.poster.post = lambda kind, words: f"{kind}: {words}"
        self.assertEqual(self.tools.set_reminder("file my taxes"), "todo: file my taxes")
        for late in ({"when": "on April 10"}, {"seconds": 90000}, {"when": "tomorrow", "seconds": 60}):
            self.assertIn("nothing is set", self.tools.set_reminder("file my taxes", **late))
        self.assertEqual(self.tools.timers, {})
        self.assertEqual(self.tools.set_reminder("check the oven", 1200), "I'll remind you in 20 minutes: check the oven.")
        self.assertEqual(self.tools.list_timers(), "Your reminder, check the oven, has 20 minutes left.")
        self.tools._finish(next(iter(self.tools.timers)))
        self.assertEqual(self.said, ["Reminder: check the oven."])
        self.tools.set_reminder("check the oven", 1200)
        self.tools.set_timer(60)
        self.assertEqual(self.tools.cancel_timers(), "Cancelled 1 timer and 1 reminder.")
        for bad in ({"text": " "}, {"text": "x", "seconds": 0}, {"text": "x", "seconds": "soon"}):
            self.assertRaises(ValueError, self.tools.set_reminder, **bad)

    def test_blinks_are_soft_and_not_too_quick(self):
        for blink in (tools.SLOW_BLINK, tools.QUICK_BLINK):
            steps = tools.soft_blink(*blink)
            values = [value for value, _ in steps]
            self.assertEqual((values.count(1), values[-1]), (1, 0))
            self.assertLess(max(abs(b - a) for a, b in zip([0, *values], values)), 0.4)  # no sudden jump
            self.assertGreater(sum(seconds for _, seconds in steps), 1 / 3)

    def shown(self, signal):
        """The steps that a signal shows."""
        with mock.patch.object(self.light, "signal") as made:
            signal()
        return made.call_args.args[0] if made.called else None

    def test_what_each_state_looks_like(self):
        self.assertEqual(self.shown(self.light.listening), [(1, None)])
        self.assertEqual(self.shown(self.light.working), tools.soft_blink(*tools.SLOW_BLINK))
        self.assertEqual(self.shown(self.light.waiting), tools.soft_blink(*tools.QUICK_BLINK))
        self.assertEqual(self.shown(self.light.speaking), [(1, None)])

    def test_a_light_that_is_on_goes_off_before_listening(self):
        for state in ("on", "pulse", "breathe"):
            self.light.keep(state)
            self.assertEqual(self.shown(self.light.listening), [(0, tools.DIP_S), (1, None)])

    def test_a_change_to_the_light_shows_during_its_reply(self):
        self.light.listening()
        for on, shown in ((True, "on"), (False, "off")):
            self.tools.set_led(on)
            self.assertIsNone(self.shown(self.light.speaking))
            self.assertEqual(self.led.log[-1], shown)
        self.light.listening()  # the next request
        self.assertEqual(self.shown(self.light.speaking), [(1, None)])

    def test_a_signal_lasts_until_the_next(self):
        self.light.signal([(0.2, 0.001), (0.7, None)])
        for _ in range(200):
            if self.led.value == 0.7:
                break
            REAL_SLEEP(0.005)
        self.assertEqual(self.led.value, 0.7)
        thread = self.light.signalling[0]
        self.assertTrue(thread.is_alive())
        self.light.idle()
        self.assertFalse(thread.is_alive())
        self.assertIsNone(self.light.signalling)
        self.assertEqual(self.led.log, ["off"])

    def test_light_shows_when_google_is_asked(self):
        order = []
        with mock.patch.object(self.light, "waiting", lambda: order.append("waiting")), \
                mock.patch.object(self.light, "working", lambda: order.append("working")):
            assistant.Assistant(self.tools, gemini.Gemini(key="k", send=lambda *_: order.append("asked") or {
                "candidates": [{"content": text("ok")}]}))("hello")
        self.assertEqual(order, ["waiting", "asked", "working"])

    def test_light_stops_waiting_when_google_fails(self):
        with mock.patch.object(self.light, "working") as working, self.assertRaises(assistant.SpokenError):
            self.ask("a", assistant.SpokenError("down"))
        working.assert_called_once()

    def test_every_declared_tool_exists(self):
        for declared in tools.DECLARATIONS:
            self.assertTrue(callable(getattr(self.tools, declared["name"])))


class GoogleFormatTest(unittest.TestCase):
    def test_instructions_tools_and_roles_are_sent(self):
        send = mock.Mock(return_value={"candidates": [{"content": text("ok")}]})
        gemini.Gemini(key="k", send=send).ask("Be brief.", [{"from": "user", "text": "Hi."}, assistant.said_by_model("Yo.")], tools.DECLARATIONS)
        body = send.call_args.args[1]
        self.assertEqual(body["systemInstruction"], {"parts": [{"text": "Be brief."}]})
        self.assertEqual(body["tools"], [{"functionDeclarations": tools.DECLARATIONS}])
        self.assertEqual([c["role"] for c in body["contents"]], ["user", "model"])

    def test_key_is_only_in_the_header(self):
        with mock.patch("gemini.Connection") as made:
            made.return_value.getresponse.return_value = mock.Mock(status=200, read=lambda: b"{}")
            gemini.send_once("/path", "sekret", {})
        _, path, body, headers = made.return_value.request.call_args.args
        self.assertEqual((made.call_args.args[0], headers["x-goog-api-key"]), (gemini.HOST, "sekret"))
        self.assertNotIn("sekret", path + body.decode())


class SetUpTest(unittest.TestCase):
    def test_key_is_saved_privately_and_kept_on_return(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(gemini, "KEY_FILE", Path(folder) / "voice" / "gemini.key"), \
                mock.patch.object(gemini.ai_setup.getpass, "getpass") as typed, mock.patch("ai_setup.print", create=True) as shown:
            typed.return_value = ""
            self.assertRaises(ValueError, gemini.set_up)
            self.assertFalse(gemini.KEY_FILE.exists())
            for typed.return_value, saved in ((" sekret\n", "sekret"), ("", "sekret"), ("new", "new")):
                gemini.set_up()
                self.assertEqual(gemini.read_key(), saved)
            typed.return_value = "two words"
            self.assertRaises(ValueError, gemini.set_up)
            self.assertEqual((gemini.read_key(), gemini.KEY_FILE.stat().st_mode & 0o777), ("new", 0o600))
            self.assertNotIn("sekret", str(shown.mock_calls) + str(typed.mock_calls))

    def test_check_does_not_run_the_tool(self):
        for reply, works in ((call("set_led", on=True), True), (text("Sure."), False), (assistant.SpokenError("Bad key."), False)):
            send = mock.Mock(side_effect=[reply if isinstance(reply, Exception) else {"candidates": [{"content": reply}]}])
            with mock.patch("ai_setup.print", create=True):
                self.assertEqual(gemini.ai_setup.check(gemini.Gemini("k", send), "Gemini"), works)


class PostTest(unittest.TestCase):
    MODELS = ["best", "quick", "quick", "last"]

    def setUp(self):
        self.asked = []
        for patcher in (mock.patch.object(gemini, "MODELS", self.MODELS), mock.patch.dict(gemini.resting, clear=True),
                        mock.patch("gemini.sys.stderr"), mock.patch("gemini.print", create=True)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def post(self, *replies):
        """The answer or spoken error, and which models were asked."""
        replies = iter(replies)
        asked = []

        def send(path, _key, _body):
            asked.append(path.split("/")[-1].split(":")[0])
            reply = next(replies)
            if isinstance(reply, Exception):
                raise reply
            return reply
        with mock.patch("gemini.send_once", send):
            try:
                return gemini.post("secret", {}), asked
            except assistant.SpokenError as error:
                return str(error), asked

    def test_next_model_is_asked_when_one_cannot_answer(self):
        for problem in ((429, ""), (503, ""), (404, ""), TimeoutError()):
            gemini.resting.clear()
            self.assertEqual(self.post(problem, (200, '{"a": 1}')), ({"a": 1}, ["best", "quick"]))

    def test_bad_key_stops_at_once(self):
        self.assertEqual(self.post((400, "API key not valid")), ("Google didn't accept my key.", ["best"]))

    def test_errors_are_spoken_when_every_model_fails(self):
        self.assertEqual(self.post(*[(503, "")] * 4), ("Google couldn't answer that.", self.MODELS))
        self.assertEqual(self.post(*[TimeoutError()] * 4), ("I can't reach Google right now.", self.MODELS))
        self.assertEqual(self.post(*[(429, "")] * 4)[0], "I've reached Google's usage limit. Please try again later.")

    def test_model_over_its_limit_is_skipped_until_google_says(self):
        good = (200, "{}")
        self.post((429, '{"retryDelay": "500s"}'), good)
        self.assertEqual(self.post(good), ({}, ["quick"]))
        now = time.monotonic()
        with mock.patch("gemini.time.monotonic", return_value=now + 502):
            self.assertEqual(self.post(good), ({}, ["best"]))

    def test_daily_limit_means_a_longer_rest(self):
        self.post((429, '{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier", "retryDelay": "5s"}'), (200, "{}"))
        self.assertGreater(gemini.resting["best"], time.monotonic() + 3000)

    def test_all_are_tried_if_all_are_over_their_limits(self):
        gemini.resting.update({model: time.monotonic() + 100 for model in self.MODELS})
        self.assertEqual(self.post((200, "{}")), ({}, ["best"]))

    def race(self, *delays_and_results):
        """The result, how many attempts were made and how long it took."""
        made = []

        def attempt(delay, result):
            made.append(result)
            REAL_SLEEP(delay)
            return result
        start = time.monotonic()
        result = fallback.first_answer([lambda d=d, r=r: attempt(d, r) for d, r in delays_and_results], gemini.hopeless, wait=0.05)
        return result, len(made), time.monotonic() - start

    def test_next_wins_when_the_first_is_slow(self):
        result, attempts, took = self.race((1, (200, "slow")), (0, (200, "quick")))
        self.assertEqual((result, attempts), ((200, "quick"), 2))
        self.assertLess(took, 0.5)

    def test_quick_answer_needs_no_other(self):
        self.assertEqual(self.race((0, (200, "a")), (0, (200, "b")))[:2], ((200, "a"), 1))

    def test_refused_second_does_not_spoil_a_slow_answer(self):
        self.assertEqual(self.race((0.2, (200, "slow")), (0, (429, "")))[:2], ((200, "slow"), 2))

    def test_ipv4_is_tried_first_and_attempts_are_limited(self):
        v6 = (socket.AF_INET6, 1, 6, "", ("::1", 443, 0, 0))
        v4 = (socket.AF_INET, 1, 6, "", ("127.0.0.1", 443))
        with mock.patch("net.socket.getaddrinfo", return_value=[v6] * 8 + [v4] * 8), \
                mock.patch("net.socket.socket") as made:
            made.return_value.connect.side_effect = TimeoutError
            with self.assertRaises(TimeoutError):
                gemini.Connection("example.test", timeout=20).connect()
        self.assertEqual([c.args[0] for c in made.call_args_list],
                         [socket.AF_INET, socket.AF_INET, socket.AF_INET6])


if __name__ == "__main__":
    unittest.main()
