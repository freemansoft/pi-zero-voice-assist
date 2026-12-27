# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The OpenAI-style connector, against a pretend service on this computer."""
import io
import json
import sys
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import net  # noqa: E402
import openai_style  # noqa: E402
from tools import DECLARATIONS  # noqa: E402
import voice_loop  # noqa: E402
from assistant import Assistant, SpokenError  # noqa: E402


class Pretend(BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.seen.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
        status, reply, *wait = self.server.replies.pop(0)
        self.send_response(status)
        if wait:
            self.send_header("Retry-After", wait[0])
        self.end_headers()
        self.wfile.write(json.dumps(reply).encode())

    def log_message(self, *_):
        pass


def says(text, **more):
    return 200, {"choices": [{"message": {"role": "assistant", "content": text, **more}}]}


def uses(name, arguments, **more):
    return says(None, tool_calls=[{"function": {"name": name, "arguments": arguments}, **more}])


class OpenAIStyleTest(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), Pretend)
        self.server.seen, self.server.replies = [], []
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.address = f"http://127.0.0.1:{self.server.server_port}/v1"
        self.tools = mock.Mock()
        self.tools.offered.return_value = DECLARATIONS
        self.errors = io.StringIO()
        for quiet in (redirect_stdout(io.StringIO()), redirect_stderr(self.errors)):
            quiet.__enter__()
            self.addCleanup(quiet.__exit__, None, None, None)
        self.service = openai_style.OpenAIStyle(self.address, "m", "sekret")
        self.assistant = Assistant(self.tools, self.service)

    def ask(self, text, *replies):
        self.server.replies = list(replies)
        return self.assistant(text)

    def test_question(self):
        self.assertEqual(self.ask("Capital of France?", says("<think>Hmm. Paris?</think>\n**Paris**.")), "Paris.")
        path, headers, body = self.server.seen[0]
        self.assertEqual((path, headers["Authorization"], body["model"]), ("/v1/chat/completions", "Bearer sekret", "m"))
        self.assertEqual([m["role"] for m in body["messages"]], ["system", "user"])
        self.assertIn("set_led", [t["function"]["name"] for t in body["tools"]])
        self.assertTrue(all("parameters" in t["function"] for t in body["tools"]))
        self.ask("And Spain?", says("Madrid."))
        self.assertEqual([m["content"] for m in self.server.seen[1][2]["messages"][1:]], ["Capital of France?", "**Paris**.", "And Spain?"])

    def test_an_answer_sent_twice_is_said_once(self):
        pins = "A standard Raspberry Pi board has a 40-pin GPIO header."
        for gap in ("", " ", "\n\n"):
            self.server.seen.clear()
            self.assertEqual(self.ask("How many pins?", says(pins + gap + pins)), pins)
            self.ask("Thanks.", says("Fine."))
            self.assertEqual(self.server.seen[1][2]["messages"][-2]["content"], pins)  # what it remembers
        two = "It has 40 pins. Older ones have 26."
        self.assertEqual(self.ask("How many pins?", says(two + two)), two)

    def test_other_repeats_are_kept(self):
        for text in ("Bye. Bye.", "Row, row, row your boat.", "It has 40 pins. It has 26 pins.",
                     "It has 40 pins. It has 40 pins. Older ones have 26.", "one two three one two three"):
            self.assertEqual(self.ask("Hi.", says(text)), text)

    def test_tool_and_what_it_said(self):
        self.tools.call.return_value = "It is noon."
        reply = self.ask("What time is it, and why?", uses("get_date_time", '{"wanted": "time"}', id="x", extra_content={"sig": 1}), says("Noon, because."))
        self.assertEqual(reply, "Noon, because.")
        self.tools.call.assert_called_once_with("get_date_time", {"wanted": "time"})
        call, answer = self.server.seen[1][2]["messages"][-2:]
        self.assertEqual((call["tool_calls"][0]["id"], call["tool_calls"][0]["extra_content"]), ("x", {"sig": 1}))
        self.assertEqual(answer, {"role": "tool", "tool_call_id": "x", "content": '{"result": "It is noon."}'})

    def test_untidy_tool_calls(self):
        self.tools.call.return_value = "Done."
        self.assertEqual(self.ask("Flash twice.", uses("flash_led", {"times": 2})), "Done.")  # not text, and no id
        self.tools.call.assert_called_with("flash_led", {"times": 2})
        self.ask("Thanks.", says("Fine."))
        self.assertEqual([m["role"] for m in self.server.seen[1][2]["messages"][-2:]], ["assistant", "user"])  # the Pi's own reply
        self.server.seen.clear()
        self.ask("Rain?", uses("get_weather", '{"when": "today", "place": null}'))
        self.tools.call.assert_called_with("get_weather", {"when": "today"})
        weather = next(t["function"] for t in self.server.seen[0][2]["tools"] if t["function"]["name"] == "get_weather")
        self.assertEqual({n: p["type"] for n, p in weather["parameters"]["properties"].items()}, {"when": "string", "place": ["string", "null"]})
        self.ask("Timers?", uses("list_timers", '{"": ""}'))
        self.tools.call.assert_called_with("list_timers", {})
        self.tools.call.side_effect = ValueError("Wrong arguments")
        self.assertEqual(self.ask("Flash.", uses("flash_led", "{oops"), says("Sorry.")), "Sorry.")
        self.tools.call.assert_called_with("flash_led", {"unreadable": True})  # and not with nothing
        sent_back = [c["function"]["arguments"] for m in self.server.seen[-1][2]["messages"] for c in m.get("tool_calls", [])]
        self.assertTrue(all(isinstance(a, str) for a in sent_back), sent_back)
        ids = [m["tool_call_id"] for m in self.server.seen[-1][2]["messages"] if m["role"] == "tool"]
        self.assertEqual(len(set(ids)), 4)

    def test_posts_are_not_sent(self):
        self.tools.call.return_value = "Your latest note: secret plan."
        self.assertIn("secret plan", self.ask("Read my note, and why?", uses("read_items", "{}")))
        self.ask("Thanks.", says("Fine."))
        self.assertNotIn("secret plan", json.dumps(self.server.seen))

    def test_newer_name_for_the_limit(self):
        self.assertEqual(self.ask("Hi.", (400, {"error": "Use 'max_completion_tokens' instead"}), says("Hello.")), "Hello.")
        self.ask("Hi.", says("Hello."))
        self.assertEqual(["max_tokens" in body for _, _, body in self.server.seen], [True, False, False])

    def models_asked(self):
        asked = [body["model"] for _, _, body in self.server.seen]
        self.server.seen.clear()
        return asked

    def test_other_models_are_asked_in_turn(self):
        self.service.models = openai_style.split_models("best, next,,last,best")
        self.assertEqual(self.ask("Hi.", says("Hello.")), "Hello.")
        self.assertEqual(self.models_asked(), ["best"])
        for problem in ((404, "no such model"), (400, "does not support tools"), (503, ""), (200, {})):
            self.assertEqual(self.ask("Hi.", problem, says("Hello.")), "Hello.")
            self.assertEqual(self.models_asked(), ["best", "next"], problem)
        with self.assertRaisesRegex(SpokenError, "can't find that"):
            self.ask("Hi.", (503, ""), (503, ""), (404, ""))
        self.assertEqual(self.models_asked(), ["best", "next", "last"])

    def test_model_over_its_limit_is_skipped_until_it_is_ready(self):
        self.service.models = ["best", "next"]
        now = time.monotonic()
        self.ask("Hi.", (429, "", "500"), says("Hello."))
        self.ask("Hi.", says("Hello."))
        self.assertEqual(self.models_asked(), ["best", "next", "next"])
        with mock.patch.object(openai_style.time, "monotonic", return_value=now + 510):
            self.ask("Hi.", says("Hello."))
        self.assertEqual(self.models_asked(), ["best"])
        with self.assertRaisesRegex(SpokenError, "usage limit"):
            self.ask("Hi.", (429, "", "Fri, 25 Dec 2026 00:00:00 GMT"), (429, ""))
        self.models_asked()
        self.ask("Hi.", says("Hello."))  # all are resting, so all are tried
        self.assertEqual(self.models_asked(), ["best"])

    def test_no_other_model_is_asked_when_none_could_help(self):
        self.service.models = ["best", "next"]
        with self.assertRaisesRegex(SpokenError, "my key"):
            self.ask("Hi.", (401, ""))
        self.assertEqual(self.models_asked(), ["best"])
        with mock.patch.object(net, "dial", side_effect=TimeoutError) as dial, self.assertRaisesRegex(SpokenError, "can't reach"):
            self.ask("Hi.")
        dial.assert_called_once()

    def test_slow_model_is_left_for_the_next(self):
        self.service.models = ["best", "next"]
        good = (200, json.dumps(says("Hello.")[1]), "")
        with mock.patch.object(self.service, "post", side_effect=[TimeoutError(), good, good]) as post:
            self.assertEqual((self.ask("Hi."), self.ask("Hi.")), ("Hello.", "Hello."))
        self.assertEqual([c.args[0]["model"] for c in post.call_args_list], ["best", "next", "next"])

    def test_next_model_is_asked_too_when_one_in_the_cloud_is_slow(self):
        def post(body):
            if body["model"] == "best":
                time.sleep(0.3)
            return 200, json.dumps(says(f"From {body['model']}.")[1]), ""
        for address, answer in (("https://api.groq.com/openai/v1", "From next."), (self.address, "From best.")):
            service = openai_style.OpenAIStyle(address, "best,next", "sekret")
            with self.subTest(address), mock.patch.object(service, "post", side_effect=post) as asked, \
                    mock.patch.object(openai_style, "NEXT_AFTER_S", 0.05):
                self.assertEqual(Assistant(self.tools, service)("Hi."), answer)
                self.assertEqual(asked.call_count, 1 if service.at_home else 2)
                time.sleep(0.3)  # for the slow one to end

    def test_a_server_at_home_gets_longer(self):
        for address, kind, seconds in (("https://api.groq.com/openai/v1", "Connection", openai_style.CLOUD_TIMEOUT_S),
                                       (self.address, "NearbyConnection", openai_style.HOME_TIMEOUT_S)):
            with self.subTest(address), mock.patch.object(openai_style, kind) as connection:
                connection.return_value.connect.side_effect = OSError
                with self.assertRaises(openai_style.Unreachable):
                    openai_style.OpenAIStyle(address, "m").post({})
                self.assertEqual(connection.call_args.kwargs["timeout"], seconds)

    def test_a_tool_runs_once_when_the_model_changes(self):
        self.service.models = ["best", "next"]
        self.tools.call.return_value = {"now": "noon"}
        self.assertEqual(self.ask("Time in Tokyo?", uses("get_date_time", "{}", id="x"), (503, ""), says("Noon.")), "Noon.")
        self.tools.call.assert_called_once()
        self.assertEqual(self.models_asked(), ["best", "best", "next"])

    def test_errors_are_explained_without_the_key(self):
        for status, reply, words in ((401, "bad key sekret", "didn't accept my key"), (429, "", "usage limit"), (404, "", "can't find that"),
                                     (400, "m does not support tools", "can't use my tools"), (500, "", "couldn't get an answer")):
            with self.subTest(status), self.assertRaises(SpokenError) as caught:
                self.ask("Hi.", (status, {"error": reply}))
            self.assertIn(words, str(caught.exception))
        for reply in ({}, {"choices": []}, []):
            with self.subTest(reply), self.assertRaises(SpokenError):
                self.ask("Hi.", (200, reply))
        self.assertNotIn("sekret", self.errors.getvalue())
        with mock.patch.object(self.service, "post", side_effect=OSError("down")), self.assertRaises(SpokenError) as caught:
            self.ask("Hi.")
        self.assertIn("can't reach the A I server on your network", str(caught.exception))

    def test_plain_http_only_goes_nearby(self):
        for ip, refused in (("8.8.8.8", True), ("192.168.1.5", False), ("127.0.0.1", False), ("100.100.1.1", False)):
            with mock.patch.object(net.socket, "getaddrinfo", return_value=[(net.socket.AF_INET, 1, 6, "", (ip, 80))]), \
                    mock.patch.object(net.socket, "socket") as made:
                connection = net.NearbyConnection("example.test", 80, timeout=1)
                if refused:
                    self.assertRaises(OSError, connection.connect)
                else:
                    connection.connect()
                self.assertEqual(made.called, not refused, ip)

    def test_https_is_encrypted(self):
        with mock.patch.object(openai_style, "Connection") as safe, mock.patch.object(openai_style, "NearbyConnection") as plain:
            safe.return_value.getresponse.return_value = mock.Mock(status=200, read=lambda: b"{}", getheader=lambda _: None)
            openai_style.OpenAIStyle("https://api.example.com/v1", "m").post({})
        self.assertEqual((safe.called, plain.called), (True, False))

    def test_addresses(self):
        for given, tidy in {"192.168.1.5:11434": "http://192.168.1.5:11434/v1", "http://mac.local:1234/": "http://mac.local:1234/v1",
                            "https://api.groq.com/openai/v1/chat/completions": "https://api.groq.com/openai/v1",
                            " https://api.openai.com/v1/ ": "https://api.openai.com/v1"}.items():
            self.assertEqual(openai_style.tidy_address(given), tidy)
        for bad in ("", "ftp://x/v1", "http://a b", "https://me:pw@x/v1", "http://x:port"):
            with self.subTest(bad), self.assertRaises(ValueError):
                openai_style.tidy_address(bad)

    def set_up(self, address, model, key):
        with mock.patch("builtins.input", side_effect=[address, model]), mock.patch.object(openai_style.ai_setup.getpass, "getpass", return_value=key):
            openai_style.set_up()
        return openai_style.read_settings()

    def test_settings(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(openai_style, "FILE", Path(folder) / "voice" / "openai.json"):
            with mock.patch("destinations.setup") as setup:
                self.assertIn("until you set up", voice_loop.DESTINATIONS["openai"](self.tools)("Why is the sky blue?"))
                self.assertEqual(setup.service, "")
            first = self.set_up(self.address, "m", "sekret")
            self.assertEqual(first, {"address": self.address, "model": "m", "key": "sekret"})
            self.assertEqual(openai_style.FILE.stat().st_mode & 0o777, 0o600)
            self.assertEqual(self.set_up("", "m2, m3 ,", ""), {**first, "model": "m2,m3"})
            self.server.replies = [uses("set_led", '{"on": true}'), (404, "")]
            self.assertFalse(openai_style.check())
            self.set_up("", "m2", "")
            self.server.replies = [uses("set_led", '{"on": true}')]
            self.assertTrue(openai_style.check())
            self.tools.call.assert_not_called()
            self.assertEqual(self.set_up("https://api.openai.com/v1", "m", "")["key"], "")  # not sent somewhere new
            with mock.patch("destinations.setup") as setup:
                voice_loop.DESTINATIONS["openai"](self.tools)
                self.assertEqual((setup.service, setup.models), ("OpenAI", "OpenAI, with the model m"))
            openai_style.FILE.write_text("[]")
            self.assertRaises(ValueError, openai_style.read_settings)
            with mock.patch("destinations.setup"):  # and the service still starts
                self.assertIn("until you set up", voice_loop.DESTINATIONS["openai"](self.tools)("Why?"))


if __name__ == "__main__":
    unittest.main()
