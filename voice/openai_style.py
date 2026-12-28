# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""AI services with an OpenAI-style address, on your network or in the cloud, for assistant.py.

All that is particular to that style is here.

    python3 voice/openai_style.py --setup    asks for the address, models and key
    python3 voice/openai_style.py --check    tries them
    python3 voice/openai_style.py --show     says which are saved, without the key
"""
import http.client
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import ai_setup
from assistant import SpokenError
from fallback import first_answer, ready
from net import Connection, NearbyConnection

FILE = Path.home() / ".config" / "voice" / "openai.json"  # address, models and perhaps a key
HOME_TIMEOUT_S = 60  # a server at home may have to load the model first
CLOUD_TIMEOUT_S = 20
# In the cloud, ask the next model too if there is no answer after this long. The slowest of 38 from
# Groq took 2.8 s. The first carries on, because some models think for longer than this.
NEXT_AFTER_S = 3.0
REST_S = 60  # for a model that is over its limit, if the service doesn't say how long
MAX_TOKENS = 2048  # which includes any thinking
NAMES = {"api.openai.com": "OpenAI", "api.groq.com": "Groq", "openrouter.ai": "OpenRouter", "api.mistral.ai": "Mistral",
         "generativelanguage.googleapis.com": "Google"}


def tidy_address(address: str) -> str:
    """Accepts what people are likely to have: "192.168.1.5:11434" becomes "http://192.168.1.5:11434/v1"."""
    address = address.strip()
    if "://" not in address:
        address = f"http://{address}"
    parts = urlsplit(address)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.query or re.search(r"\s", address):
        raise ValueError("The address should look like https://api.example.com/v1")
    parts.port  # raises ValueError if it is not a number
    path = re.sub(r"/chat/completions$", "", parts.path.rstrip("/"))
    return f"{parts.scheme}://{parts.netloc}{path or '/v1'}"


def read_settings() -> dict:
    """Raises OSError or ValueError if there are none, or they make no sense."""
    saved = json.loads(FILE.read_text(encoding="utf-8"))
    if not isinstance(saved, dict) or not all(isinstance(saved.get(name), str) and saved[name].strip(" ,") for name in ("address", "model")):
        raise ValueError(f"{FILE} needs an address and a model")
    return {"address": tidy_address(saved["address"]), "model": saved["model"], "key": str(saved.get("key") or "")}


def to_openai(message: dict) -> list[dict]:
    if message["from"] == "tools":
        return [{"role": "tool", "tool_call_id": r["id"], "content": json.dumps(r["response"])} for r in message["results"]]
    if "raw" in message:
        return [message["raw"]]
    return [{"role": "assistant" if message["from"] == "model" else "user", "content": message["text"]}]


def to_functions(tools: list[dict]) -> list[dict]:
    return [{"type": "function", "function": {**t, "parameters": with_blanks(t.get("parameters", {}))}} for t in tools]


def with_blanks(parameters: dict) -> dict:
    """Let what is optional be null. Some models send that, and Groq then refuses its own model's answer."""
    properties = {}
    for name, about in parameters.get("properties", {}).items():
        if name not in parameters.get("required", []):
            about = {**about, "type": [about["type"], "null"], **({"enum": [*about["enum"], None]} if "enum" in about else {})}
        properties[name] = about
    return {"type": "object", **parameters, "properties": properties}


def said_once(text: str) -> str:
    """One copy of an answer that is the same thing twice, as gpt-oss-120b on Groq sometimes sends.

    Only for whole sentences of a few words, because "Bye. Bye." could be meant.
    """
    doubled = re.fullmatch(r"(.+[.!?])\s*\1", text, re.DOTALL)
    if not doubled or len(doubled[1].split()) < 3:
        return text
    print("The answer came twice, so one copy was dropped", flush=True)
    return doubled[1]


def split_models(models: str) -> list[str]:
    return list(dict.fromkeys(m.strip() for m in models.split(",") if m.strip()))


class Unreachable(OSError):
    """There is no connection to the service, so its other models can't help."""


def hopeless(result) -> bool:
    return isinstance(result, Unreachable) or (not isinstance(result, Exception) and result[0] == 401)


class OpenAIStyle:
    def __init__(self, address: str, model: str, key: str = ""):
        self.url = urlsplit(address)
        self.models = split_models(model)  # the best first; the others are for when it can't answer
        self.key = key
        self.limits = {}  # model -> what the service calls max_tokens for it, if not that
        self.resting = {}  # model -> when it can be used again
        self.calls = 0

    @property
    def at_home(self) -> bool:
        return self.url.scheme == "http"

    @property
    def name(self) -> str:
        """For saying aloud."""
        if self.at_home:
            return "the A I server on your network"
        return NAMES.get(self.url.hostname, self.url.hostname)

    def post(self, body: dict) -> tuple[int, str, str]:
        """The status, the reply, and how long to wait if the service says so."""
        return self.send("POST", "/chat/completions", json.dumps(body).encode())

    def send(self, method: str, path: str, body: bytes | None = None) -> tuple[int, str, str]:
        kind = Connection if self.url.scheme == "https" else NearbyConnection
        connection = kind(self.url.hostname, self.url.port, timeout=HOME_TIMEOUT_S if self.at_home else CLOUD_TIMEOUT_S)
        headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {self.key}"} if self.key else {})}
        try:
            try:
                connection.connect()
            except OSError as error:
                raise Unreachable(str(error)) from error
            connection.request(method, f"{self.url.path}{path}", body, headers)
            response = connection.getresponse()
            return response.status, response.read().decode(errors="replace"), response.getheader("Retry-After") or ""
        finally:
            connection.close()

    def check(self) -> None:
        """Get the list of models, without asking any of them. Raises SpokenError, or OSError if there is no connection."""
        status, reply, _ = self.send("GET", "/models")
        if status == 404:
            return  # it answered, but has no list
        if status != 200:
            print(f"{self.name} models error {status}", file=sys.stderr, flush=True)
            raise SpokenError(self.explain(status, ""))
        listed = {str(m.get("id")) for m in json.loads(reply)["data"]}
        if not any({m, f"{m}:latest", f"models/{m}", m.rpartition(":")[0]} & listed for m in self.models):
            raise SpokenError(f"I can reach {self.name}, but it doesn't list the models that I use.")

    def describe(self) -> str:
        """The models, for saying aloud, without their punctuation: "llama3.1:8b" and "openai/gpt-5"."""
        names = [" ".join(re.sub(r"[^A-Za-z0-9.]+", " ", model).split()) for model in self.models]
        others = f", and then {' or '.join(names[1:])} if it can't answer" if names[1:] else ""
        return f"{self.name}, with the model {names[0]}{others}"

    def ask(self, instructions: str, messages: list, tools: list) -> dict:
        request = {"tools": to_functions(tools),
                   "messages": [{"role": "system", "content": instructions}, *(o for m in messages for o in to_openai(m))]}
        models = ready(self.models, self.resting)
        # At home, never two at once, because the server would have to load both.
        wait = None if self.at_home else NEXT_AFTER_S
        try:
            status, reply = first_answer([lambda m=m: self.ask_model(m, request) for m in models], hopeless, wait)
        except (OSError, http.client.HTTPException) as error:
            raise SpokenError(f"I can't reach {self.name} right now.") from error
        except (ValueError, LookupError, TypeError, AttributeError) as error:
            raise SpokenError(f"I didn't understand the reply from {self.name}.") from error
        if status != 200:
            raise SpokenError(self.explain(status, reply))
        return reply

    def ask_model(self, model: str, request: dict) -> tuple:
        """200 and the message, or another status and what the service said."""
        start = time.monotonic()
        try:
            limit = self.limits.get(model, "max_tokens")
            status, reply, wait = self.post({**request, "model": model, limit: MAX_TOKENS})
            if status == 400 and limit == "max_tokens" and "max_completion_tokens" in reply:
                limit = self.limits[model] = "max_completion_tokens"  # OpenAI's newer models insist on this name
                status, reply, wait = self.post({**request, "model": model, limit: MAX_TOKENS})
        except (OSError, http.client.HTTPException) as error:
            print(f"{model} failed: {error!r}", file=sys.stderr, flush=True)
            if isinstance(error, TimeoutError):
                self.resting[model] = time.monotonic() + REST_S
            raise
        if status != 200:
            if self.key:
                reply = reply.replace(self.key, "(key)")  # some services repeat it
            print(f"{model} error {status}: {' '.join(reply.split())[:300]}", file=sys.stderr, flush=True)
            if status == 429:
                self.resting[model] = time.monotonic() + (int(wait) + 1 if re.fullmatch(r"\d{1,6}", wait) else REST_S)
            return status, reply
        try:
            message = self.from_openai(json.loads(reply)["choices"][0]["message"])
        except (ValueError, LookupError, TypeError, AttributeError) as error:
            print(f"{model} sent something unexpected: {error!r}: {reply[:300]!r}", file=sys.stderr, flush=True)
            raise
        print(f"{model} answered in {time.monotonic() - start:.1f} s", flush=True)
        return status, message

    def explain(self, status: int, reply: str) -> str:
        if status in (401, 403):
            return f"{self.name} didn't accept my key.".replace("the A I", "The A I", 1)
        if status == 429:
            return f"I've reached the usage limit of {self.name}. Please try again later."
        if "support tools" in reply:
            return "That A I model can't use my tools. Please choose another."
        if status == 404:
            return f"I can't find that A I model on {self.name}."
        return f"I couldn't get an answer from {self.name}."

    def from_openai(self, message: dict) -> dict:
        text = re.sub(r"<think>.*?(?:</think>|$)", "", message.get("content") or "", flags=re.DOTALL).strip()
        text = said_once(text)  # here, so that it isn't remembered twice either
        found = []
        calls = message.get("tool_calls") or []
        for call in calls:
            self.calls += 1
            call.setdefault("type", "function")
            call["id"] = call.get("id") or f"call_{self.calls}"
            args = call["function"].get("arguments") or "{}"
            try:
                args = json.loads(args) if isinstance(args, str) else args
            except ValueError:
                args = None
            if not isinstance(call["function"].get("arguments"), str):
                call["function"]["arguments"] = json.dumps(args)  # which is how others want it back
            if not isinstance(args, dict):
                args = {"unreadable": True}  # so that the tool refuses, and the model hears why
            args = {name: value for name, value in args.items() if name and value is not None}  # leave out blanks
            found.append({"id": call["id"], "name": call["function"]["name"], "args": args})
        # Only what every service takes back. The calls can hold signatures, so they stay as they are.
        return {"from": "model", "text": text, "calls": found,
                "raw": {"role": "assistant", "content": text, **({"tool_calls": calls} if calls else {})}}


def set_up() -> None:
    """Ask for the settings, and save them where only this user can read them."""
    try:
        old = read_settings()
    except (OSError, ValueError):
        old = {"address": "", "model": "", "key": ""}
    print("The address is the part before /chat/completions, such as http://192.168.1.5:11434/v1")

    def ask(prompt: str, saved: str) -> str:
        return input(f"{prompt} [{saved}]: " if saved else f"{prompt}: ").strip() or saved
    address = tidy_address(ask("Address", old["address"]))
    print("The others are only asked if the first can't answer. Put commas between them.")
    model = ",".join(split_models(ask("Models, best first", old["model"])))
    if not model:
        raise ValueError("It needs the name of a model")
    same = old["key"] and urlsplit(address).netloc == urlsplit(old["address"]).netloc  # never send a key somewhere new
    key = ai_setup.ask_key(old["key"] if same else "")
    ai_setup.save_privately(FILE, json.dumps({"address": address, "model": model, "key": key}))


def show() -> None:
    settings = read_settings()
    count = len(split_models(settings["model"]))
    print(f"{urlsplit(settings['address']).hostname}, {count} model{'s' if count > 1 else ''}")


def check() -> bool:
    """Ask each model to use a tool, without running it."""
    settings = read_settings()
    print("Trying it. The first time can take a while...", flush=True)
    return all([ai_setup.check(OpenAIStyle(**{**settings, "model": model}), model) for model in split_models(settings["model"])])


if __name__ == "__main__":
    try:
        if "--show" in sys.argv:
            show()
            sys.exit()
        if "--setup" in sys.argv:
            set_up()
        sys.exit(0 if check() else 1)
    except (OSError, ValueError, EOFError) as problem:
        sys.exit(f"{problem}. Nothing more was done.")
