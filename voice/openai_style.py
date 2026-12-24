# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""AI services with an OpenAI-style address, on your network or in the cloud, for assistant.py.

All that is particular to that style is here.

    python3 voice/openai_style.py --setup    asks for the address, models and key
    python3 voice/openai_style.py --check    tries them
    python3 voice/openai_style.py --show     says which are saved, without the key
"""
import getpass
import http.client
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

from assistant import INSTRUCTIONS, SpokenError
from fallback import first_answer, ready
from net import Connection, NearbyConnection
from tools import DECLARATIONS

FILE = Path.home() / ".config" / "voice" / "openai.json"  # address, models and perhaps a key
REPLY_TIMEOUT_S = 60  # a server at home may have to load the model first
NEXT_TIMEOUT_S = 20  # in the cloud, when there is another model to ask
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
    def name(self) -> str:
        """For saying aloud."""
        if self.url.scheme == "http":
            return "the A I server on your network"
        return NAMES.get(self.url.hostname, self.url.hostname)

    def post(self, body: dict, timeout: float = REPLY_TIMEOUT_S) -> tuple[int, str, str]:
        """The status, the reply, and how long to wait if the service says so."""
        kind = Connection if self.url.scheme == "https" else NearbyConnection
        connection = kind(self.url.hostname, self.url.port, timeout=timeout)
        headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {self.key}"} if self.key else {})}
        try:
            try:
                connection.connect()
            except OSError as error:
                raise Unreachable(str(error)) from error
            connection.request("POST", f"{self.url.path}/chat/completions", json.dumps(body).encode(), headers)
            response = connection.getresponse()
            return response.status, response.read().decode(errors="replace"), response.getheader("Retry-After") or ""
        finally:
            connection.close()

    def describe(self) -> str:
        """The models, for saying aloud, without their punctuation: "llama3.1:8b" and "openai/gpt-5"."""
        names = [" ".join(re.sub(r"[^A-Za-z0-9.]+", " ", model).split()) for model in self.models]
        others = f", and then {' or '.join(names[1:])} if it can't answer" if names[1:] else ""
        return f"{self.name}, with the model {names[0]}{others}"

    def ask(self, instructions: str, messages: list, tools: list) -> dict:
        request = {"tools": to_functions(tools),
                   "messages": [{"role": "system", "content": instructions}, *(o for m in messages for o in to_openai(m))]}
        models = ready(self.models, self.resting)
        # One at a time: asking two at once would use up limits, or make a server at home load both.
        try:
            status, reply = first_answer([lambda m=m: self.ask_model(m, request, m == models[-1]) for m in models], hopeless)
        except (OSError, http.client.HTTPException) as error:
            raise SpokenError(f"I can't reach {self.name} right now.") from error
        except (ValueError, LookupError, TypeError, AttributeError) as error:
            raise SpokenError(f"I didn't understand the reply from {self.name}.") from error
        if status != 200:
            raise SpokenError(self.explain(status, reply))
        return reply

    def ask_model(self, model: str, request: dict, last: bool) -> tuple:
        """200 and the message, or another status and what the service said."""
        timeout = REPLY_TIMEOUT_S if last or self.url.scheme == "http" else NEXT_TIMEOUT_S
        start = time.monotonic()
        try:
            limit = self.limits.get(model, "max_tokens")
            status, reply, wait = self.post({**request, "model": model, limit: MAX_TOKENS}, timeout)
            if status == 400 and limit == "max_tokens" and "max_completion_tokens" in reply:
                limit = self.limits[model] = "max_completion_tokens"  # OpenAI's newer models insist on this name
                status, reply, wait = self.post({**request, "model": model, limit: MAX_TOKENS}, timeout)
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
    key = getpass.getpass(f"Key, or Return {'to keep the saved one' if same else 'for none'}: ").strip()
    key = key or (old["key"] if same else "")
    if not re.fullmatch(r"[!-~]*", key):
        raise ValueError("A key can't have spaces or accents in it")
    FILE.parent.mkdir(parents=True, exist_ok=True)
    part = FILE.with_suffix(".part")
    part.unlink(missing_ok=True)
    with open(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as file:
        json.dump({"address": address, "model": model, "key": key}, file)
    part.replace(FILE)
    print("Saved.")


def show() -> None:
    settings = read_settings()
    count = len(split_models(settings["model"]))
    print(f"{urlsplit(settings['address']).hostname}, {count} model{'s' if count > 1 else ''}")


def check() -> bool:
    """Ask each model to use a tool, without running it."""
    settings = read_settings()
    print("Trying it. The first time can take a while...", flush=True)
    return all([check_model(OpenAIStyle(**{**settings, "model": model})) for model in split_models(settings["model"])])


def check_model(service: OpenAIStyle) -> bool:
    model = service.models[0]
    try:
        reply = service.ask(INSTRUCTIONS, [{"from": "user", "text": "Turn the light on."}], DECLARATIONS)
    except SpokenError as error:
        print(f"{model}: {error}")
        return False
    if [call["name"] for call in reply["calls"]] == ["set_led"]:
        print(f"{model} works, and it can use the tools.")
        return True
    print(f"{model} answered, but did not use the right tool. Another model may do better.")
    return False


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
