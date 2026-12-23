# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Simple requests, handled on the Pi without asking Gemini.

The requests are listed in commands.py, which is the place to add more. A request has
to match one completely, or be made of several that do. Anything else, such as "turn
the light on and tell me a joke", goes to Gemini.
"""
import json
import re
import sys

from commands import COMMANDS, WORDS
from gemini import SpokenError, speakable
from weather import WEEKDAYS

UNITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
         "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
NUMBERS = {word: value for value, word in enumerate(UNITS)}
NUMBERS.update({word: 20 + 10 * i for i, word in enumerate(TENS)})
NUMBERS.update({f"{ten} {UNITS[n]}": 20 + 10 * i + n for i, ten in enumerate(TENS) for n in range(1, 10)})
NUMBERS.update({"a hundred": 100, "one hundred": 100})
NUMBER_WORDS = re.compile(r"\b(" + "|".join(sorted(NUMBERS, key=len, reverse=True)) + r")\b")

SECONDS = {"second": 1, "minute": 60, "hour": 3600}
AMOUNT = r"(?:\d+(?: and a half)?|an?|half an?) (?:second|minute|hour)s?(?: and a half)?"
WHEN = r"(?:right now|now|today|tomorrow|(?:on |this )?(?:" + "|".join(WEEKDAYS) + "))"
PLACE = r"(?!(?:the|my|a) )[a-z][a-z.,' ]{1,50}?"

# Words that mean the request is about more than a place.
NOT_A_PLACE = re.compile(r"\b(" + "|".join([
    "and|or|an|tonight|today|tomorrow|now|week|weekend|next|month|year|morning|evening|afternoon|night|compared|home|house",
    *WEEKDAYS, "january|february|march|april|may|june|july|august|september|october|november|december",
    "spring|summer|autumn|fall|winter|christmas|easter|here|there|space|celsius|fahrenheit|degrees|kelvin",
    "how|what|why|who|when|where|like|long|real|sure|example|general|total|me|you|it|that|this",
    "english|spanish|french|german|italian"]) + r")\b")
NOT_A_LABEL = {"a", "an", "the", "new", "another", "my", "no", "cancel", "stop", "pause", "reset", "delete", "clear",
               "check", "list", "restart", "end"}


def seconds(words: str) -> int:
    """How long "1 hour and 30 minutes" or "2 and a half minutes" is."""
    total = 0.0
    seen = set()
    for count, half, unit, half_after in re.findall(
            r"(\d+|half an?|an?)( and a half)? (second|minute|hour)s?( and a half)?", words):
        if unit in seen:  # "5 minutes and 10 minutes" is not 15
            raise ValueError(f"{unit} was given twice")
        seen.add(unit)
        amount = 0.5 if count.startswith("half") else int(count) if count.isdigit() else 1
        total += (amount + (0.5 if half or half_after else 0)) * SECONDS[unit]
    return round(total)


def flash_count(words: str) -> int:
    return {"once": 1, "twice": 2}.get(words) or int(words.split()[0])


def day(words: str) -> str:
    return re.sub(r"^(?:on|this|right) ", "", words)


def place(words: str) -> str:
    if NOT_A_PLACE.search(words):
        raise ValueError(f"{words} is not a place")
    # The end of "Washington, D.C." matters to the lookup.
    return re.sub(r"(\.[a-z])$", r"\1.", words.strip(" .,"))


def label(words: str) -> str:
    if words in NOT_A_LABEL:
        raise ValueError(f"{words} is not a label")
    return words


# What a {slot} in commands.py matches, the argument it becomes, and how it is read.
SLOTS = {
    "percent": (r"\d+(?: percent)?", "percent", lambda words: int(words.split()[0])),
    "times": (r"\d+ times?|once|twice", "times", flash_count),
    "duration": (rf"{AMOUNT}(?:(?: and)? {AMOUNT})*", "seconds", seconds),
    "label": (r"[a-z]+", "label", label),
    "when": (WHEN, "when", day),
    "place": (PLACE, "place", place),
}


def tidy(text: str) -> str:
    """Lower case, without the politeness, and with common short forms written out."""
    text = text.lower().replace("’", "'").replace("%", " percent").replace("-", " ")
    text = re.sub(r"\b(what|how|it|that)'s\b", r"\1 is", text)
    text = re.sub(r"^\W*(?:(?:hey |hi )?(?:jarvis|sparky)\b\W*)?", "", text)
    text = re.sub(r"^(?:please|okay|ok|so|now)\b\W*", "", text)
    text = re.sub(r"^(?:can|could|would|will) you\b\W*(?:please\b\W*)?", "", text)
    text = re.sub(r"^tell me (?=what|how)", "", text)
    text = re.sub(r"\W*\b(?:please|for me|thanks|thank you)\W*$", "", text)
    return " ".join(text.strip(" .,!?").split())


def compile_phrase(phrase: str) -> re.Pattern:
    """Turn a phrase from commands.py into a pattern for words that each end in a space."""
    while (expanded := re.sub(r"\{(\w+)\}", lambda m: WORDS.get(m[1], m[0]), phrase)) != phrase:
        phrase = expanded
    count = 0
    result = ""
    for token in re.findall(r"\{\w+\}|[\[\]()|]|[^\s\[\]()|{}]+", phrase):
        if token[0] == "{":
            count += 1  # a slot can be used twice, but a group name cannot
            result += f"(?P<{token[1:-1]}_{count}>{SLOTS[token[1:-1]][0]}) "
        else:
            result += {"[": "(?:", "]": ")?", "(": "(?:", ")": ")", "|": "|"}.get(token) or re.escape(token) + " "
    return re.compile(result)


PATTERNS = [(tool, args, compile_phrase(phrase)) for tool, args, phrases in COMMANDS for phrase in phrases]


def command(text: str) -> tuple[str, dict] | None:
    """The tool and arguments for one tidied request."""
    # Places keep their commas and full stops: "portland, maine". So do numbers: "1.5"
    # is not 15, and matches nothing here.
    plain = NUMBER_WORDS.sub(lambda m: str(NUMBERS[m[1]]), re.sub(r"(?<!\d)[.,]|[.,](?!\d)|[!?]", "", text))
    for tool, args, pattern in PATTERNS:
        found = pattern.fullmatch(plain + " ") or "place" in pattern.pattern and pattern.fullmatch(text + " ")
        if not found:
            continue
        values = {}
        try:
            for group, words in found.groupdict().items():
                if words is None:
                    continue
                _, name, read = SLOTS[group.rsplit("_", 1)[0]]
                if name in values:
                    raise ValueError(f"{name} was given twice")
                values[name] = read(words)
        except ValueError:
            continue  # perhaps another phrase fits better
        if "place" in values and (exact := pattern.fullmatch(text + " ")):
            values["place"] = next(place(w) for g, w in exact.groupdict().items() if g.startswith("place") and w)
        return tool, {**args, **values}
    return None


def understand(text: str) -> list[tuple[str, dict]] | None:
    """The tools to run, or None if any part is not a simple request."""
    whole = tidy(text)
    if found := command(whole):
        return [found]
    parts = [tidy(p) for p in re.split(r"(?<=[.!?])\s+|,?\s+and(?: then)?\s+|,?\s+then\s+", text.strip())]
    parts = list(dict.fromkeys(p for p in parts if p))  # Whisper sometimes repeats itself
    calls = [command(p) for p in parts]
    return calls if calls and None not in calls else None


class LocalFirst:
    """Handles simple requests itself, and passes the others on."""

    def __init__(self, tools, other):
        self.tools = tools
        self.other = other
        self.last = None  # the last request, if it was handled here
        # For "what did you hear?" and "say that again". Only kept in memory.
        self.heard = self.handled_by = self.answer = ""

    def __call__(self, text: str) -> str:
        calls = understand(text) or self.follow_up(text)
        if calls and all(name == "recall" for name, _ in calls):
            # Not a request in itself, so that asking twice gives the same answer.
            self.answer = " ".join(self.recall(**args) for _, args in calls)
            print("Local: recall", flush=True)
            return self.answer
        self.heard, self.handled_by = text, "I handled it myself."
        self.answer = "I couldn't get a reply."  # unless there is one
        try:
            self.answer = self.handle(text, calls)
        except SpokenError as error:
            self.answer = str(error)
            raise
        return self.answer

    def recall(self, what: str) -> str:
        if not self.heard:
            return "I haven't heard a request since I started."
        if what == "answer":
            return self.answer
        end = "" if self.heard[-1] in ".?!" else "."
        return speakable(f"I heard: {self.heard}{end} {self.handled_by}")

    def handle(self, text: str, calls: list | None) -> str:
        said = []
        for name, args in calls or []:
            try:
                said.append(args["text"] if name == "say" else self.recall(**args) if name == "recall"
                            else self.tools.call(name, args))
            except Exception as error:
                print(f"Local: {name}({json.dumps(args)}) failed: {error}", file=sys.stderr, flush=True)
                if not said:
                    break  # nothing was done yet, so let the other try
                said.append(f"{error}.")
            print(f"Local: {name}({json.dumps(args)}) -> {json.dumps(said[-1])}", flush=True)
        if said:
            self.last = calls
            return speakable(" ".join(said))
        self.last = None
        self.handled_by = "I sent it to Google."
        return self.other(text)

    def follow_up(self, text: str) -> list | None:
        """Such as "and tomorrow?", which the other could not know the start of."""
        if not self.last:
            return None
        text = tidy(text)
        if re.fullmatch(r"(?:do (?:it|that) )?(?:again|once more)", text):
            return self.last
        name, args = self.last[-1]
        m = re.fullmatch(rf"(?:and |what about |how about )*(?:(?P<when>{WHEN})|in (?P<place>{PLACE}))", text)
        if name != "get_weather" or not m:
            return None
        try:
            return [(name, {**args, **({"when": day(m["when"])} if m["when"] else {"place": place(m["place"])})})]
        except ValueError:
            return None
