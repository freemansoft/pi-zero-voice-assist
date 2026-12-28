# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The Alexa connector, against a pretend Amazon in this process. The parts that need h2 are skipped without it."""
import importlib.util
import io
import json
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import alexa  # noqa: E402
from assistant import SpokenError  # noqa: E402
from spoken import Spoken  # noqa: E402

HAS_H2 = importlib.util.find_spec("h2") is not None
NA, EU, FE = alexa.GATEWAYS
CLIENT = "amzn1.application-oa2-client.0123abc"
SAVED = {"client_id": CLIENT, "product_id": "SekretProduct", "serial": "sekret-serial", "refresh_token": "sekret-refresh",
         "gateway": NA, "announced": NA}
SECRETS = (CLIENT, "SekretProduct", "sekret", "newly")
MP3 = b"\xff\xfb\x90\r\n\r\n\n--edge\r\n--edg\r\n--edgeX\r\n--edge-\r\n\x00--edge--" + bytes(range(256)) * 20
SPEECH = b"\1\2" * 100


def part(kind, body, name=""):
    return b"--edge\r\nContent-Type: " + kind + (b"\r\nContent-ID: <" + name.encode() + b">" if name else b"") + b"\r\n\r\n" + body + b"\r\n"


def directive(name, payload=None, namespace="Alexa", **header):
    return part(b"application/json; charset=UTF-8",
                json.dumps({"directive": {"header": {"namespace": namespace, "name": name, **header}, "payload": payload or {}}}).encode())


def speaks(name="one", words="It is four.", sound=MP3, **header):
    caption = {"caption": {"type": "WEBVTT", "content": f"WEBVTT\n\n1\n00:00.000 --> 00:01.000\n<v A>{words}"}} if words else {}
    return directive("Speak", {"url": f"cid:{name}", "format": "AUDIO_MPEG", **caption}, "SpeechSynthesizer", **header) + (
        part(b"application/octet-stream", sound, name) if sound else b"")


class Amazon:
    """replies has the status and parts for each message, by its name. "hang" sends nothing, and "drop" hangs up."""

    def __init__(self):
        self.replies = {}
        self.seen = []  # (host, message name, event, sound, token)
        self.chunk = 16000
        self.window = 65535
        self.resets = 0
        self.on_data = lambda size: None  # called with how much of a message has come

    def named(self, name):
        return [s for s in self.seen if s[1] == name]

    def connect(self, host, timeout):
        ours, theirs = socket.socketpair()
        threading.Thread(target=self.serve, args=(host, theirs), daemon=True).start()
        return ours

    def reply_to(self, host, name, event, token):
        found = self.replies.get((host, name), self.replies.get(name))
        if callable(found):
            found = found(event, token)
        if found is not None:
            return found
        if name == "Downchannel":
            return 200, None
        if name == "AddOrUpdateReport":
            return 202, ("down", directive("Alexa.EventProcessed", eventCorrelationToken=event["header"]["eventCorrelationToken"]))
        return (200, speaks()) if name == "Recognize" else (204, b"")

    def serve(self, host, sock):
        import h2.config
        import h2.connection
        import h2.settings
        http = h2.connection.H2Connection(h2.config.H2Configuration(client_side=False, header_encoding="utf-8"))
        http.initiate_connection()
        http.update_settings({h2.settings.SettingCodes.INITIAL_WINDOW_SIZE: self.window})
        bodies, asked, waiting, down = {}, {}, {}, None

        def push():
            for number, (data, end) in list(waiting.items()):
                while data and (room := min(http.local_flow_control_window(number), self.chunk, 16384)) > 0:
                    http.send_data(number, data[:room])
                    data = data[room:]
                    sock.sendall(http.data_to_send())  # each on its own, so that it arrives in pieces
                waiting[number] = (data, end)
                if not data:
                    del waiting[number]
                    if end:
                        http.end_stream(number)

        def answer(number, name, event=None, sound=b""):
            token = dict(asked[number])["authorization"].removeprefix("Bearer ")
            self.seen.append((host, name, event, sound, token))
            reply = self.reply_to(host, name, event, token)
            if reply == "drop":
                return False
            if reply == "hang":
                return True
            status, content = reply
            http.send_headers(number, [(":status", str(status)), ("content-type", 'multipart/related; boundary=edge; type="application/json"')])
            if isinstance(content, tuple):
                waiting[down] = (content[1] + b"--edge", False)
                content = b""
            if content is not None:
                waiting[number] = (content + b"--edge--\r\n" if content and status < 300 else content, True)
            return True
        try:
            sock.sendall(http.data_to_send())
            while data := sock.recv(65536):
                for happened in http.receive_data(data):
                    kind, number = type(happened).__name__, getattr(happened, "stream_id", None)
                    if kind == "RequestReceived":
                        asked[number], bodies[number] = happened.headers, b""
                        if dict(happened.headers)[":method"] == "GET":
                            down = number
                            if not answer(number, "Downchannel"):
                                return
                    elif kind == "DataReceived":
                        bodies[number] += happened.data
                        self.on_data(len(bodies[number]))
                        http.acknowledge_received_data(happened.flow_controlled_length, number)
                    elif kind == "StreamReset":
                        self.resets += 1
                    elif kind == "StreamEnded" and number != down:
                        mark = dict(asked[number])["content-type"].partition("boundary=")[2].encode()
                        found = bodies[number].split(b"--" + mark)
                        event = json.loads(found[1].partition(b"\r\n\r\n")[2])["event"]
                        sound = found[2].partition(b"\r\n\r\n")[2].removesuffix(b"\r\n") if len(found) > 3 else b""
                        if not answer(number, event["header"]["name"], event, sound):
                            return
                push()
                sock.sendall(http.data_to_send())
        except OSError:
            pass
        finally:
            sock.close()


class Login:
    """Stands in for alexa.post. Each reply is used once, apart from the last."""

    def __init__(self):
        self.seen = []
        self.pair = [(200, {"user_code": "ABC123", "device_code": "sekret-device", "verification_uri": "https://amazon.com/us/code",
                            "interval": 5, "expires_in": 600})]
        self.poll = [(200, {"access_token": "newly-access", "refresh_token": "newly-refresh", "expires_in": 3600})]
        self.renew = [(200, {"access_token": "sekret-access", "expires_in": 3600})]

    def __call__(self, path, fields, timeout):
        self.seen.append((path, fields))
        replies = self.pair if path.endswith("codepair") else self.renew if fields["grant_type"] == "refresh_token" else self.poll
        reply = replies.pop(0) if len(replies) > 1 else replies[0]
        if isinstance(reply, Exception):
            raise reply
        return reply


class AlexaTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "voice" / "alexa.json"
        self.amazon, self.login = Amazon(), Login()
        self.out = io.StringIO()
        self.slept = []
        for change in (mock.patch.object(alexa, "FILE", self.file), mock.patch.object(alexa, "secure_socket", self.amazon.connect),
                       mock.patch.object(alexa, "post", self.login), mock.patch.object(alexa, "LATE_ANSWER_S", 0.05),
                       mock.patch.object(alexa, "CONFIRM_WITHIN_S", 0.05), mock.patch.object(alexa.time, "sleep", self.slept.append),
                       redirect_stdout(self.out), redirect_stderr(self.out)):
            change.__enter__()
            self.addCleanup(change.__exit__, None, None, None)
        self.addCleanup(self.nothing_secret)

    def nothing_secret(self):
        for secret in SECRETS:
            self.assertNotIn(secret, self.out.getvalue())

    def save(self, **changes):
        alexa.save({**SAVED, **changes})

    def saved(self):
        return json.loads(self.file.read_text())

    def loaded(self, make_speech=lambda text: SPEECH, cancelled=lambda: False, **changes):
        self.save(**changes)
        return alexa.load(make_speech, cancelled)

    def fails(self, service, kind):
        with self.assertRaises(SpokenError) as caught:
            service.ask("hello")
        self.assertEqual(caught.exception.kind, kind, self.out.getvalue())
        self.assertEqual(str(caught.exception), alexa.SAID[kind])


class PlainTest(AlexaTest):
    def test_parts_split_anywhere(self):
        whole = b"\r\n" + directive("A") + b"--edge\r\n" + part(b"audio/mpeg", MP3, "x") + directive("B") + b"--edge--\r\nafter"
        for size in (1, 2, 3, 7, 50, len(whole)):
            found = []
            parts = alexa.Parts("edge", lambda head, body: found.append((head, body)))
            for at in range(0, len(whole), size):
                parts.feed(whole[at:at + size])
            found = [body for head, body in found if head.strip()]  # two marks in a row have nothing between them
            first, *sounds, last = found  # sound can come more than once, if it was cut at what looks like a mark
            self.assertEqual(sounds[-1], MP3)
            self.assertEqual([json.loads(d)["directive"]["header"]["name"] for d in (first, last)], ["A", "B"])

    def test_a_part_is_used_before_the_reply_ends(self):
        found = []
        alexa.Parts("edge", lambda head, body: found.append(body)).feed(directive("A") + b"--edge")
        self.assertEqual(len(found), 1)

    def test_only_amazons_gateways(self):
        for good in (NA, "https://alexa.eu.amazon.com", "https://a.a2z.com:443/"):
            self.assertTrue(alexa.trusted(good), good)
        for bad in ("http://a.amazon.com", "https://amazon.com.evil.com", "https://evilamazon.com", "https://a.amazon.com@evil.com",
                    "https://evil.com\\.amazon.com", "https://a.amazon.com:8443", "https://a.amazon.com:x", "https://evil.com#.amazon.com", ""):
            self.assertFalse(alexa.trusted(bad), bad)

    def test_captions(self):
        content = "WEBVTT\r\n\r\nNOTE hidden\r\n\r\n1\r\n00:00:00.000 --> 00:00:01.500\r\n<i>Salt</i> &amp;\r\npepper.\r\n\r\n2\r\n00:02.000 --> 00:03.000\r\nYes."
        self.assertEqual(alexa.caption_text({"caption": {"type": "WEBVTT", "content": content}}), "Salt & pepper. Yes.")
        for nothing in ({}, {"caption": None}, {"caption": {"content": 3}}, {"caption": {"content": "WEBVTT"}}):
            self.assertEqual(alexa.caption_text(nothing), "")

    def test_only_this_user_can_read_the_settings(self):
        self.save()
        self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), 0o600)

    def test_not_set_up(self):
        self.assertIsNone(alexa.load(None))
        self.assertEqual([alexa.main([option]) for option in ("--show", "--check")] + [alexa.main(["--ask", "hi"])], [1, 1, 1])
        self.save(refresh_token="")
        self.assertIsNone(alexa.load(None))
        self.save(gateway="https://evil.com")
        self.assertEqual(alexa.load(None).settings["gateway"], "")

    def test_show(self):
        self.save()
        self.assertEqual(alexa.main(["--show"]), 0)
        self.assertIn("alexa.na.gateway.devices.a2z.com", self.out.getvalue())

    def test_what_was_typed(self):
        for name, value, right in (
                ("client_id", CLIENT, True), ("client_id", "amzn1.application.0123", False), ("client_id", "", False),
                ("client_id", "amzn1.oa2-cs.v1.abc", False), ("client_id", "a" * 64, False), ("product_id", "My_Pi", True),
                ("product_id", CLIENT, False), ("product_id", "f" * 64, False), ("product_id", "My Pi", False), ("product_id", "", False)):
            problem = alexa.what_is_wrong(name, value)
            self.assertEqual(not problem, right, value)
            self.assertEqual("client secret" in problem, "oa2-cs" in value or len(value) == 64)
            if value:
                self.assertNotIn(value, problem)

    def test_the_login_request(self):
        """Through the real post(), up to the connection."""
        connection = mock.Mock()
        connection.getresponse.return_value.status = 400
        connection.getresponse.return_value.read.return_value = b"<html>"
        with mock.patch.object(alexa.net, "Connection", return_value=connection) as made:
            self.assertEqual(REAL_POST("/x", {"a": "b c"}, 3), (400, {}))
        made.assert_called_once_with("api.amazon.com", timeout=3)
        self.assertEqual(connection.request.call_args[0][:3], ("POST", "/x", b"a=b+c"))
        connection.close.assert_called_once()

    def test_error_names_only(self):
        self.assertEqual(alexa.error_name(400, {"error": "invalid_grant", "error_description": "sekret"}), "invalid_grant")
        self.assertEqual(alexa.error_name(400, {"error": "token sekret-1"}), "HTTP 400")

    def test_expired_login(self):
        self.login.renew = [(400, {"error": "invalid_grant"})]
        self.fails(self.loaded(), "expired")

    def test_other_login_failures(self):
        for reply, kind in (((400, {"error": "invalid_client"}), "set-up"), ((503, {}), "login"), (socket.gaierror("no name"), "network")):
            self.login.renew = [reply]
            self.fails(self.loaded(), kind)

    def test_unreadable_settings_are_not_logged(self):
        service = self.loaded()
        for content in (json.dumps(SAVED).encode() + b"\xff", json.dumps(SAVED).encode()[:-1], json.dumps({**SAVED, "serial": ""}).encode()):
            self.file.write_bytes(content)
            self.assertIsNone(alexa.load(None))
            self.fails(service, "set-up")
            self.assertEqual([alexa.main([option]) for option in ("--show", "--check")], [1, 1])

    def test_cancelled_while_logging_in(self):
        """The caller goes on at once, but the new refresh token is still saved."""
        waiting, cancelled = threading.Event(), threading.Event()

        def slow(path, fields, timeout):
            cancelled.set()
            waiting.wait(5)
            return 200, {"access_token": "newly-access", "refresh_token": "newly-refresh", "expires_in": 3600}
        with mock.patch.object(alexa, "post", slow):
            service = self.loaded(cancelled=cancelled.is_set)
            start = time.monotonic()
            self.fails(service, "cancelled")
            self.assertLess(time.monotonic() - start, 1)
            waiting.set()
            service.workers.shutdown()
        self.assertEqual(self.saved()["refresh_token"], "newly-refresh")

    def test_h2_is_missing(self):
        with mock.patch.dict(sys.modules, {"h2": None, "h2.config": None, "h2.connection": None}):
            self.fails(self.loaded(), "package")
            self.assertEqual(alexa.main(["--check"]), 1)
        self.assertIn("install-downloads.sh", self.out.getvalue())


REAL_POST = alexa.post


@unittest.skipUnless(HAS_H2, "needs h2")
class ConversationTest(AlexaTest):
    def test_answer(self):
        for self.amazon.chunk in (1009, 16000):
            reply = self.loaded().ask("what is two plus two")
            self.assertIsInstance(reply, Spoken)
            self.assertEqual((reply, reply.audio, reply.expects_answer), ("It is four.", MP3, False))
        _, _, event, sound, token = self.amazon.named("Recognize")[0]
        self.assertEqual((sound, token), (SPEECH + alexa.SILENCE, "sekret-access"))
        self.assertEqual(event["payload"], {"profile": "NEAR_FIELD", "format": "AUDIO_L16_RATE_16000_CHANNELS_1", "initiator": {"type": "TAP"}})
        self.assertEqual([s[1] for s in self.amazon.seen[:3]], ["Downchannel", "SynchronizeState", "Recognize"])

    def test_the_login_is_used_again(self):
        service = self.loaded()
        service.ask("hello")
        service.ask("hello")
        self.assertEqual(len(self.login.seen), 1)

    def test_long_speech_and_small_windows(self):
        speech = bytes(range(256)) * 1500
        for self.amazon.window in (1000, 65535):
            self.loaded(lambda text: speech).ask("hello")
            self.assertEqual(self.amazon.named("Recognize")[-1][3], speech + alexa.SILENCE)

    def test_long_answer(self):
        sound = MP3 * 60  # more than a window
        self.amazon.replies["Recognize"] = 200, speaks(sound=sound)
        self.assertEqual(self.loaded().ask("hello").audio, sound)

    def test_several_answers_in_order(self):
        self.amazon.replies["Recognize"] = 200, speaks("a", "One.", b"11") + speaks("b", "", b"22") + speaks("c", "Three.", b"33")
        reply = self.loaded().ask("hello")
        self.assertEqual((reply, reply.audio), ("One. Three.", b"112233"))

    def test_no_caption(self):
        self.amazon.replies["Recognize"] = 200, speaks(words="")
        self.assertEqual(self.loaded().ask("hello"), "Alexa answered.")

    def test_answer_on_the_other_stream(self):
        self.amazon.replies["Recognize"] = lambda event, token: (
            204, ("down", speaks("no", "Not ours.", dialogRequestId="other") + speaks(dialogRequestId=event["header"]["dialogRequestId"])))
        with mock.patch.object(alexa, "LATE_ANSWER_S", 5):
            self.assertEqual(self.loaded().ask("hello"), "It is four.")

    def test_nothing_to_say(self):
        for reply in ((204, b""), (200, directive("StopCapture"))):
            self.amazon.replies["Recognize"] = reply
            self.assertEqual(self.loaded().ask("hello"), "")

    def test_first_connection_is_remembered(self):
        service = self.loaded(gateway="", announced="")
        service.ask("hello")
        self.assertEqual((self.saved()["gateway"], self.saved()["announced"]), (NA, NA))
        service.ask("hello")
        self.assertEqual((len(self.amazon.named("VerifyGateway")), len(self.amazon.named("AddOrUpdateReport"))), (1, 1))
        report = self.amazon.named("AddOrUpdateReport")[0][2]["payload"]["endpoints"][0]
        self.assertEqual([c["interface"] for c in report["capabilities"]],
                         ["Alexa", "Alexa.ApiGateway", "SpeechRecognizer", "SpeechSynthesizer", "System"])

    def test_features_are_sent_again_if_not_confirmed(self):
        self.amazon.replies["AddOrUpdateReport"] = 202, b""
        self.assertEqual(self.loaded(announced="").ask("hello"), "It is four.")
        self.assertEqual(self.saved()["announced"], "")

    def test_moves_to_another_gateway(self):
        self.amazon.replies["alexa.na.gateway.devices.a2z.com", "VerifyGateway"] = 200, directive("SetGateway", {"gateway": EU})
        self.assertEqual(self.loaded(gateway="", announced="").ask("hello"), "It is four.")
        self.assertEqual((self.saved()["gateway"], self.saved()["announced"]), (EU, EU))
        self.assertEqual(self.amazon.named("Recognize")[0][0], "alexa.eu.gateway.devices.a2z.com")

    def test_does_not_move_elsewhere(self):
        self.amazon.replies["VerifyGateway"] = 200, directive("SetGateway", {"gateway": "https://amazon.com.evil.com"})
        self.fails(self.loaded(gateway="", announced=""), "untrusted")
        self.assertEqual({s[0] for s in self.amazon.seen}, {"alexa.na.gateway.devices.a2z.com"})
        self.assertEqual(self.saved()["gateway"], "")

    def test_does_not_move_for_ever(self):
        self.amazon.replies["VerifyGateway"] = 200, directive("SetGateway", {"gateway": EU})
        self.amazon.replies["alexa.eu.gateway.devices.a2z.com", "VerifyGateway"] = 200, directive("SetGateway", {"gateway": NA})
        self.fails(self.loaded(gateway="", announced=""), "error")
        self.assertEqual(len(self.amazon.named("Downchannel")), 3)

    def test_refused_then_renewed(self):
        self.login.renew = [(200, {"access_token": "sekret-old", "expires_in": 3600}),
                            (200, {"access_token": "sekret-access", "refresh_token": "sekret-rotated", "expires_in": 3600})]
        self.amazon.replies["Downchannel"] = lambda event, token: (401, b"no sekret-old") if token == "sekret-old" else (200, None)
        self.assertEqual(self.loaded().ask("hello"), "It is four.")
        self.assertEqual(self.saved()["refresh_token"], "sekret-rotated")
        self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), 0o600)
        self.assertEqual(len(self.amazon.named("Recognize")), 1)

    def test_refused_twice(self):
        self.amazon.replies["Downchannel"] = 401, b"sekret-access"
        self.fails(self.loaded(), "refused")
        self.assertEqual((len(self.login.seen), len(self.amazon.named("Downchannel"))), (2, 2))

    def test_never_asks_twice(self):
        for reply, kind in (((401, b""), "login"), ((500, b"SekretProduct broke"), "error"), ("drop", "lost"), ("hang", "time")):
            self.amazon.seen.clear()
            self.amazon.replies["Recognize"] = reply
            with mock.patch.object(alexa, "ANSWER_WITHIN_S", 0.4 if reply == "hang" else 10):
                self.fails(self.loaded(), kind)
            self.assertEqual(len(self.amazon.named("Recognize")), 1, reply)

    def test_no_answer_in_time_when_connecting(self):
        self.amazon.replies["Downchannel"] = "hang"
        with mock.patch.object(alexa, "ANSWER_WITHIN_S", 0.2):
            self.fails(self.loaded(), "time")

    def test_exception(self):
        self.amazon.replies["Recognize"] = 200, directive("Exception", {"code": "INTERNAL", "description": "for sekret-serial"}, "System")
        self.fails(self.loaded(), "exception")
        self.assertIn("INTERNAL: for (hidden)", self.out.getvalue())

    def test_secrets_are_hidden_in_what_set_up_prints(self):
        service = self.loaded()
        service.access = "newly-made"
        with self.assertRaises(alexa.AlexaError) as caught, service.plainly():
            raise OSError("refused sekret-refresh and newly-made")
        self.assertEqual(caught.exception.detail, "OSError: refused (hidden) and (hidden)")

    def test_answer_without_its_sound(self):
        self.amazon.replies["Recognize"] = 200, speaks(sound=b"")
        self.fails(self.loaded(), "incomplete")

    def test_nonsense(self):
        self.amazon.replies["Recognize"] = 200, part(b"application/json", b"{") + part(b"application/json", b"[]") + speaks()
        self.assertEqual(self.loaded().ask("hello"), "It is four.")

    def test_no_speech(self):
        for broken in (mock.Mock(side_effect=OSError("no voice")), lambda text: b""):
            self.fails(self.loaded(broken), "speech")
        self.assertEqual(self.amazon.named("Recognize"), [])

    def test_alexas_own_question(self):
        initiator = {"type": "WAKEWORD", "payload": {"token": "abc"}}
        question = 200, speaks(words="Which room?") + directive("ExpectSpeech", {"timeoutInMilliseconds": 8000, "initiator": initiator})
        self.amazon.replies["Recognize"] = question
        service = self.loaded()
        self.assertTrue(service.ask("turn on the light").expects_answer)
        self.amazon.replies["Recognize"] = 200, speaks()
        self.assertFalse(service.ask("the kitchen", answering=True).expects_answer)
        service.ask("nothing was asked", answering=True)
        self.amazon.replies["Recognize"] = question
        service.ask("turn on the light")
        self.amazon.replies["Recognize"] = 200, speaks()
        service.ask("something else")
        service.ask("too late", answering=True)  # because the question was forgotten
        self.amazon.replies["Recognize"] = 200, speaks() + directive("ExpectSpeech", {"timeoutInMilliseconds": 8000})
        service.ask("hello")
        service.ask("without one", answering=True)
        tap = {"type": "TAP"}
        self.assertEqual([s[2]["payload"].get("initiator") for s in self.amazon.named("Recognize")],
                         [tap, initiator, tap, tap, tap, tap, tap, None])

    def test_cancelled_before_asking(self):
        for name in ("Downchannel", "SynchronizeState"):
            for reply in ((200, None if name == "Downchannel" else b""), "hang"):
                cancelled = threading.Event()
                self.amazon.replies = {name: lambda event, token: cancelled.set() or reply}
                start = time.monotonic()
                self.fails(self.loaded(cancelled=cancelled.is_set), "cancelled")
                self.assertLess(time.monotonic() - start, 1)
        self.assertEqual(self.amazon.named("Recognize"), [])

    def test_cancelled_by_the_voice(self):
        cancelled = threading.Event()

        def make_speech(text):
            cancelled.set()
            raise SpokenError("I didn't ask Alexa.")
        self.fails(self.loaded(make_speech, cancelled.is_set), "cancelled")
        self.assertEqual(self.amazon.named("Recognize"), [])

    def test_cancelled_while_sending(self):
        cancelled, self.amazon.window = threading.Event(), 5000
        self.amazon.on_data = lambda size: cancelled.set() if size > 20000 else None
        self.fails(self.loaded(cancelled=cancelled.is_set), "cancelled")
        for _ in range(200):  # until the other thread has seen it
            if self.amazon.resets:
                break
            threading.Event().wait(0.01)
        self.assertEqual((self.amazon.resets, self.amazon.named("Recognize")), (1, []))

    def test_cancelled_too_late(self):
        for reply in ("hang", (204, b"")):  # while waiting for the answer, or for a late one
            cancelled = threading.Event()
            self.amazon.replies["Recognize"] = lambda event, token: cancelled.set() or reply
            with self.assertRaises(SpokenError) as caught, mock.patch.object(alexa, "LATE_ANSWER_S", 5):
                self.loaded(cancelled=cancelled.is_set).ask("hello")
            self.assertEqual((caught.exception.kind, str(caught.exception)), ("cancelled", alexa.CANCELLED_LATE))

    def test_a_login_that_cannot_be_saved_is_kept(self):
        self.login.renew = [(200, {"access_token": "newly-one", "refresh_token": "newly-refresh", "expires_in": 0}),
                            (200, {"access_token": "newly-two", "expires_in": 3600})]
        service = self.loaded()
        with mock.patch.object(alexa, "save", side_effect=OSError("disk full")):
            service.ask("hello")
        self.assertEqual(self.saved()["refresh_token"], "sekret-refresh")
        service.ask("hello")
        self.assertEqual(self.login.seen[1][1]["refresh_token"], "newly-refresh")
        self.assertEqual(self.saved()["refresh_token"], "newly-refresh")

    def test_a_new_set_up_is_not_overwritten(self):
        new = {**SAVED, "product_id": "SekretProduct2", "refresh_token": "newly-refresh", "gateway": EU, "announced": EU}
        self.amazon.replies["Downchannel"] = lambda event, token: alexa.save(new) or (200, None)
        service = self.loaded(gateway="", announced="")
        service.ask("hello")
        self.assertEqual(self.saved(), new)
        service.ask("hello")
        self.assertEqual(self.login.seen[-1][1]["refresh_token"], "newly-refresh")

    def test_refused_after_it_was_accepted(self):
        for name in ("SynchronizeState", "Recognize"):
            self.amazon.replies = {name: (401, b"")}
            self.fails(self.loaded(), "login")
        self.amazon.replies = {}
        service = self.loaded()
        service.ask("hello")
        self.amazon.replies = {"Downchannel": (401, b"")}
        self.fails(service, "login")

    def test_set_up_again_while_running(self):
        service = self.loaded()
        service.ask("hello")
        self.save(refresh_token="sekret-second")
        service.ask("hello")
        self.assertEqual([f["refresh_token"] for _, f in self.login.seen], ["sekret-refresh", "sekret-second"])

    def test_trying_it(self):
        self.save()
        out = self.file.with_name("answer.mp3")
        with mock.patch.object(alexa, "speech_for_trying", return_value=SPEECH) as made:
            self.assertEqual(alexa.main(["--ask", "what", "is", "it", "--out", str(out)]), 0)
        made.assert_called_once_with("what is it")
        self.assertEqual(out.read_bytes(), MP3)
        for words in ("It is four.", f"{len(MP3)} bytes", "to log in", "to connect", "to answer"):
            self.assertIn(words, self.out.getvalue())


@unittest.skipUnless(HAS_H2, "needs h2")
class StagesTest(AlexaTest):
    """--setup and --check, which say what to do about each failure."""

    def setUp(self):
        super().setUp()
        self.player = mock.Mock(return_value=subprocess.CompletedProcess([], 0, b"\0\1", b""))
        for change in (mock.patch.object(alexa, "speech_for_trying", lambda text: SPEECH), mock.patch.object(alexa.subprocess, "run", self.player),
                       mock.patch.object(alexa, "PLAYS", True)):
            change.start()
            self.addCleanup(change.stop)

    def check(self, status, stage, *words):
        self.out.truncate(0)
        self.assertEqual(alexa.main(["--check"]), status, self.out.getvalue())
        self.said(status, stage, *words)

    def set_up(self, status, stage, *words, typed=(" SekretProduct", CLIENT + " ")):
        self.out.truncate(0)
        with mock.patch("builtins.input", side_effect=typed):
            self.assertEqual(alexa.main(["--setup"]), status, self.out.getvalue())
        self.said(status, stage, *words)

    def said(self, status, stage, *words):
        out = self.out.getvalue()
        lines = [line for line in out.splitlines() if "Stage " in line]
        self.assertEqual(len(lines), stage, out)
        self.assertIn(f"Stage {stage} of 4 {'FAILED' if status else 'OK'}: ", lines[-1])
        self.assertTrue(all(" OK: " in line for line in lines[:-1]))
        for word in words:
            self.assertIn(word, out)
        self.nothing_secret()

    def test_all_well(self):
        self.save()
        self.check(0, 4, "Alexa is ready.")
        self.assertEqual(self.player.call_args[1]["input"], MP3)

    def test_set_up(self):
        self.set_up(0, 4, "https://amazon.com/us/code", "ABC123")
        self.assertEqual(self.slept, [5])
        saved = self.saved()
        self.assertEqual((saved["client_id"], saved["product_id"], saved["refresh_token"], saved["gateway"]), (CLIENT, "SekretProduct", "newly-refresh", NA))
        self.set_up(0, 4, typed=("", ""))  # keep both
        self.assertEqual(self.saved(), saved)  # and the serial

    def test_typed_wrongly(self):
        self.set_up(0, 4, "client secret", "A client ID looks like", "That is not the Product ID", typed=("a" * 64, CLIENT, "SekretProduct", "amzn1.application.0a1b", CLIENT))
        self.assertNotIn("a" * 64, self.out.getvalue())

    def test_stage_1(self):
        self.save()
        for reply, words in (((400, {"error": "InvalidValue"}), "Other devices and platforms"), ((401, {"error": "invalid_client"}), "Other devices"),
                             ((503, {}), "problem of its own"), (OSError("no route"), "network"), ((400, {"error": "odd"}), "Check both")):
            self.login.pair = [reply]
            self.check(1, 1, words)
            self.set_up(1, 1, words, "The earlier set-up was kept.")
            self.assertEqual(self.saved(), SAVED)

    def test_stage_2_saved_login(self):
        self.save()
        for reply, words in (((400, {"error": "invalid_grant"}), "no longer valid"), ((503, {}), "problem of its own"),
                             (OSError("no route"), "network"), ((400, {"error": "odd"}), "did not renew")):
            self.login.renew = [reply]
            self.check(1, 2, words)

    def test_stage_2_new_login(self):
        self.save()
        for reply, words in (((400, {"error": "invalid_code_pair"}), "expired, or was not entered"), ((400, {"error": "access_denied"}), "denied"),
                             ((400, {"error": "odd"}), "did not log this device in")):
            self.login.poll = [(400, {"error": "authorization_pending"}), reply]
            self.set_up(1, 2, words, "The earlier set-up was kept.")
        self.assertEqual(self.saved(), SAVED)

    def test_waiting_for_the_code(self):
        self.login.poll = [(400, {"error": "authorization_pending"}), (400, {"error": "slow_down"}), OSError("a moment"), *self.login.poll]
        self.set_up(0, 4)
        self.assertEqual(self.slept, [5, 5, 10, 10])

    def test_the_code_is_never_entered(self):
        now = [0.0]
        with mock.patch.object(alexa, "time", mock.Mock(monotonic=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s))):
            self.login.poll = [(400, {"error": "authorization_pending"})]
            self.set_up(1, 2, "expired, or was not entered", "Nothing was saved.")
        self.assertFalse(self.file.exists())

    def test_stage_3(self):
        self.save()
        for reply, words in (((401, b"sekret-access"), "including capitals"), ((500, b""), "problem of its own"), ("drop", "network")):
            self.amazon.replies["Downchannel"] = reply
            self.amazon.seen.clear()
            self.check(1, 3, words)
            self.assertEqual(len(self.amazon.seen), 3)  # one for each region
            self.set_up(1, 3, words, "The earlier set-up was kept.")
            self.assertEqual(self.saved(), SAVED)
        self.assertEqual(self.slept.count(alexa.NEW_LOGIN_S), 1)  # only a refusal may pass

    def test_some_gateways_cannot_be_reached(self):
        self.save()
        self.amazon.replies["Downchannel"] = 401, b""
        self.amazon.replies["alexa.eu.gateway.devices.a2z.com", "Downchannel"] = "drop"
        self.check(1, 3, "network")

    def test_another_region(self):
        self.save()
        self.amazon.replies["Downchannel"] = 401, b""
        self.amazon.replies["alexa.fe.gateway.devices.a2z.com", "Downchannel"] = 200, None
        self.check(0, 4)
        self.assertEqual(self.saved()["gateway"], FE)

    def test_stage_4(self):
        error = directive("Exception", {"code": "INTERNAL", "description": "it broke"}, "System")
        for reply, words in (((204, b""), "said nothing"), ((200, error), "INTERNAL: it broke"), ((500, b""), "HTTP 500"), ("drop", "was lost")):
            self.save()
            self.amazon.replies["Recognize"] = reply
            self.check(4, 4, words)
            self.set_up(4, 4, words, "The new login works, and was kept.")
            self.assertEqual(self.saved()["refresh_token"], "newly-refresh")

    def test_stage_4_too_late(self):
        self.save()
        self.amazon.replies["Recognize"] = "hang"
        with mock.patch.object(alexa, "ANSWER_WITHIN_S", 0.4):
            self.check(4, 4, "did not answer in time")

    def test_stage_4_without_a_voice(self):
        self.save()
        with mock.patch.object(alexa, "speech_for_trying", side_effect=OSError("no voice")):
            self.check(4, 4, "voice could not make the speech")

    def test_stage_4_without_a_player(self):
        self.save()
        for made in (FileNotFoundError("sox"), [subprocess.CompletedProcess([], 2, b"")], [subprocess.CompletedProcess([], 0, bytes(8))]):
            self.player.side_effect = made
            self.check(4, 4, "can't play the sound")
            self.assertIn("scripts/install-system.sh", self.out.getvalue())
        with mock.patch.object(alexa, "PLAYS", False):  # on a Mac
            self.check(0, 4)

    def test_stage_4_refused(self):
        """The gateway has just accepted the login, so the Product ID is right."""
        self.save()
        self.amazon.replies["Recognize"] = 401, b""
        self.check(4, 4, "accepted this login, and then refused it")
        self.assertNotIn("Product ID", self.out.getvalue())

    def test_stopped_in_stage_4(self):
        with mock.patch("builtins.input", side_effect=["SekretProduct", CLIENT]), \
                mock.patch.object(alexa.Alexa, "ask", side_effect=KeyboardInterrupt):
            self.assertEqual(alexa.main(["--setup"]), 4)
        self.assertIn("Stopped. The new login works, and was kept.", self.out.getvalue())
        self.assertEqual(self.saved()["refresh_token"], "newly-refresh")

    def test_stopped_earlier(self):
        self.save()
        with mock.patch("builtins.input", side_effect=["SekretProduct", CLIENT]), \
                mock.patch.object(alexa.Alexa, "connect", side_effect=KeyboardInterrupt):
            self.assertEqual(alexa.main(["--setup"]), 1)
        self.assertEqual(self.saved(), SAVED)


if __name__ == "__main__":
    unittest.main()
