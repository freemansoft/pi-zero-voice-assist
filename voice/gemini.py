# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Google's Gemini, for assistant.py. All that is particular to Google is here.

The key is read from ~/.config/voice/gemini.key. On the free tier Google may use
the text to improve its products, so nothing sensitive should be sent.

    python3 voice/gemini.py --setup    asks for the key
    python3 voice/gemini.py --check    tries it
"""
import http.client
import json
import os
import re
import sys
import time
from pathlib import Path

import ai_setup
from assistant import SpokenError
from fallback import first_answer, ready
from net import Connection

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


def send_once(path: str, key: str, body: dict | None) -> tuple[int, str]:
    """A POST, or a GET if there is no body."""
    connection = Connection(HOST, timeout=REPLY_TIMEOUT_S)
    try:
        connection.request("GET" if body is None else "POST", path, None if body is None else json.dumps(body).encode(),
                           {"Content-Type": "application/json", "x-goog-api-key": key})
        response = connection.getresponse()
        return response.status, response.read().decode(errors="replace")
    finally:
        connection.close()


def hopeless(result) -> bool:
    """Such as a bad key, which no other model would accept."""
    return not isinstance(result, Exception) and result[0] < 500 and result[0] not in (404, 429)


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
    try:
        status, reply = first_answer([lambda m=m: ask_model(m, key, body) for m in ready(MODELS, resting)], hopeless, NEXT_AFTER_S)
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
    name = "Google"

    def __init__(self, key: str | None = None, send=post):
        if key is None:
            try:
                key = read_key()
            except OSError as error:
                raise SystemExit(f"Can't read the Gemini key: {error}") from error
        self.key = key
        self.send = send

    def ask(self, instructions: str, messages: list, tools: list) -> dict:
        return from_google(self.send(self.key, {
            "systemInstruction": {"parts": [{"text": instructions}]},
            "contents": [to_google(m) for m in messages],
            "tools": [{"functionDeclarations": tools}],
            "generationConfig": {"maxOutputTokens": 1024},
        }))

    def check(self) -> None:
        """Get the list of models, without asking any of them. Raises SpokenError, or OSError if there is no connection."""
        status, reply = send_once("/v1beta/models?pageSize=1000", self.key, None)
        if status in (400, 401, 403):
            raise SpokenError("Google didn't accept my key.")
        if status != 200:
            raise OSError(f"Google answered {status}")
        if not {f"models/{model}" for model in MODELS} & {m.get("name") for m in json.loads(reply).get("models", [])}:
            raise SpokenError("I can reach Google, but it doesn't list the models that I use.")

    @staticmethod
    def describe() -> str:
        """The models, for saying aloud."""
        names = [m.replace("-", " ").title() for m in dict.fromkeys(MODELS)]
        others = f", and then {' or '.join(names[1:])} if it is slow or busy" if names[1:] else ""
        return f"Google's {names[0]}{others}"


def to_google(message: dict) -> dict:
    if message["from"] == "tools":
        return {"role": "user", "parts": [{"functionResponse": {k: v for k, v in result.items() if v is not None}}
                                          for result in message["results"]]}
    if "raw" in message:  # unchanged, because it can hold signatures that Google checks
        return message["raw"]
    return {"role": message["from"], "parts": [{"text": message["text"]}]}


def from_google(data: dict) -> dict:
    content = (data.get("candidates") or [{}])[0].get("content") or {}
    parts = content.get("parts") or []
    if not parts:
        print(f"Gemini sent no content: {json.dumps(data)[:400]}", file=sys.stderr, flush=True)
    calls = [p["functionCall"] for p in parts if "functionCall" in p]
    return {"from": "model", "raw": {"role": "model", **content},
            "text": " ".join(p["text"] for p in parts if p.get("text") and not p.get("thought")),
            "calls": [{"id": c.get("id"), "name": c.get("name", ""), "args": c.get("args") or {}} for c in calls]}


def set_up() -> None:
    try:
        saved = read_key()
    except OSError:
        saved = ""
    key = ai_setup.ask_key(saved)
    if not key:
        raise ValueError("There is no key to save")
    ai_setup.save_privately(KEY_FILE, key)


if __name__ == "__main__":
    try:
        if "--setup" in sys.argv:
            set_up()
        sys.exit(0 if ai_setup.check(Gemini(read_key()), "Gemini") else 1)
    except (OSError, ValueError, EOFError) as problem:
        sys.exit(f"{problem}. Nothing more was done.")
