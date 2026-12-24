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
import sys
import threading
import time
import unicodedata
from pathlib import Path

from net import Connection
from tools import DECLARATIONS, PRIVATE

KEY_FILE = Path.home() / ".config" / "voice" / "gemini.key"

# The models to ask, in order. One that is listed twice is asked again if it is slow.
# On the free tier, the first gives better answers but only allows 20 requests a day,
# and the last is clever but often busy.
MODELS = os.environ.get(
    "GEMINI_MODEL",
    "gemini-3-flash-preview,gemini-3.5-flash-lite,gemini-3.5-flash-lite,gemini-helium").split(",")
HOST = "generativelanguage.googleapis.com"
PATH = "/v1beta/models/{model}:generateContent"

REPLY_TIMEOUT_S = 20

# Google can take 0.5 or over 6 s for the same question, at random. If there is no
# answer after this long, the next model is asked too, and the first answer is used.
NEXT_AFTER_S = 1.0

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
You have no internet access, apart from the weather and Wikipedia tools, so say so when asked for
news or other live facts.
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


SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")
SYMBOLS = {"½": "half", "¼": "quarter", "¾": "three quarters"}
WORDS = {"×": "times", "÷": "divided by", "≈": "about", "≤": "at most", "≥": "at least", "±": "plus or minus",
         "≠": "is not", "→": "to", "π": "pi", "−": "minus"}
MONEY = {"£": "pounds", "€": "euros", "¥": "yen"}


def power(found: re.Match) -> str:
    digits = found[0].translate(SUPERSCRIPTS)
    return {"2": " squared", "3": " cubed"}.get(digits, f" to the power of {digits.replace('-', 'minus ')}")


def spell_out(text: str) -> str:
    """Put symbols into words, because losing one can change a number."""
    text = re.sub("[½¼¾]", lambda m: ("a " if m[0] != "¾" else "") + SYMBOLS[m[0]],
                  re.sub(r"(?<=\d)\s*(?=[½¼¾])", " and ", text))
    text = re.sub("[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+", power, text)
    text = re.sub(r"([£€¥])\s?(\d[\d,]*(?:\.\d+)?(?: (?:thousand|million|billion|trillion))?)",
                  lambda m: f"{m[2]} {MONEY[m[1]]}", text)
    return re.sub("[" + "".join(WORDS) + "]", lambda m: f" {WORDS[m[0]]} ", text)


def speakable(text: str) -> str:
    """Make a reply safe for Flite, which reads plain ASCII."""
    text = spell_out(text)
    text = re.sub(r"°\s*C\b", " degrees Celsius", text)
    text = re.sub(r"°\s*F\b", " degrees Fahrenheit", text)
    text = text.replace("°", " degrees").replace("’", "'").replace("—", ", ").replace("–", "-")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = " ".join(re.sub(r"[*_`#]+", "", text).split())
    if len(text) > MAX_REPLY_CHARS:
        text = text[:MAX_REPLY_CHARS].rsplit(" ", 1)[0] + "."
    return text


def send_once(path: str, key: str, body: dict) -> tuple[int, str]:
    connection = Connection(HOST, timeout=REPLY_TIMEOUT_S)
    try:
        connection.request("POST", path, json.dumps(body).encode(),
                           {"Content-Type": "application/json", "x-goog-api-key": key})
        response = connection.getresponse()
        return response.status, response.read().decode(errors="replace")
    finally:
        connection.close()


def first_answer(attempts: list, wait: float = NEXT_AFTER_S) -> tuple[int, str]:
    """Run the attempts until one gives a good result, and return that.

    The next one starts when there has been no result for a while, or at once if one
    fails. Earlier ones carry on, and only the winner is used, so a tool never runs
    twice.
    """
    results = queue.Queue()

    def run(attempt):
        try:
            results.put(attempt())
        except Exception as error:
            results.put(error)

    attempts = list(attempts)
    failure = None
    running = 0
    start = True
    while True:
        if start:
            threading.Thread(target=run, args=(attempts.pop(0),), daemon=True).start()
            running += 1
            start = False
        try:
            result = results.get(timeout=wait if attempts else None)
        except queue.Empty:
            start = True
            continue
        running -= 1
        if not isinstance(result, Exception) and result[0] == 200:
            return result
        failure = result
        if not isinstance(result, Exception) and result[0] < 500 and result[0] not in (404, 429):
            attempts = []  # such as a bad key, which no other model would accept
        if attempts:
            start = True
        elif not running:
            if isinstance(failure, Exception):
                raise failure
            return failure


DAILY_LIMIT_REST_S = 3600
resting = {}  # model -> when it can be used again, after going over its limit


def ask_model(model: str, key: str, body: dict) -> tuple[int, str]:
    start = time.monotonic()
    try:
        status, reply = send_once(PATH.format(model=model), key, body)
    except Exception as error:
        print(f"{model} failed: {error!r}", file=sys.stderr, flush=True)
        raise
    if status == 200:
        print(f"{model} answered in {time.monotonic() - start:.1f} s", flush=True)
        return status, reply
    print(f"{model} error {status}: {' '.join(reply.split())[:300]}", file=sys.stderr, flush=True)
    if status == 429:
        delay = re.search(r'"retryDelay":\s*"(\d+)', reply)
        rest = int(delay[1]) + 1 if delay else 60
        if "PerDay" in reply:  # Google still suggests a short delay
            rest = max(rest, DAILY_LIMIT_REST_S)
        resting[model] = time.monotonic() + rest
    return status, reply


def post(key: str, body: dict) -> dict:
    """Send a request to the models in turn, skipping those over their limit."""
    ready = [m for m in MODELS if resting.get(m, 0) <= time.monotonic()] or MODELS
    try:
        status, reply = first_answer([lambda m=m: ask_model(m, key, body) for m in ready])
        if status == 200:
            return json.loads(reply)
    except (OSError, http.client.HTTPException, ValueError) as error:
        raise SpokenError("I can't reach Google right now.") from error
    if status == 429:
        raise SpokenError("I've reached Google's usage limit. Please try again later.")
    if status in (401, 403) or "API key" in reply:
        raise SpokenError("Google didn't accept my key.")
    raise SpokenError("Google couldn't answer that.")


def read_key() -> str:
    """Raises OSError if there is no key."""
    key = KEY_FILE.read_text().strip()
    if not key:
        raise OSError(f"{KEY_FILE} is empty")
    return key


class Gemini:
    def __init__(self, tools, key: str | None = None, send=post):
        if key is None:
            try:
                key = read_key()
            except OSError as error:
                raise SystemExit(f"Can't read the Gemini key: {error}") from error
        self.key = key
        self.tools = tools
        self.send = send
        self.turns = []  # each turn is the list of messages for one question
        self.last_used = 0.0
        self.said = []  # by the tools, just now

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
        done = []  # what the tools have said so far
        for _ in range(MAX_ROUNDS):
            try:
                message = self._request(turn)
            except SpokenError as error:
                return self._partly(turn, done, error)
            turn.append(message)  # unchanged: it can hold signatures Google checks
            text = " ".join(p["text"] for p in message["parts"] if p.get("text") and not p.get("thought"))
            calls = [p["functionCall"] for p in message["parts"] if "functionCall" in p]
            if not calls:
                if reply := speakable(text):
                    return reply
                turn.pop()  # empty
                return self._partly(turn, done, SpokenError("I don't have an answer for that."))
            results, spoken = self._run(calls)
            turn.append({"role": "user", "parts": results})
            if any(s and c.get("name") in PRIVATE for c, s in zip(calls, self.said)):
                # Google can't add to what it isn't told, so stop here.
                turn.append({"role": "model", "parts": [{"text": "I read them out."}]})
                return speakable(" ".join(s for s in done + self.said if isinstance(s, str)))
            done += [r["functionResponse"]["response"].get("result") for r in results]
            if spoken is not None and not needs_more(question, calls):
                reply = speakable(f"{text} {spoken}")
                turn.append({"role": "model", "parts": [{"text": reply}]})
                return reply
        return self._partly(turn, done, SpokenError("Sorry, I got stuck on that one."))

    @staticmethod
    def _partly(turn: list, done: list, error: SpokenError) -> str:
        """Say what was done before the error, so that nobody asks for it again."""
        said = list(dict.fromkeys(s for s in done if isinstance(s, str)))
        if not said:
            raise error
        reply = speakable(f"{' '.join(said)} {error}")
        turn.append({"role": "model", "parts": [{"text": reply}]})
        return reply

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
            if name in PRIVATE and "result" in response:
                response = {"result": "Read aloud to the user."}
            part = {"name": name, "response": response}
            if "id" in call:
                part["id"] = call["id"]
            results.append({"functionResponse": part})
        self.said = sentences
        return results, None if None in sentences else " ".join(sentences)

    def _request(self, turn: list) -> dict:
        self.tools.light.asking_google()
        try:
            data = self.send(self.key, {
                "systemInstruction": {"parts": [{"text": INSTRUCTIONS}]},
                "contents": [m for old in self.turns for m in old] + turn,
                "tools": [{"functionDeclarations": DECLARATIONS}],
                "generationConfig": {"maxOutputTokens": 1024},
            })
        finally:
            self.tools.light.working()
        message = (data.get("candidates") or [{}])[0].get("content") or {}
        if not message.get("parts"):
            print(f"Gemini sent no content: {json.dumps(data)[:400]}", file=sys.stderr, flush=True)
            raise SpokenError("I don't have an answer for that.")
        return {"role": "model", **message}
