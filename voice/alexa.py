# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Asking Alexa, through Amazon's Alexa Voice Service (AVS), which only takes speech.

All that is particular to AVS is here. The request is spoken by this device's own voice, so the
user's never leaves it. The messages are those of Amazon's AVS Device SDK 3.0.0.

    python3 voice/alexa.py --setup       asks for the product's IDs, logs in, and checks it all
    python3 voice/alexa.py --check       checks each stage, and asks Alexa one harmless question
    python3 voice/alexa.py --show        says what is saved, without the IDs or the login
    python3 voice/alexa.py --ask WORDS   asks Alexa, and can save the answer with --out FILE

The exit status is 0 if all went well. It is 4 if only the last stage of a check failed, so the
login works and is saved, and otherwise 1, or 2 for a wrong option.
"""
import argparse
import html
import http.client
import json
import re
import secrets
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import wave
from concurrent.futures import Future, ThreadPoolExecutor, wait
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import ai_setup
import net
from assistant import SpokenError
from spoken import Spoken

FILE = Path.home() / ".config" / "voice" / "alexa.json"  # client ID, product ID, serial, refresh token, gateway
LOGIN_HOST = "api.amazon.com"
GATEWAYS = [f"https://alexa.{region}.gateway.devices.a2z.com" for region in ("na", "eu", "fe")]
API = "/v20160207"
ANSWER_WITHIN_S = 20  # for everything, from logging in to the end of the answer
REACH_WITHIN_S = 10  # to log in and connect, for the self-test
CONFIRM_WITHIN_S = 5  # for Amazon to say that it has noted what this device can do
LATE_ANSWER_S = 3  # an answer can also come on the other stream, just after the request has ended
NOTICE_WITHIN_S = 0.1  # that the user cancelled it
RENEW_EARLY_S = 60
NEW_LOGIN_S = 20  # a gateway may not know a new login at once
MAX_MOVES = 2  # to other gateways
SILENCE = bytes(48000)  # 1.5 s, so that Alexa hears the end
SPEECH_FORMAT = "AUDIO_L16_RATE_16000_CHANNELS_1"
CONTEXT = [{"header": {"namespace": "SpeechSynthesizer", "name": "SpeechState"},
            "payload": {"token": "", "offsetInMilliseconds": 0, "playerActivity": "FINISHED"}}]
WAKE_WORDS = {"configurations": {"wakeWords": [{"scopes": ["DEFAULT"], "values": [["ALEXA"]]}]}}
CAPABILITIES = [{"type": "AlexaInterface", "interface": name, "version": version, **more} for name, version, more in (
    ("Alexa", "3", {}), ("Alexa.ApiGateway", "1.0", {}), ("SpeechRecognizer", "2.3", WAKE_WORDS),
    ("SpeechSynthesizer", "1.3", {}), ("System", "2.1", {}))]  # captions come with SpeechSynthesizer 1.3

# What can go wrong, and how to say it aloud
SAID = {
    "set-up": "Alexa is not set up properly. Please run its set-up again.",
    "package": "Alexa is not set up properly. A package is missing.",
    "expired": "Alexa's login has expired. Please run its set-up again.",
    "login": "Amazon couldn't log me in to Alexa right now.",
    "refused": "Amazon refused this device. Please check the product I D in Alexa's set-up.",
    "untrusted": "Amazon sent me to an address that I don't trust.",
    "network": "I can't reach Alexa right now.",
    "speech": "I couldn't make the speech for Alexa.",
    "lost": "I lost the connection to Alexa. It may still have heard you.",
    "time": "Alexa didn't answer in time.",
    "error": "Alexa had a problem with that.",
    "exception": "Alexa had a problem with that.",
    "incomplete": "Alexa's answer didn't arrive.",
    "unclear": "I didn't understand the reply from Alexa.",
    "cancelled": "I didn't ask Alexa.",
}
CANCELLED_LATE = "I stopped waiting for Alexa. It may have done that already."
LOGIN = ("client_id", "product_id", "serial", "refresh_token")


class AlexaError(SpokenError):
    """kind is one of those in SAID. detail is for the log or the screen, and has no secrets."""

    def __init__(self, kind: str, detail: str = "", said: str = ""):
        super().__init__(said or SAID[kind])
        self.kind = kind
        self.detail = detail


class Refused(Exception):
    """Amazon didn't accept the login."""


class Trouble(Exception):
    """Amazon answered with an error."""


class OutOfTime(TimeoutError):
    """The deadline has passed. Other timeouts are those of the network."""


class Cancelled(Exception):
    """The user doesn't want it any more."""


class Incomplete(ValueError):
    """The settings lack something."""


def about(error: BaseException) -> str:
    """An error for the log. Some hold what was being read, such as the settings, so those are only named."""
    name = type(error).__name__
    return f"{name}: {error}" if isinstance(error, (OSError, Refused, Trouble, Incomplete, ImportError)) else name


def left_until(deadline: float) -> float:
    left = deadline - time.monotonic()
    if left <= 0:
        raise OutOfTime("no answer in time")
    return left


def trusted(gateway: str) -> bool:
    """Whether it is Amazon's, because the login is sent there."""
    try:
        parts = urlsplit(gateway)
        return (parts.scheme == "https" and parts.port in (None, 443) and "@" not in parts.netloc
                and bool(re.fullmatch(r"[a-z0-9.-]+\.(amazon|a2z)\.com", parts.hostname or "")))
    except ValueError:
        return False


def read_settings() -> dict:
    """Raises OSError or ValueError if there are none, or they make no sense."""
    saved = json.loads(FILE.read_text(encoding="utf-8"))
    if not isinstance(saved, dict) or not all(isinstance(saved.get(name), str) and saved[name] for name in LOGIN):
        raise Incomplete(f"{FILE} is not complete")
    gateway = saved.get("gateway")
    # "announced" is the gateway that knows what this device can do. Set-up clears both.
    return {**{name: saved[name] for name in LOGIN}, "gateway": gateway if isinstance(gateway, str) and trusted(gateway) else "",
            "announced": str(saved.get("announced") or "")}


def save(settings: dict) -> None:
    ai_setup.save_privately(FILE, json.dumps(settings))


# Logging in

def post(path: str, fields: dict, timeout: float) -> tuple[int, dict]:
    connection = net.Connection(LOGIN_HOST, timeout=timeout)
    try:
        connection.request("POST", path, urlencode(fields).encode(), {"Content-Type": "application/x-www-form-urlencoded"})
        response = connection.getresponse()
        status, text = response.status, response.read()
    finally:
        connection.close()
    try:
        reply = json.loads(text)
    except ValueError:
        reply = {}
    return status, reply if isinstance(reply, dict) else {}


def error_name(status: int, reply: dict) -> str:
    """Such as "invalid_grant". Only that, because the rest could repeat what was sent."""
    name = reply.get("error")
    return name if isinstance(name, str) and re.fullmatch(r"[A-Za-z_]{1,40}", name) else f"HTTP {status}"


def ask_for_code(settings: dict) -> tuple[int, dict]:
    """Ask Amazon for a code that the user can enter. It does no harm if nobody does."""
    about = {"alexa:all": {"productID": settings["product_id"],
                           "productInstanceAttributes": {"deviceSerialNumber": settings["serial"]}}}
    return post("/auth/O2/create/codepair", {"response_type": "device_code", "client_id": settings["client_id"],
                                             "scope": "alexa:all", "scope_data": json.dumps(about)}, ANSWER_WITHIN_S)


# Talking to AVS, over HTTP/2

class Parts:
    """Splits a multipart reply as it arrives, in chunks that can end anywhere."""

    def __init__(self, boundary: str, on_part):
        self.mark = b"\r\n--" + boundary.encode()
        self.on_part = on_part
        self.data = bytearray(b"\r\n")  # because the first mark may have no line before it
        self.searched = 0
        self.started = self.ended = False
        self.used = False  # whether on_part has had the part that is arriving

    def feed(self, chunk: bytes) -> None:
        self.data += chunk
        while not self.ended:
            at = self.data.find(self.mark, self.searched)
            if at < 0:
                self.searched = max(0, len(self.data) - len(self.mark) + 1)
                return
            after = bytes(self.data[at + len(self.mark):][:100])
            line = re.match(rb"--|[ \t]*\r\n", after)
            if not line and re.fullmatch(rb"-|[ \t]*\r?", after):  # the rest hasn't come yet
                self.searched = at
                self.use(at)  # already, because on the downchannel the rest may only come with the next message
                return
            if not line:  # sound that happens to look like a mark
                self.searched = at + 1
                self.used = False
                continue
            self.use(at)
            self.started, self.used = True, False
            self.ended = line[0] == b"--"
            # The end of the line is kept, because it can also be the start of the next mark.
            del self.data[:at + len(self.mark) + line.end() - 2]
            self.searched = 0

    def use(self, end: int) -> None:
        if self.started and not self.used:
            head, _, body = bytes(self.data[:end]).partition(b"\r\n\r\n")
            self.on_part(head.decode(errors="replace"), body)
            self.used = True


class Stream:
    def __init__(self):
        self.status = None
        self.parts = None
        self.text = b""  # the start of the reply, to explain an error
        self.sent = False  # in full
        self.ended = False


def secure_socket(host: str, timeout: float) -> ssl.SSLSocket:
    context = ssl.create_default_context()
    context.set_alpn_protocols(["h2"])
    sock = net.dial(host, 443, timeout)
    try:
        secure = context.wrap_socket(sock, server_hostname=host)
    except OSError:
        sock.close()
        raise
    if secure.selected_alpn_protocol() != "h2":
        secure.close()
        raise OSError(f"{host} does not offer HTTP/2")
    return secure


class Link:
    """One connection to a gateway. The deadline is for all that is done with it."""

    def __init__(self, gateway: str, token: str, deadline: float, cancelled=lambda: False):
        import h2.config
        import h2.connection
        import h2.exceptions
        self.problem = h2.exceptions.H2Error
        self.host = urlsplit(gateway).hostname
        self.token = token
        self.deadline = deadline
        self.cancelled = cancelled
        self.streams = {}
        self.latest = None  # the stream that was started last
        self.partly = False  # whether something was sent only in part, so nothing can follow it
        self.directives = []  # in the order they came, on any stream
        self.sounds = {}  # content ID -> MP3
        self.lost = False
        self.http = h2.connection.H2Connection(h2.config.H2Configuration(client_side=True, header_encoding="utf-8"))
        self.sock = secure_socket(self.host, left_until(deadline))
        try:
            self.http.initiate_connection()
            self.flush()
        except BaseException:
            self.sock.close()
            raise

    def close(self) -> None:
        try:
            if not self.partly:
                self.http.close_connection()
                self.flush_once()
        except self.problem:
            pass
        self.sock.close()

    def unless_cancelled(self) -> None:
        if self.cancelled():
            raise Cancelled

    def flush(self) -> None:
        data = memoryview(self.http.data_to_send())
        while data:
            self.partly = True  # if this ends early
            self.sock.settimeout(min(left_until(self.deadline), NOTICE_WITHIN_S))
            try:
                data = data[self.sock.send(data):]
            except TimeoutError:
                self.unless_cancelled()
        self.partly = False

    def flush_once(self) -> None:
        """For saying goodbye, which can fail."""
        try:
            self.sock.settimeout(NOTICE_WITHIN_S)
            self.sock.sendall(self.http.data_to_send())
        except OSError:
            self.partly = True

    def receive(self, timeout: float) -> None:
        """Deal with whatever comes next, if anything does."""
        if self.lost:
            raise ConnectionError("Amazon closed the connection")
        self.sock.settimeout(timeout)
        try:
            data = self.sock.recv(65536)
        except TimeoutError:
            return
        if not data:
            self.lost = True
            return
        try:
            for event in self.http.receive_data(data):
                self.handle(event)
        except self.problem as error:
            raise ConnectionError(f"HTTP/2 failed: {type(error).__name__}") from error
        self.flush()

    def handle(self, event) -> None:
        kind = type(event).__name__
        if kind == "ConnectionTerminated":
            # h2 takes nothing after this, so an answer that was still to come is lost.
            self.lost = True
        if kind == "DataReceived":
            self.http.acknowledge_received_data(event.flow_controlled_length, event.stream_id)  # so that more can come
        stream = self.streams.get(getattr(event, "stream_id", None))
        if not stream:
            return
        if kind == "ResponseReceived":
            headers = dict(event.headers)
            stream.status = int(headers[":status"])
            boundary = re.search(r'boundary=(?:"([^"]+)"|([^\s;]+))', headers.get("content-type", ""), re.IGNORECASE)
            if boundary:
                stream.parts = Parts(boundary[1] or boundary[2], self.on_part)
        elif kind == "DataReceived":
            stream.text = (stream.text + event.data[:1000])[:1000]
            if stream.parts:
                stream.parts.feed(event.data)
        elif kind in ("StreamEnded", "StreamReset"):
            if kind == "StreamReset" and event.error_code and (stream.status or 0) < 400:
                stream.status = None  # cut off, so it isn't an answer
            stream.ended = True

    def on_part(self, head: str, body: bytes) -> None:
        if re.search(r"^content-type:\s*application/json", head, re.IGNORECASE | re.MULTILINE):
            try:
                directive = json.loads(body)["directive"]
                if isinstance(directive["header"]["name"], str) and isinstance(directive.setdefault("payload", {}), dict):
                    self.directives.append(directive)
            except (ValueError, LookupError, TypeError, AttributeError) as error:
                print(f"Skipped a message from Alexa: {type(error).__name__}", file=sys.stderr, flush=True)
        elif found := re.search(r"^content-id:\s*<?([^>\r\n]+)", head, re.IGNORECASE | re.MULTILINE):
            self.sounds[found[1].strip()] = body

    def wait(self, done, at_most: float | None = None) -> bool:
        """Until done() is true. If at_most is given, being too late is not an error."""
        end = self.deadline if at_most is None else min(self.deadline, time.monotonic() + at_most)
        while not done():
            self.unless_cancelled()
            left = end - time.monotonic()
            if left <= 0:
                if at_most is None:
                    raise OutOfTime("no answer in time")
                return False
            self.receive(min(left, NOTICE_WITHIN_S))
        return True

    def start(self, method: str, path: str, kind: str = "", body: bytes = b"") -> Stream:
        stream = self.latest = Stream()
        headers = [(":method", method), (":scheme", "https"), (":authority", self.host), (":path", API + path),
                   ("authorization", f"Bearer {self.token}"), *([("content-type", kind)] if kind else [])]

        def unwanted() -> bool:
            return stream.ended or (stream.status or 0) >= 400
        self.unless_cancelled()
        try:
            number = self.http.get_next_available_stream_id()
            self.streams[number] = stream
            self.http.send_headers(number, headers, end_stream=not body)
            self.flush()
            while body:
                # Only as much as Amazon has room for, which it says as it goes along.
                self.wait(lambda: unwanted() or self.http.local_flow_control_window(number) > 0)
                if unwanted():
                    return stream
                self.unless_cancelled()
                size = min(self.http.local_flow_control_window(number), self.http.max_outbound_frame_size)
                chunk, body = body[:size], body[size:]
                self.http.send_data(number, chunk, end_stream=not body)
                stream.sent = not body  # even if this fails, because it may have arrived
                self.flush()
        except self.problem as error:
            raise ConnectionError(f"HTTP/2 failed: {type(error).__name__}") from error
        except Cancelled:
            if not stream.sent and not self.partly:
                self.http.reset_stream(number, 8)  # CANCEL. Without its end, Amazon can't act on it
                self.flush_once()
            raise
        return stream

    def finish(self, stream: Stream, what: str, whole: bool = True) -> None:
        """Wait for the reply, or only its start, and make sure that it is a good one."""
        self.wait(lambda: stream.ended or (stream.status and not whole))
        if stream.status in (401, 403):
            raise Refused(f"{what}: HTTP {stream.status}")
        if stream.status is None:
            raise ConnectionError(f"{what} was cut off")
        if not 200 <= stream.status < 300:
            raise Trouble(f"{what}: HTTP {stream.status} {stream.text.decode(errors='replace')}")

    def send(self, namespace: str, name: str, payload: dict, sound: bytes = b"", context: list | None = None, **header) -> Stream:
        event = {"header": {"namespace": namespace, "name": name, "messageId": str(uuid.uuid4()), **header}, "payload": payload}
        message = json.dumps({**({"context": context} if context else {}), "event": event}).encode()
        mark = f"voice-{uuid.uuid4()}".encode()
        body = (b"--" + mark + b'\r\nContent-Disposition: form-data; name="metadata"\r\n'
                b"Content-Type: application/json\r\n\r\n" + message)
        if sound:
            body += (b"\r\n--" + mark + b'\r\nContent-Disposition: form-data; name="audio"\r\n'
                     b"Content-Type: application/octet-stream\r\n\r\n" + sound)
        return self.start("POST", "/events", f"multipart/form-data; boundary={mark.decode()}", body + b"\r\n--" + mark + b"--\r\n")

    def moved_to(self) -> str:
        """The gateway that Amazon wants instead of this one, if any."""
        for directive in reversed(self.directives):
            if directive["header"]["name"] == "SetGateway":
                gateway = str(directive["payload"].get("gateway") or "").rstrip("/")
                if not trusted(gateway):
                    raise AlexaError("untrusted", f"Not following Amazon to {gateway[:100]!r}")
                return gateway if urlsplit(gateway).hostname != self.host else ""
        return ""


def caption_text(payload: dict) -> str:
    """The words of a caption, which is in WebVTT: blocks with a line of times above the words."""
    caption = payload.get("caption")
    content = caption.get("content") if isinstance(caption, dict) else None
    if not isinstance(content, str):
        return ""
    words = [block.split("-->", 1)[1].partition("\n")[2]
             for block in re.split(r"\n\s*\n", content.replace("\r\n", "\n")) if "-->" in block]
    return " ".join(html.unescape(re.sub(r"<[^>]*>", "", " ".join(words))).split())


class Alexa:
    name = "Alexa"

    def __init__(self, settings: dict, make_speech, saved: bool = True, cancelled=lambda: False):
        self.settings = settings
        self.on_file = dict(settings)  # as last read or saved, to see what either side has changed
        self.make_speech = make_speech
        self.cancelled = cancelled
        self.workers = ThreadPoolExecutor(4)  # for what can't be cancelled, so that nobody has to wait for it
        self.logging_in = threading.Lock()
        self.accepted = False  # whether a gateway has taken this login, so the IDs are right
        self.saved = saved  # False while set-up tries new settings, to leave the saved ones alone
        self.access = ""  # the access token, which is never saved
        self.renew_at = 0.0
        self.question = None  # if Alexa asked one: a tuple of what to send back with its answer
        self.took = {}  # seconds for each stage

    def hide(self, text) -> str:
        """The text on one line, without anything secret that Amazon may have repeated."""
        text = " ".join(str(text).split())
        for secret in (self.access, *(self.settings.get(name) for name in ("refresh_token", "client_id", "product_id", "serial"))):
            if secret:
                text = text.replace(secret, "(hidden)")
        return text[:400]

    def log(self, text) -> None:
        print(f"Alexa: {self.hide(text)}", file=sys.stderr, flush=True)

    @contextmanager
    def plainly(self):
        """Turn every failure into a sentence for the user, and put the details in the log."""
        try:
            yield
        except Exception as error:
            if not isinstance(error, AlexaError):
                error = AlexaError(self.kind(error), about(error))
            error.detail = self.hide(error.detail)
            if error.detail:
                self.log(error.detail)
            raise error from None  # the cause could hold a secret

    def kind(self, error: Exception) -> str:
        if isinstance(error, Refused) and self.accepted:
            return "login"
        for kinds, name in (((Refused,), "refused"), ((Trouble,), "error"), ((ImportError,), "package"), ((OutOfTime,), "time"),
                            ((Cancelled,), "cancelled"),
                            ((OSError, http.client.HTTPException), "network")):
            if isinstance(error, kinds):
                return name
        return "unclear"

    @contextmanager
    def stage(self, name: str):
        start = time.monotonic()
        try:
            yield
        finally:
            self.took[name] = self.took.get(name, 0) + time.monotonic() - start

    def result(self, future: Future, deadline: float):
        """What a worker made, unless the user cancels it or it takes too long."""
        try:
            while True:
                if self.cancelled():
                    raise Cancelled
                if wait([future], min(left_until(deadline), NOTICE_WITHIN_S)).done:
                    return future.result()
        except (Cancelled, OutOfTime):
            future.cancel()  # if it hasn't begun
            raise

    def unsaved(self) -> dict:
        return {name: value for name, value in self.settings.items() if value != self.on_file[name]}

    def same_login(self, saved: dict) -> bool:
        return all(saved[name] == self.on_file[name] for name in LOGIN)

    def catch_up(self) -> None:
        """Use what set-up or --ask may have saved since. What couldn't be saved here is still good for the same login."""
        try:
            saved = read_settings()
        except (OSError, ValueError) as error:
            raise AlexaError("set-up", about(error)) from None
        if self.same_login(saved):
            self.settings = {**saved, **self.unsaved()}
        else:
            self.settings, self.access, self.accepted = dict(saved), "", False
        self.on_file = saved

    def change(self, **settings) -> None:
        """Save something new, if it is. The request can go on if that fails."""
        self.settings.update(settings)
        if not self.saved or not self.unsaved():
            return
        try:
            saved = read_settings()
            if not self.same_login(saved):
                self.log("The login was changed meanwhile, so that one is kept.")
                return  # catch_up() will find it
            saved.update(self.unsaved())
            save(saved)
            self.on_file = saved
        except (OSError, ValueError) as error:
            self.log(f"Can't save the settings: {about(error)}")

    def keep(self, tokens: dict) -> None:
        self.access = tokens["access_token"]
        self.renew_at = time.monotonic() + float(tokens.get("expires_in") or 0) - RENEW_EARLY_S
        if tokens.get("refresh_token"):
            self.change(refresh_token=tokens["refresh_token"])

    def log_in(self, deadline: float) -> str:
        """An access token. This goes on if the user cancels, because a new refresh token has to be saved."""
        if not self.logging_in.acquire(timeout=left_until(deadline)):  # another may be going on still
            raise OutOfTime("no login in time")
        try:
            if self.saved:
                self.catch_up()
            return self.token(deadline)
        finally:
            self.logging_in.release()

    def link(self, gateway: str, token: str, deadline: float) -> Link:
        future = self.workers.submit(Link, gateway, token, deadline, self.cancelled)
        try:
            return self.result(future, deadline)
        except (Cancelled, OutOfTime):
            future.add_done_callback(lambda late: late.cancelled() or late.exception() or late.result().close())
            raise

    def token(self, deadline: float) -> str:
        if self.access and time.monotonic() < self.renew_at:
            return self.access
        status, reply = post("/auth/O2/token", {
            "grant_type": "refresh_token", "refresh_token": self.settings["refresh_token"],
            "client_id": self.settings["client_id"]}, left_until(deadline))
        if isinstance(reply.get("access_token"), str) and reply["access_token"]:
            self.keep(reply)
            return self.access
        problem = error_name(status, reply)
        kind = "expired" if problem == "invalid_grant" else "set-up" if status in (400, 401, 403) else "login"
        raise AlexaError(kind, f"The login was not renewed: {problem}")

    def connect(self, deadline: float, gateway: str = "") -> Link:
        """A connection that is ready for a request. What Amazon has to be told once is only sent if it wasn't.

        A gateway that is given is tried from the start, and saved if it works.
        """
        with self.stage("log in"):
            token = self.result(self.workers.submit(self.log_in, deadline), deadline)
        with self.stage("connect"):
            known = bool(self.settings["gateway"]) and not gateway
            gateway = gateway or self.settings["gateway"] or GATEWAYS[0]
            for _ in range(MAX_MOVES + 1):
                link = self.link(gateway, token, deadline)
                try:
                    link.finish(link.start("GET", "/directives"), "Downchannel", whole=False)
                    self.accepted = True
                    if not known:
                        link.finish(link.send("Alexa.ApiGateway", "VerifyGateway", {}), "VerifyGateway")
                    announced = gateway == self.settings["announced"]
                    if not announced and not link.moved_to():
                        announced = self.announce(link)
                    if new := link.moved_to():
                        self.log(f"Amazon moved us to {urlsplit(new).hostname}")
                        link.close()
                        gateway, known = new, False
                        continue
                    link.finish(link.send("System", "SynchronizeState", {}, context=CONTEXT), "SynchronizeState")
                    self.change(gateway=gateway, **({"announced": gateway} if announced else {}))
                    return link
                except BaseException:
                    link.close()
                    raise
            raise Trouble("Amazon kept moving us to another gateway")

    def announce(self, link: Link) -> bool:
        """Say what this device can do. Returns whether Amazon has noted it."""
        product, serial = self.settings["product_id"], self.settings["serial"]
        ours = str(uuid.uuid4())
        link.finish(link.send("Alexa.Discovery", "AddOrUpdateReport", {
            "scope": {"type": "BearerToken", "token": link.token},
            "endpoints": [{
                "endpointId": f"{self.settings['client_id']}::{product}::{serial}",
                "friendlyName": "", "description": "Voice assistant", "manufacturerName": "freemansoft",
                "displayCategories": ["ALEXA_VOICE_ENABLED"],
                "registration": {"productId": product, "deviceSerialNumber": serial},
                "capabilities": CAPABILITIES}]}, payloadVersion="3", eventCorrelationToken=ours), "AddOrUpdateReport")

        def reply() -> str:
            return next((d["header"]["name"] for d in link.directives if d["header"].get("eventCorrelationToken") == ours), "")
        link.wait(reply, CONFIRM_WITHIN_S)
        if reply().endswith("EventProcessed"):
            return True
        self.log(f"Amazon hasn't confirmed this device's features, so they will be sent again: {reply() or 'no reply'}")
        return False

    def ask(self, text: str, answering: bool = False) -> str:
        """What Alexa says to that, as a Spoken, or "" if nothing. Raises AlexaError if it can't be asked.

        answering is whether the text answers what Alexa asked last.
        """
        deadline = time.monotonic() + ANSWER_WITHIN_S
        self.took = {}
        question, self.question = self.question, None
        initiator = question[0] if question and answering else {"type": "TAP"}
        try:
            with self.plainly():
                speech = self.workers.submit(self.make_speech, text)  # while connecting
                try:
                    return self.ask_once(speech, initiator, deadline)
                except Refused as error:
                    self.log(f"{error}. Renewing the login.")
                    self.access = ""
                    self.settings["gateway"] = ""  # to find out again which is ours
                    return self.ask_once(speech, initiator, deadline)
        finally:
            if self.took:
                print("Alexa took " + ", ".join(f"{seconds:.1f} s to {name}" for name, seconds in self.took.items()), flush=True)

    def reach(self) -> None:
        """Log in and connect, without asking anything. Raises AlexaError if that doesn't work."""
        with self.plainly():
            self.connect(time.monotonic() + REACH_WITHIN_S).close()

    def ask_once(self, speech, initiator, deadline: float) -> str:
        link = self.connect(deadline)
        try:
            return self.recognize(link, self.finished(speech, deadline), initiator)
        finally:
            link.close()

    def finished(self, speech, deadline: float) -> bytes:
        with self.stage("wait for the speech"):  # after the rest was ready
            try:
                pcm = self.result(speech, deadline)
            except Cancelled:
                raise
            except Exception as error:
                if self.cancelled():  # which can be why there is none
                    raise Cancelled from None
                raise AlexaError("speech", about(error)) from None
        if not pcm:
            raise AlexaError("speech", "The voice made no sound")
        return pcm + bytes(len(pcm) % 2) + SILENCE

    def recognize(self, link: Link, sound: bytes, initiator) -> str:
        """Send the speech. Once Amazon has all of it, it is never sent again: that could switch something twice."""
        ours, before = str(uuid.uuid4()), len(link.directives)
        # As in the SDK, a question that came without an initiator is answered without one.
        payload = {"profile": "NEAR_FIELD", "format": SPEECH_FORMAT, **({"initiator": initiator} if initiator else {})}

        def named(name: str) -> list:
            return [d["payload"] for d in link.directives[before:]
                    if d["header"]["name"] == name and d["header"].get("dialogRequestId", ours) == ours]

        def sounds() -> list:
            return [link.sounds.get(str(p.get("url")).removeprefix("cid:")) for p in named("Speak")]

        finished = False
        with self.stage("answer"):
            try:
                link.finish(link.send("SpeechRecognizer", "Recognize", payload, sound, CONTEXT, dialogRequestId=ours), "Recognize")
                finished = True
                link.wait(lambda: named("Exception") or (sounds() and all(sounds())), LATE_ANSWER_S)
            except Cancelled:
                raise AlexaError("cancelled", said=CANCELLED_LATE if link.latest.sent else "") from None
            except Refused as error:
                if link.latest.sent:
                    self.access = ""
                    raise AlexaError(self.kind(error), about(error)) from None
                raise
            except OSError as error:
                if not finished and not any(sounds()):
                    if link.latest.sent and not isinstance(error, OutOfTime):
                        raise AlexaError("lost", about(error)) from None
                    raise
                self.log(f"The answer may not be complete: {about(error)}")
        self.log("Got " + (", ".join(d["header"]["name"] for d in link.directives[before:]) or "nothing"))
        problems = "; ".join(f"{p.get('code')}: {p.get('description')}" for p in named("Exception"))
        if any(sounds()):
            if problems:
                self.log(problems)
            asked = named("ExpectSpeech")
            if asked:
                self.question = (asked[-1].get("initiator"),)
            words = " ".join(filter(None, map(caption_text, named("Speak"))))
            return Spoken(words or "Alexa answered.", b"".join(filter(None, sounds())), bool(asked))
        if problems:
            raise AlexaError("exception", problems)
        if named("Speak"):
            raise AlexaError("incomplete", "There was a Speak directive without its sound")
        return ""


def load(make_speech, cancelled=lambda: False) -> Alexa | None:
    """None if Alexa isn't set up. make_speech(text) returns 16-bit mono sound, 16,000 samples per second.

    cancelled() is whether the user has stopped the request. It is called often, also by other threads.
    """
    try:
        return Alexa(read_settings(), make_speech, cancelled=cancelled)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        print(f"Alexa can't be used: {about(error)}", file=sys.stderr, flush=True)
        return None


# Checking it, stage by stage

QUESTION = "what is two plus two"
PLAYS = sys.platform != "darwin"  # a Mac only tries this out, and needn't have sox
STAGES = ("Amazon accepts the client ID.", "This device is logged in.", "The gateway accepts the connection.",
          "Alexa answered a spoken question" + (", and this device can play the answer." if PLAYS else "."))
NETWORK = "Can't reach Amazon. Check this device's network, and try again."
LATER = "Amazon has a problem of its own. Try again later."
WRONG_CLIENT = ("Amazon does not know that client ID. It needs the one from the \"Other devices and platforms\" tab of the product's "
                "Security Profile, not the general one shown beside the client secret.")
WRONG_PRODUCT = ("Amazon refused this product. Most likely the Product ID does not match the console exactly, including capitals. "
                 "Logging in works even when it is wrong. Otherwise, Amazon may have stopped the product.")
KEPT = "The new login works, and was kept. Use --check to try the last stage again."
LOGIN_LOST = "The gateway accepted this login, and then refused it. Try again. If that doesn't help, run --setup again."
NO_ANSWER = {
    "speech": "This device's voice could not make the speech for the question. Check that speaking works.",
    "exception": "Alexa sent an error instead of an answer.",
    "error": "Amazon answered the question with an error. Try again later.",
    "time": "Alexa did not answer in time. Try again.",
    "network": "The connection to Amazon failed. Check this device's network, and try again.",
    "lost": "The connection to Amazon was lost after asking. Try again.",
    "incomplete": "Alexa answered, but its sound did not arrive. Try again.",
    "login": LOGIN_LOST,
    "unclear": "The reply from Amazon made no sense. Try again later.",
}


class StageFailed(Exception):
    """The message says what to do about it."""


def failed(what_to_do: str, detail: str = "") -> StageFailed:
    return StageFailed(f"{what_to_do} ({detail})" if detail else what_to_do)


def reach(action, *args):
    """What the login service says, unless it can't be reached."""
    try:
        return action(*args)
    except (OSError, http.client.HTTPException) as error:
        raise failed(NETWORK, type(error).__name__) from None


def check_client(alexa: Alexa) -> dict:
    status, pair = reach(ask_for_code, alexa.settings)
    if all(isinstance(pair.get(name), str) and pair[name] for name in ("user_code", "device_code", "verification_uri")):
        return pair
    problem = error_name(status, pair)
    if status >= 500 or problem in ("servererror", "ServiceError"):
        raise failed(LATER, problem)
    if problem in ("InvalidValue", "invalid_client", "unauthorized_client"):
        raise failed(WRONG_CLIENT, problem)
    raise failed("Amazon did not accept the IDs. Check both of them.", problem)


def wait_for_code(alexa: Alexa, pair: dict) -> None:
    """Have the user approve this device on a web page."""
    print(f"Open {pair['verification_uri']} and enter the code {pair['user_code']}\nWaiting for that...", flush=True)
    interval = max(5, float(pair.get("interval") or 0))
    expires = time.monotonic() + float(pair.get("expires_in") or 600)
    too_late = "The code expired, or was not entered. Run --setup again, and enter the new code sooner."
    while time.monotonic() + interval < expires:
        time.sleep(interval)
        try:
            status, reply = post("/auth/O2/token", {
                "grant_type": "device_code", "device_code": pair["device_code"], "user_code": pair["user_code"]}, ANSWER_WITHIN_S)
        except (OSError, http.client.HTTPException):
            continue  # it may work next time
        if reply.get("access_token") and reply.get("refresh_token"):
            alexa.keep(reply)
            return
        problem = error_name(status, reply)
        if problem == "slow_down":
            interval = min(interval * 2, 60)
        elif problem in ("invalid_code_pair", "expired_token"):
            raise failed(too_late, problem)
        elif re.search("denied|declined", problem):
            raise failed("Access was denied on Amazon's page. Run --setup again, and choose Allow.", problem)
        elif problem not in ("authorization_pending", "servererror") and status < 500:
            raise failed("Amazon did not log this device in. Run --setup again.", problem)
    raise failed(too_late)


def renew(alexa: Alexa) -> None:
    alexa.access = ""
    try:
        with alexa.plainly():
            alexa.token(time.monotonic() + ANSWER_WITHIN_S)
    except AlexaError as error:
        raise failed({"expired": "The saved login is no longer valid. Run --setup again.", "network": NETWORK, "time": NETWORK,
                      "set-up": "Amazon did not renew the login. Run --setup again."}.get(error.kind, LATER), error.detail) from None


def check_gateways(alexa: Alexa, new_login: bool) -> None:
    """Try the saved one first, and save the one that works."""
    saved = alexa.settings["gateway"]
    for wait in (0, NEW_LOGIN_S) if new_login else (0,):
        if wait:
            print("Trying once more, because a new login can take a moment to be known.", flush=True)
            time.sleep(wait)
        problems = {}
        for gateway in dict.fromkeys([saved, *GATEWAYS] if saved else GATEWAYS):
            try:
                with alexa.plainly():
                    alexa.connect(time.monotonic() + ANSWER_WITHIN_S, gateway).close()
                return
            except AlexaError as error:
                problems[error.kind] = error.detail
        if set(problems) != {"refused"}:
            break
    if set(problems) == {"refused"}:
        raise failed(WRONG_PRODUCT, problems["refused"])
    for kind, what_to_do in (("untrusted", "Amazon named a gateway that is not at amazon.com or a2z.com, so it was not used."),
                             ("error", LATER), ("unclear", LATER), ("login", LOGIN_LOST), ("expired", "The login is no longer valid. Run --setup again.")):
        if kind in problems:
            raise failed(what_to_do, problems[kind])
    raise failed(NETWORK, "; ".join(problems.values()))


def check_answer(alexa: Alexa) -> None:
    try:
        reply = alexa.ask(QUESTION)
    except AlexaError as error:
        raise failed(NO_ANSWER.get(error.kind, str(error)), error.detail) from None
    if not reply:
        raise failed("Alexa accepted the question, but said nothing. Check that this device is in the Alexa app, and try again.")
    if PLAYS and not can_play(reply.audio):
        raise failed("Alexa answered, but sox can't play the sound. Install its MP3 part with scripts/install-system.sh, and try again.")


def can_play(mp3: bytes) -> bool:
    """Whether it can be turned into sound. It isn't played, because the speaker may be busy."""
    import speech
    try:
        return any(speech.decode(mp3)[1])
    except (OSError, subprocess.TimeoutExpired):
        return False


def run_stages(alexa: Alexa) -> int:
    """The exit status. New settings are only saved once the first three stages have passed."""
    new = not alexa.saved
    try:
        import h2.connection  # noqa: F401
    except ImportError:
        print("The h2 package is missing. Run scripts/install-downloads.sh.", flush=True)
        return 1
    number = 1

    def passed() -> None:
        nonlocal number
        print(f"Stage {number} of 4 OK: {STAGES[number - 1]}", flush=True)
        number += 1
    try:
        pair = check_client(alexa)
        passed()
        if new:
            wait_for_code(alexa, pair)
        else:
            renew(alexa)
        passed()
        check_gateways(alexa, new)
        if new:
            save(alexa.settings)
            alexa.saved, alexa.on_file = True, dict(alexa.settings)
        passed()
        check_answer(alexa)
        passed()
    except StageFailed as error:
        print(f"Stage {number} of 4 FAILED: {alexa.hide(error)}", flush=True)
        if new and number < 4:
            print("The earlier set-up was kept." if FILE.exists() else "Nothing was saved.", flush=True)
        elif new:
            print(KEPT, flush=True)
        return 4 if number == 4 else 1
    except KeyboardInterrupt:
        if new and alexa.saved:
            print(f"Stopped. {KEPT}", flush=True)
            return 4
        raise
    print("Alexa is ready.", flush=True)
    return 0


# Set-up and trying it

def what_is_wrong(name: str, value: str) -> str:
    """With an ID that was typed, or "" if it looks right."""
    if re.match(r"amzn1\.oa2-cs\.", value) or re.fullmatch(r"[0-9a-f]{64}", value):
        return "That looks like the client secret, which is not needed here. Never share it."
    is_client = re.fullmatch(r"amzn1\.application-oa2-client\.[0-9a-f]+", value)
    if name == "client_id" and not is_client:
        return "A client ID looks like amzn1.application-oa2-client. and then digits and letters from a to f. It is under Other devices and platforms."
    if name == "product_id" and value.startswith("amzn1."):
        return "That is not the Product ID, which is a name that you chose in the console."
    return "" if re.fullmatch(r"[!-~]+", value) else f"It needs the {'client' if name == 'client_id' else 'Product'} ID, without spaces or accents."


def set_up() -> Alexa:
    """Ask for the IDs. They aren't saved yet."""
    try:
        old = read_settings()
    except (OSError, ValueError):
        old = {}

    def ask(prompt: str, name: str) -> str:
        while True:
            value = input(f"{prompt}{', or Return to keep the saved one' if old else ''}: ").strip() or old.get(name, "")
            problem = what_is_wrong(name, value)
            if not problem:
                return value
            print(problem, flush=True)
    # In the order that the console shows them.
    print("Open your product in Amazon's AVS console, and choose Product details. Copy and paste both IDs from there.\n"
          "  Product ID: on the Information tab. Its capitals matter.\n"
          "  Client ID:  on the Security Profile tab, under Other devices and platforms.")
    settings = {"product_id": ask("Product ID", "product_id"), "client_id": ask("Client ID", "client_id"),
                "serial": old.get("serial") or secrets.token_hex(8), "refresh_token": "", "gateway": "", "announced": ""}
    return Alexa(settings, speech_for_trying, saved=False)


def show() -> None:
    settings = read_settings()
    print(f"Alexa is set up, {'through ' + urlsplit(settings['gateway']).hostname if settings['gateway'] else 'but has not connected yet'}.")


def speech_for_trying(text: str) -> bytes:
    """With the Mac's own voice, or this device's."""
    if sys.platform != "darwin":
        import speech
        return speech.recording(text)
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "speech.wav"
        subprocess.run(["say", "-o", str(file), "--file-format=WAVE", "--data-format=LEI16@16000", "-f", "-"],
                       input=text.encode(), check=True, timeout=ANSWER_WITHIN_S)
        with wave.open(str(file)) as made:
            return made.readframes(made.getnframes())


def try_asking(alexa: Alexa, text: str, out: str | None) -> int:
    try:
        reply = alexa.ask(text)
    except AlexaError as error:
        print(error)
        return 1
    if not reply:
        print("Alexa accepted that, and said nothing.")
        return 0
    print(f"Alexa: {reply}\n{len(reply.audio)} bytes of sound{', and it expects an answer' if reply.expects_answer else ''}")
    if out:
        Path(out).write_bytes(reply.audio)
        print(f"Saved the sound in {out}")
    return 0


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Set up Alexa, or try it.")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--setup", action="store_true", help="ask for the product's IDs, log in, and check that it works")
    action.add_argument("--check", action="store_true", help="check each stage, and ask Alexa one harmless question")
    action.add_argument("--show", action="store_true", help="say what is saved, without the IDs or the login")
    action.add_argument("--ask", metavar="WORDS", nargs="+", help="ask Alexa this")
    parser.add_argument("--out", metavar="FILE", help="with --ask, save the answer's sound as an MP3")
    options = parser.parse_args(arguments)
    try:
        if options.show:
            show()
            return 0
        if options.setup:
            return run_stages(set_up())
        alexa = Alexa(read_settings(), speech_for_trying)
        return try_asking(alexa, " ".join(options.ask), options.out) if options.ask else run_stages(alexa)
    except FileNotFoundError:
        problem = "Alexa is not set up. Use --setup first."
    except EOFError:
        problem = "There was no answer. Nothing more was done."
    except (OSError, ValueError) as error:
        problem = f"{about(error)}. Nothing more was done."
    except KeyboardInterrupt:
        problem = "Stopped."
    print(problem, file=sys.stderr, flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
