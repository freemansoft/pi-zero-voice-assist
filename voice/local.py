# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Simple requests, handled on the Pi without asking an AI service.

The requests are listed in commands.py, which is the place to add more. A request has
to match one completely, or be made of several that do. Anything else, such as "turn
the light on and tell me a joke", goes to the AI service.
"""
import json
import re
import sys
import time

from about import setup
from commands import COMMANDS, GOES_TO_GOOGLE, STAYS_HERE, WORDS
import whoami
from phrases import PHRASES, Phrase
from assistant import SpokenError, speakable
from tools import THIS_DEVICE
from weather import WEEKDAYS
from wikipedia import WhichOne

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
NOT_A_NAME = re.compile(r"^(?:the|my|our|his|her|their|a)\b"
                        r"|\b(?:yesterday|last|ago|discord|i|he|she|they|we|people|about|with|on|in|at|to do)\b")
NOT_A_TOPIC = re.compile(r"^(?:how|what|whats|who|whose|when|where|why|which|whether|if|is|are|do|does|my|your|our|some|any|to|at)\b"
                         r"|^(?:information|info|facts|details|i|me|myself|you|yourself|he|him|she|her|we|us|they|them)$|\b(?:weather|forecast|news|today|tonight|tomorrow|yesterday|now|current|latest|price|score|phone number|address"
                         r"|something|things|stuff|a topic|up)\b", re.IGNORECASE)
# "Mars and turn the light on", but not "salt and pepper" or "show and tell".
ANOTHER_REQUEST = re.compile(r"(?:[.,;!?]|\b(?:and|then|also))\s+(?:(?:and|then|also|please|can you|could you)\s+)*"
                             r"(?:tell|turn|switch|set|put|add|give|say|read|play|flash|blink|pulse|make|take|post|send|remind|cancel"
                             r"|stop|start|what|whats|who|when|where|why|how|explain|show|find|look|search|check|compare|ask)\s+\w", re.IGNORECASE)
# "Milk and ask Alexa to turn off the fan". Only looked for if she is set up.
ALSO_ALEXA = re.compile(rf"(?:[.,;!?]|\b(?:and|then|also))\s+(?:(?:and|then|also|please)\s+)*"
                        rf"(?:(?:ask|tell)\s+(?:{PHRASES['alexa'].spelling})\b|(?:{PHRASES['alexa'].spelling}),)", re.IGNORECASE)
GOES_TO_ALEXA = "If you say ask Alexa, the rest goes to Amazon, in my voice."  # if she is set up
NOT_A_LABEL = {"a", "an", "the", "new", "another", "my", "no", "cancel", "stop", "pause", "reset", "delete", "clear",
               "check", "list", "restart", "end"}


# For {text} and {task}, where numbers can still be words.
NUMBER = r"(?:\d+|" + "|".join(sorted((n.replace(" ", "[ -]") for n in NUMBERS), key=len, reverse=True)) + ")"
SPOKEN_AMOUNT = AMOUNT.replace(r"\d+", NUMBER).replace(") (?:second", ")[ -](?:second")
MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
DAY_PART = "morning|afternoon|evening|night"
DATE = (rf"(?:(?:on|by|this|next|every) )*(?:(?:today|tomorrow|{'|'.join(WEEKDAYS)})(?: (?:{DAY_PART}))?|tonight"
        rf"|(?:in )?(?:{MONTHS})(?: \d+(?:st|nd|rd|th)?)?(?:,? \d{{4}})?|the \d+(?:st|nd|rd|th)(?: of (?:{MONTHS}))?)"
        rf"|(?:this|next|every) (?:{DAY_PART}|day|week|weekend|month|year)"
        rf"|in (?:an?|{NUMBER}) (?:day|week|month|year)s?")
# Any other sign of a time, which a model can make sense of.
HAS_TIME = re.compile(rf"\b(?:{DATE}|at (?:{NUMBER}|noon|midnight)|noon|midnight|o'clock|{NUMBER} ?[ap]\.?m|later|soon"
                      rf"|daily|weekly|monthly|yearly|when|before|after|until|(?:in|for|every) {SPOKEN_AMOUNT})\b", re.IGNORECASE)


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


def sender(words: str) -> str:
    """The name of a device or person, for the posts "from sparky 2"."""
    if words not in THIS_DEVICE and any(p.search(words) for p in (NOT_A_NAME, NOT_A_PLACE, HAS_TIME)):
        raise ValueError(f"{words} is not a name")
    return words


def label(words: str) -> str:
    if words in NOT_A_LABEL:
        raise ValueError(f"{words} is not a label")
    return words


def item(words: str) -> str:
    if re.fullmatch(r"(?:of |do |about )?(?:an? )?(?:it|this|that|item|items|something|note|message|(?:to do|todo)(?: list)?|list|to|down)"
                    r"|(?:that )?say(?:s|ing)|(?:list )?(?:(?:to|on|in) )?discord", words, re.IGNORECASE):
        raise ValueError(f"{words} does not say what")
    if setup.alexa and ALSO_ALEXA.search(words):
        raise ValueError(f"{words} is partly for Alexa")
    return words.strip(" ,;:")


def task(words: str) -> str:
    if HAS_TIME.search(words):
        raise ValueError(f"{words} holds a time")
    return item(words)


def topic(words: str) -> str:
    """The name of something, to look up. Questions and live facts are for the AI service."""
    if NOT_A_TOPIC.search(words) or ANOTHER_REQUEST.search(words):
        raise ValueError(f"{words} is not a topic")
    return item(words)


def after(words: str) -> int:
    return seconds(NUMBER_WORDS.sub(lambda m: str(NUMBERS[m[1]]), words.lower().replace("-", " ")))


# What a {slot} in commands.py matches, the argument it becomes, and how it is read.
SLOTS = {
    "percent": (r"\d+(?: percent)?", "percent", lambda words: int(words.split()[0])),
    "times": (r"\d+ times?|once|twice", "times", flash_count),
    "count": (r"\d+", "count", int),
    "duration": (rf"{AMOUNT}(?:(?: and)? {AMOUNT})*", "seconds", seconds),
    "label": (r"[a-z]+", "label", label),
    "when": (WHEN, "when", day),
    "place": (PLACE, "place", place),
    "sender": (r"[a-z][a-z0-9' ]{0,40}?", "sender", sender),
    "text": (r"\S.*?", "text", item),
    "task": (r"\S.*?", "text", task),
    "topic": (r"\S.*?", "topic", topic),
    "after": (rf"{SPOKEN_AMOUNT}(?:(?: and)? {SPOKEN_AMOUNT})*", "seconds", after),
    "date": (DATE, "when", str),
}


def tidy(text: str) -> str:
    """Lower case, without the politeness, and with common short forms written out."""
    text = text.lower().replace("’", "'").replace("%", " percent").replace("-", " ")
    return without_politeness(re.sub(r"\b(what|how|it|that)'s\b", r"\1 is", text))


def tidy_words(text: str) -> str:
    """Like tidy(), but for {text}, which keeps the words as they were said."""
    return without_politeness(re.sub(r"\b(to|two)-(?=do)", r"\1 ", text.replace("’", "'"), flags=re.IGNORECASE))


def means_the_pi(phrase: Phrase) -> bool:
    """Whether the phrase is for the Pi. "Alexa" isn't if she is set up, unless it wakes the Pi."""
    return phrase is not PHRASES["alexa"] or not setup.alexa or setup.wake_phrase == phrase.words


def without_politeness(text: str) -> str:
    # With the button, people may still say a wake phrase.
    for phrase in PHRASES.values():
        if means_the_pi(phrase):
            text = phrase.remove_from(text)
    text = re.sub(rf"^\W*(?:(?:hey |hi |he )?(?:{whoami.PATTERN})\b\W*)?", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^(?:please|okay|ok|so|now)\b\W*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^do\W+(?=ask\b)", "", text, flags=re.IGNORECASE)  # heard on a Pi, just after "Okay Nabu"
    text = re.sub(r"^(?:can|could|would|will) you\b\W*(?:please\b\W*)?", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^tell me (?=what|how)", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\W*\b(?:please|for me|thanks|thank you)\W*$", "", text, flags=re.IGNORECASE)
    return " ".join(text.strip(" .,!?").split())


def compile_phrase(phrase: str) -> re.Pattern:
    """Turn a phrase from commands.py into a pattern for words that each end in a space."""
    while (expanded := re.sub(r"\{(\w+)\}", lambda m: WORDS.get(m[1], m[0]), phrase)) != phrase:
        phrase = expanded
    # The words before {text} and the like can have a comma or full stop after them: "Take a note. ..."
    free = any(slot in phrase for slot in ("{text}", "{task}", "{topic}"))
    space = "[,.:;]* " if free else " "
    phrase = phrase.replace("~", "")  # that only matters to the docs
    count = 0
    result = ""
    for token in re.findall(r"\{\w+\}|[\[\]()|]|[^\s\[\]()|{}]+", phrase):
        if token == "{name}":
            result += f"(?:{whoami.PATTERN}){space}"
        elif token[0] == "{":
            count += 1  # a slot can be used twice, but a group name cannot
            result += f"(?P<{token[1:-1]}_{count}>{SLOTS[token[1:-1]][0]}){space}"
        else:
            result += {"[": "(?:", "]": ")?", "(": "(?:", ")": ")", "|": "|"}.get(token) or re.escape(token) + space
    return re.compile(result, re.IGNORECASE if free else 0)


PATTERNS = [(tool, args, compile_phrase(phrase)) for tool, args, phrases in COMMANDS for phrase in phrases]


def command(request: str) -> tuple[str, dict] | None:
    """The tool and arguments for one request."""
    text, words = tidy(request), tidy_words(request)
    # Places keep their commas and full stops: "portland, maine". So do numbers: "1.5"
    # is not 15, and matches nothing here.
    plain = NUMBER_WORDS.sub(lambda m: str(NUMBERS[m[1]]), re.sub(r"(?<!\d)[.,]|[.,](?!\d)|[!?]", "", text))
    for tool, args, pattern in PATTERNS:
        if pattern.flags & re.IGNORECASE:  # it has {text}, {task} or {topic}
            found = pattern.fullmatch(words + " ")
        else:
            found = pattern.fullmatch(plain + " ") or "place" in pattern.pattern and pattern.fullmatch(text + " ")
        if not found:
            continue
        values = {}
        try:
            for group, value in found.groupdict().items():
                if value is None:
                    continue
                _, name, read = SLOTS[group.rsplit("_", 1)[0]]
                if name in values:
                    raise ValueError(f"{name} was given twice")
                values[name] = read(value)
        except ValueError:
            continue  # perhaps another phrase fits better
        if "place" in values and (exact := pattern.fullmatch(text + " ")):
            values["place"] = next(place(w) for g, w in exact.groupdict().items() if g.startswith("place") and w)
        return tool, {**args, **values}
    return None


# Nothing but ways to stop, perhaps repeated: "Stop. Stop." A model would take that to mean the timers.
ONLY_DISMISSED = re.compile("(?:(?:and |then )*(?:" + "|".join(
    pattern.pattern for tool, _, pattern in PATTERNS if tool == "dismiss") + "))+")
DISMISSED = re.compile(r"[,.;!?…—-]\s*" + compile_phrase("[oh|no|wait] [actually] {dismiss}").pattern + "$")


def dismissed(text: str) -> bool:
    """Whether the user has thought better of it, perhaps halfway: "Set a timer, never mind."

    There has to be a pause, so that "Who sang Nevermind?" is still a question.
    """
    if DISMISSED.search(" ".join(text.lower().rstrip(" .,!?…—-").split()) + " "):
        return True
    return ONLY_DISMISSED.fullmatch(" ".join(re.findall(r"[a-z']+", tidy(text))) + " ") is not None


ASKING = {"look_up_topic", "set_reminder"}  # tools whose reply can be a question. Never one that reads out Discord posts.
ANSWER_WITHIN_S = 60  # after that, a request is not taken for an answer
NO = re.compile(r"(?:no|nope|neither|none)(?: (?:of (?:them|those|these)|one|thanks|thank you))?")


def understand(text: str) -> list[tuple[str, dict]] | None:
    """The tools to run, or None if any part is not a simple request."""
    if found := command(text):
        return [found]
    parts = [p for p in re.split(r"(?<=[.!?])\s+|,?\s+and(?: then)?\s+|,?\s+then\s+", text.strip())]
    parts = list({tidy(p): p for p in parts if tidy(p)}.values())  # Whisper sometimes repeats itself
    calls = [command(p) for p in parts]
    return calls if calls and None not in calls else None


def i_heard(text: str, handled_by: str) -> str:
    """The answer to "what did you hear?"."""
    end = "" if text[-1] in ".?!" else "."
    return speakable(f"I heard: {text}{end} {handled_by}")


class LocalFirst:
    """Handles simple requests itself, and passes the others on.

    If other is None, nothing is passed on, and cannot is the answer instead.
    """

    def __init__(self, tools, other, cannot: str = ""):
        self.tools = tools
        self.other = other
        self.cannot = cannot
        self.last = None  # the last request, if it was handled here
        self.asked = None  # what the user was asked by a tool in it, and when
        # For "what did you hear?" and "say that again". Only kept in memory.
        self.heard = self.handled_by = self.answer = ""

    def __call__(self, text: str) -> str:
        asked = self.question()
        if dismissed(text) or asked and NO.fullmatch(tidy(text)):
            self.asked = None
            print("Local: dismissed", flush=True)
            return ""  # so nothing is said, and the request before is still the last one
        calls = understand(text) or self.follow_up(text)
        if calls:
            calls = [call for call in calls if call[0] != "dismiss"]  # "Never mind. Turn the light on."
        if calls and all(name == "recall" for name, _ in calls):
            # Not a request in itself, so that asking twice gives the same answer.
            self.answer = " ".join(self.recall(**args) for _, args in calls)
            print("Local: recall", flush=True)
            return self.answer
        self.heard, self.handled_by = text, "I handled it myself."
        self.answer = "I couldn't get a reply."  # unless there is one
        try:
            # The other doesn't know what was asked here, so an answer would mean nothing to it.
            self.answer = self.handle(text if calls or not asked else f'{text} (You had just asked me: "{asked}")', calls)
        except SpokenError as error:
            self.answer = str(error)
            raise
        return self.answer

    def recall(self, what: str) -> str:
        if not self.heard:
            return "I haven't heard a request since I started."
        if what == "answer":
            return self.answer
        return i_heard(self.heard, self.handled_by)

    def forget(self) -> None:
        """The last request was handled elsewhere, so nothing said next follows on from one here."""
        self.last = self.asked = None

    def handle(self, text: str, calls: list | None) -> str:
        said = []
        self.asked = None
        for name, args in calls or []:
            try:
                said.append(self.summary(args["text"]) if name == "say" else self.recall(**args) if name == "recall"
                            else self.tools.call(name, args))
            except Exception as error:
                print(f"Local: {name}({json.dumps(args)}) failed: {error}", file=sys.stderr, flush=True)
                if not said and self.other:
                    break  # nothing was done yet, so let the other try
                # Only a ValueError has words for the user.
                said.append(f"{error}." if isinstance(error, ValueError) else "Sorry, that didn't work.")
            print(f"Local: {name}({json.dumps(args)}) -> {json.dumps(said[-1])}", flush=True)
        if said:
            self.last = calls
            if calls[-1][0] in ASKING and said[-1].endswith("?"):
                self.asked = said[-1], time.monotonic()
            return speakable(" ".join(said))
        self.last = None
        if not self.other:
            self.handled_by = "I couldn't handle it myself."
            return self.cannot
        self.handled_by = f"I sent it to {setup.service}."
        return self.other(text)

    def summary(self, text: str) -> str:
        rest = GOES_TO_GOOGLE.replace("Google", setup.service) if self.other else STAYS_HERE
        if setup.alexa:
            rest = f"{GOES_TO_ALEXA} {rest}"
        return text.replace(GOES_TO_GOOGLE, rest)

    def question(self) -> str | None:
        """What the user was just asked here, and hasn't answered yet."""
        return self.asked[0] if self.asked and time.monotonic() - self.asked[1] < ANSWER_WITHIN_S else None

    def follow_up(self, text: str) -> list | None:
        """Such as "and tomorrow?", which the other could not know the start of."""
        if not self.last:
            return None
        text = tidy(text)
        if re.fullmatch(r"(?:do (?:it|that) )?(?:again|once more)", text):
            return self.last
        name, args = self.last[-1]
        asked = self.question()
        if isinstance(asked, WhichOne) and (chosen := asked.chosen(text)):
            return [("look_up_topic", {"brief": True, "topic": chosen})]
        if name == "set_reminder" and args.get("when") and re.fullmatch(r"(?:yes|yeah|yep|sure|do it|add it)(?:\W+(?:do it|add it))?", text):
            return [("post_item", {"kind": "todo", "text": f"{args['text']} ({args['when']})"})]
        m = re.fullmatch(rf"(?:and |what about |how about )*(?:(?P<when>{WHEN})|in (?P<place>{PLACE}))", text)
        if name != "get_weather" or not m:
            return None
        try:
            return [(name, {**args, **({"when": day(m["when"])} if m["when"] else {"place": place(m["place"])})})]
        except ValueError:
            return None
