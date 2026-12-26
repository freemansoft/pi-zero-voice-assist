# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""A conversation with an AI model that can use the tools, whichever service runs it.

A service is an object with a name, for saying aloud, and

    ask(instructions, messages, tools) -> the model's message

tools is DECLARATIONS from tools.py. It raises SpokenError if it can't get an answer.
gemini.py and openai_style.py each have one, and hold all that is particular to it. A
message is a dictionary:

    {"from": "user", "text": ...}
    {"from": "model", "text": ..., "calls": [{"id", "name", "args"}], "raw": ...}
    {"from": "tools", "results": [{"id", "name", "response"}]}

raw is for the service alone: the message as it came, to be sent back unchanged.
"""
import json
import re
import sys
import time
import unicodedata

import whoami
from tools import PRIVATE

MAX_ROUNDS = 4  # requests per question, so that a confused model cannot loop
HISTORY_TURNS = 6
HISTORY_EXPIRES_S = 300
MAX_REPLY_CHARS = 600

# Signs that a request holds more than one plain command. Models tend to run the
# tool first and answer the rest afterwards, so it has to be asked again. Matching
# too often only costs a request.
MORE_THAN_A_COMMAND = re.compile(
    r"\?|\b(and|then|also|who|what|when|where|why|how|which|tell|explain)\b", re.IGNORECASE)

# "Can you turn the light on?" is a plain command, not a question.
POLITE = re.compile(r"^\W*(?:can|could|will|would) you\b(.*?)\??\s*$", re.IGNORECASE)

INSTRUCTIONS = f"""You are {whoami.SPOKEN}, a voice assistant on a small device with one light.
Your reply is spoken aloud, so use one or two short, plain sentences with no
markdown, lists, symbols or emoji. Answer only what was asked.
The user's words come from speech recognition and may contain mistakes. Work out
the likely meaning, and ask if it is unclear. The device only listens for an answer if your reply
ends with a question, so end with one when you need an answer, and never just to offer more help.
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
    text = text.replace("°", " degrees").replace("’", "'").replace("—", ", ")
    text = re.sub("[\u2010-\u2013]", "-", text)  # kinds of hyphen that would be lost, such as in "French-colonial"
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = " ".join(re.sub(r"[*_`#]+", "", text).split())
    text = re.sub(r"\b(\d{1,2}) ?: ?(\d\d)\b", r"\1:\2", text)  # some models put thin spaces in a time
    if len(text) > MAX_REPLY_CHARS:
        text = text[:MAX_REPLY_CHARS].rsplit(" ", 1)[0] + "."
    return text


class Assistant:
    def __init__(self, tools, service):
        self.tools = tools
        self.service = service
        self.turns = []  # each turn is the list of messages for one question
        self.last_used = 0.0
        self.said = []  # by the tools, just now

    def __call__(self, text: str) -> str:
        if time.monotonic() - self.last_used > HISTORY_EXPIRES_S:
            self.turns.clear()
        turn = [{"from": "user", "text": text}]
        reply = self._answer(turn)
        # Only finished turns are remembered; a half-finished one would make
        # the service reject every later request.
        self.turns = (self.turns + [turn])[-HISTORY_TURNS:]
        self.last_used = time.monotonic()
        return reply

    def _answer(self, turn: list) -> str:
        question = turn[0]["text"]
        done = []  # what the tools have said so far
        for _ in range(MAX_ROUNDS):
            try:
                message = self._ask(turn)
            except SpokenError as error:
                return self._partly(turn, done, error)
            text, calls = message["text"], message["calls"]
            if not calls:
                if reply := speakable(text):
                    turn.append(message)
                    return reply
                return self._partly(turn, done, SpokenError("I don't have an answer for that."))
            turn.append(message)
            results, spoken = self._run(calls)
            turn.append({"from": "tools", "results": results})
            if any(s and c["name"] in PRIVATE for c, s in zip(calls, self.said)):
                # The model can't add to what it isn't told, so stop here.
                turn.append(said_by_model("I read them out."))
                return speakable(" ".join(s for s in done + self.said if isinstance(s, str)))
            done += [r["response"].get("result") for r in results]
            if spoken is not None and not needs_more(question, calls):
                reply = speakable(f"{text} {spoken}")
                turn.append(said_by_model(reply))
                return reply
        return self._partly(turn, done, SpokenError("Sorry, I got stuck on that one."))

    @staticmethod
    def _partly(turn: list, done: list, error: SpokenError) -> str:
        """Say what was done before the error, so that nobody asks for it again."""
        said = list(dict.fromkeys(s for s in done if isinstance(s, str)))
        if not said:
            raise error
        reply = speakable(f"{' '.join(said)} {error}")
        turn.append(said_by_model(reply))
        return reply

    def _run(self, calls: list) -> tuple[list, str | None]:
        """Run the tools. Also returns a sentence if no second request is needed."""
        results, sentences = [], []
        for call in calls:
            name, args = call["name"], call["args"]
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
            results.append({"id": call["id"], "name": name, "response": response})
        self.said = sentences
        return results, None if None in sentences else " ".join(sentences)

    def _ask(self, turn: list) -> dict:
        self.tools.light.waiting()
        try:
            return self.service.ask(INSTRUCTIONS, [m for old in self.turns for m in old] + turn, self.tools.offered())
        finally:
            self.tools.light.working()


def said_by_model(text: str) -> dict:
    return {"from": "model", "text": text, "calls": []}
