# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Talk to Google's Gemini API, with tool calling. Uses only the standard library.

The key is read from ~/.config/voice/gemini.key. On the free tier Google may use
the text to improve its products, so nothing sensitive should be sent.
"""
import http.client
import json
import os
import queue
import re
import socket
import ssl
import sys
import threading
import time
import unicodedata
from pathlib import Path

from tools import DECLARATIONS

KEY_FILE = Path.home() / ".config" / "voice" / "gemini.key"
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
HOST = "generativelanguage.googleapis.com"
PATH = "/v1beta/models/{model}:generateContent"

CONNECT_TIMEOUT_S = 3
REPLY_TIMEOUT_S = 20

# Google answers the same question in anything from 0.5 to over 6 s, at random. If
# there is no answer after each of these waits, the request is sent again, and the
# first answer to arrive is used.
BACKUP_AFTER_S = (1.0, 1.0)

MAX_ROUNDS = 4  # requests per question, so that a confused model cannot loop
HISTORY_TURNS = 6
HISTORY_EXPIRES_S = 300
MAX_REPLY_CHARS = 600

# Signs that a request holds more than one plain command. Gemini tends to run the
# tool first and answer the rest afterwards, so it has to be asked again. Matching
# too often only costs a request.
MORE_THAN_A_COMMAND = re.compile(
    r"\?|\b(and|then|also|who|what|when|where|why|how|which|tell|explain)\b", re.IGNORECASE)

# "Can you turn the light on?" is a plain command, not a question.
POLITE = re.compile(r"^\W*(?:can|could|will|would) you\b(.*?)\??\s*$", re.IGNORECASE)

INSTRUCTIONS = """You are Sparky, a voice assistant on a small device with one light.
Your reply is spoken aloud, so use one or two short, plain sentences with no
markdown, lists, symbols or emoji. Answer only what was asked.
The user's words come from speech recognition and may contain mistakes. Work out
the likely meaning, and ask if it is unclear.
Use the tools to act on the device. Never say you did something unless a tool did it.
When a request has several parts, deal with all of them. After using tools, your
reply must cover everything the user asked for.
You have no internet access, so say so when asked for news, weather or live facts.
The time is not one of those: use get_date_time for anything to do with the time or
date, and work out other places and dates from it."""


def needs_more(question: str, calls: list) -> bool:
    """Whether the user probably wanted more than the tools have just said."""
    rest = POLITE.sub(r"\1", question)
    if all(call.get("name", "").startswith(("get_", "list_")) for call in calls):
        # A lookup answers one question, so set that one aside.
        rest = re.sub(r"\?\s*$", "", re.sub(r"\btell me\b", "", rest, flags=re.IGNORECASE))
        rest = re.sub(r"\b(what|when|how|which)\b", "", rest, count=1, flags=re.IGNORECASE)
    return bool(MORE_THAN_A_COMMAND.search(rest))


class SpokenError(Exception):
    """A failure whose message is fit to be read out to the user."""


def speakable(text: str) -> str:
    """Make a reply safe for Flite, which reads plain ASCII."""
    text = re.sub(r"°\s*C\b", " degrees Celsius", text)
    text = re.sub(r"°\s*F\b", " degrees Fahrenheit", text)
    text = text.replace("°", " degrees").replace("’", "'").replace("—", ", ").replace("–", "-")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = " ".join(re.sub(r"[*_`#]+", "", text).split())
    if len(text) > MAX_REPLY_CHARS:
        text = text[:MAX_REPLY_CHARS].rsplit(" ", 1)[0] + "."
    return text


class Connection(http.client.HTTPSConnection):
    """HTTPS that tries IPv4 first and gives up quickly on dead addresses.

    Python tries every address in turn, IPv6 first, with the full timeout each.
    Google has eight, so a network with broken IPv6 would stall for minutes.
    """

    def connect(self):
        found = socket.getaddrinfo(self.host, self.port, type=socket.SOCK_STREAM)
        v4 = [a for a in found if a[0] == socket.AF_INET]
        v6 = [a for a in found if a[0] == socket.AF_INET6]
        failure = OSError("no usable address")
        for family, kind, proto, _, address in v4[:2] + v6[:1]:
            sock = socket.socket(family, kind, proto)
            sock.settimeout(CONNECT_TIMEOUT_S)
            try:
                sock.connect(address)
                sock.settimeout(self.timeout)
                self.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=self.host)
                return
            except OSError as error:
                sock.close()
                failure = error
        raise failure


def send_once(path: str, key: str, body: dict) -> tuple[int, str]:
    connection = Connection(HOST, timeout=REPLY_TIMEOUT_S)
    try:
        connection.request("POST", path, json.dumps(body).encode(),
                           {"Content-Type": "application/json", "x-goog-api-key": key})
        response = connection.getresponse()
        return response.status, response.read().decode(errors="replace")
    finally:
        connection.close()


def first_answer(attempt, waits=BACKUP_AFTER_S) -> tuple[int, str]:
    """Run attempt(), and again after each wait. Returns the first good result.

    Only the winner is used, so a tool never runs twice.
    """
    results = queue.Queue()

    def run():
        try:
            results.put(attempt())
        except Exception as error:
            results.put(error)

    waits = list(waits)
    failure = None
    running = 0
    start = True
    while True:
        if start:
            threading.Thread(target=run, daemon=True).start()
            running += 1
            start = False
        try:
            result = results.get(timeout=waits[0] if waits else None)
        except queue.Empty:
            waits.pop(0)
            start = True
            continue
        running -= 1
        if not isinstance(result, Exception) and result[0] == 200:
            return result
        failure = result
        if not isinstance(result, Exception) and result[0] < 500:
            waits = []  # refused, for example over the limit: do not add to it
        if waits:
            waits.pop(0)
            start = True
        elif not running:
            if isinstance(failure, Exception):
                raise failure
            return failure


def post(path: str, key: str, body: dict) -> dict:
    """Send one request, with backups if Google is slow or briefly unavailable."""
    try:
        status, reply = first_answer(lambda: send_once(path, key, body))
        if status == 200:
            return json.loads(reply)
    except (OSError, http.client.HTTPException, ValueError) as error:
        print(f"Gemini connection failed: {error!r}", file=sys.stderr, flush=True)
        raise SpokenError("I can't reach Google right now.") from error
    print(f"Gemini error {status}: {reply[:600]}", file=sys.stderr, flush=True)
    if status == 429:
        raise SpokenError("I've reached Google's usage limit. Please try again later.")
    if status in (401, 403) or "API key" in reply:
        raise SpokenError("Google didn't accept my key.")
    raise SpokenError("Google couldn't answer that.")


class Gemini:
    def __init__(self, tools, key: str | None = None, send=post):
        if key is None:
            try:
                key = KEY_FILE.read_text().strip()
            except OSError as error:
                raise SystemExit(f"Can't read the Gemini key: {error}") from error
        if not key:
            raise SystemExit(f"{KEY_FILE} is empty")
        self.key = key
        self.tools = tools
        self.send = send
        self.turns = []  # each turn is the list of messages for one question
        self.last_used = 0.0

    def __call__(self, text: str) -> str:
        if time.monotonic() - self.last_used > HISTORY_EXPIRES_S:
            self.turns.clear()
        turn = [{"role": "user", "parts": [{"text": text}]}]
        reply = self._answer(turn)
        # Only finished turns are remembered; a half-finished one would make
        # Google reject every later request.
        self.turns = (self.turns + [turn])[-HISTORY_TURNS:]
        self.last_used = time.monotonic()
        return reply

    def _answer(self, turn: list) -> str:
        question = turn[0]["parts"][0]["text"]
        for _ in range(MAX_ROUNDS):
            message = self._request(turn)
            turn.append(message)  # unchanged: it can hold signatures Google checks
            text = " ".join(p["text"] for p in message["parts"] if p.get("text") and not p.get("thought"))
            calls = [p["functionCall"] for p in message["parts"] if "functionCall" in p]
            if not calls:
                return speakable(text) or "I don't have an answer for that."
            results, spoken = self._run(calls)
            turn.append({"role": "user", "parts": results})
            if spoken is not None and not needs_more(question, calls):
                reply = speakable(f"{text} {spoken}")
                turn.append({"role": "model", "parts": [{"text": reply}]})
                return reply
        raise SpokenError("Sorry, I got stuck on that one.")

    def _run(self, calls: list) -> tuple[list, str | None]:
        """Run the tools. Also returns a sentence if no second request is needed."""
        results, sentences = [], []
        for call in calls:
            name, args = call.get("name", ""), call.get("args") or {}
            try:
                value = self.tools.call(name, args)
                response = value if isinstance(value, dict) else {"result": value}
                sentences.append(value if isinstance(value, str) else None)
            except Exception as error:  # the model gets to explain or correct it
                response = {"error": str(error)}
                sentences.append(None)
            print(f"Tool: {name}({json.dumps(args)}) -> {json.dumps(response)}", flush=True)
            part = {"name": name, "response": response}
            if "id" in call:
                part["id"] = call["id"]
            results.append({"functionResponse": part})
        return results, None if None in sentences else " ".join(sentences)

    def _request(self, turn: list) -> dict:
        data = self.send(PATH.format(model=MODEL), self.key, {
            "systemInstruction": {"parts": [{"text": INSTRUCTIONS}]},
            "contents": [m for old in self.turns for m in old] + turn,
            "tools": [{"functionDeclarations": DECLARATIONS}],
            "generationConfig": {"maxOutputTokens": 1024},
        })
        message = (data.get("candidates") or [{}])[0].get("content") or {}
        if not message.get("parts"):
            print(f"Gemini sent no content: {json.dumps(data)[:400]}", file=sys.stderr, flush=True)
            raise SpokenError("I don't have an answer for that.")
        return {"role": "model", **message}
