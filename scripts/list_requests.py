#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Write docs/local-requests.md from voice/commands.py. Run it after changing the wordings.

    python3 scripts/list_requests.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "voice"))
from commands import COMMANDS, WORDS  # noqa: E402

PAGE = ROOT / "docs" / "local-requests.md"
TITLES = {
    "set_led": "Button light", "flash_led": "Button light", "pulse_led": "Button light", "wiggle_ears": "Ears", "set_volume": "Volume", "get_volume": "Volume",
    "set_timer": "Timers", "cancel_timers": "Timers", "list_timers": "Timers", "get_date_time": "Time and date",
    "get_device_status": "This device", "get_setup": "Its setup", "run_self_test": "Self-test", "get_weather": "Weather and home", "set_home": "Weather and home",
    "set_reminder": "Reminders", "post_item": "Post to Discord", "read_items": "Read from Discord",
    "recall": "What it heard and said", "dismiss": "Never mind", "say": "What it can do by itself",
    "look_up_topic": "Wikipedia",
}
# What to know about a section, above its table.
NOTES = {
    "Button light": """**The assistant uses this light too.** During each request, it [shows what it is
doing](../README.md). Afterwards, the light goes back to how you left it. A change to the light
shows as soon as the reply starts.
""",
    "Self-test": """This [contacts each service](self-test.md), but posts nothing and asks nothing.
""",
    "Ears": """This needs [two servos](hardware-tools.md#moving-ears), and a Pi with 1 GB of memory or more.
""",
}
# What a {slot} stands for, and one that suits the examples.
SLOTS = {
    "percent": ("A number, with or without \"percent\"", "50 percent"), "times": ("\"Once\", \"twice\" or \"3 times\"", "3 times"),
    "count": ("A number", "3"), "duration": ("A length of time", "10 minutes"), "label": ("One word", "pasta"),
    "when": ("\"Now\", \"today\", \"tomorrow\" or a weekday", "tomorrow"), "place": ("A town", "Paris"),
    "sender": ("A device or person", "Sam"), "text": ("Your own words", "call Sam"),
    "name": ("The Pi's hostname, which is the assistant's name", "kitchen"),
    "topic": ("The name of a person, place or thing", "Ada Lovelace"),
    "task": ("Your own words, with no time in them", "check the oven"), "after": ("A length of time", "20 minutes"),
    "date": ("A day, date or month, such as \"on Friday\"", "on Friday"),
}
# Words that may be left out, but sound better in an example.
KEEP = {"the", "my", "your", "a", "is", "it", "for", "to", "like", "set", "turn", "again"}
# Shared words and phrases whose first choice makes a clumsy example.
BETTER = {"timer": "my timers", "todos": "todos", "{read} (on|in) {list} {by}": "What's on my list"}
NAMES = {"i": "I", "discord": "Discord", "google": "Google", "gemini": "Gemini", "ai": "AI", "whisper": "Whisper", "wikipedia": "Wikipedia"}

INTRO = """# What you can say without an AI service

[Back to the README](../README.md#what-stays-on-the-pi)

The Pi handles these requests itself. **Almost anything else goes to the AI service,** if you use one. It
often understands other wordings. A script makes this page from `voice/commands.py`, so change that instead, then run
`python3 scripts/list_requests.py`.

**[Alexa](alexa.md) is separate from the AI service.** Requests that start with "Ask Alexa" go to Amazon, if you
set that up. If not, the Pi says why it can't ask. They aren't in the tables below.

## How to read it

| In the "Every way" column | Means |
|---|---|
| `(turn / switch)` | Any one of these |
| `[please]` | You can leave it out |
| `{light}` | One of the [shared words](#shared-words) |
| `<place>` | A [value that you choose](#values) |

These work everywhere, so the tables leave them out:

- **The Pi ignores** a wake phrase, "please", "can you", "thanks" and similar words.
- **"What's"** is the same as "what is", and **"ten"** is the same as "10".
- **Two requests** can go together: "Turn the light on and set the volume to 50".

After some answers, a short follow-up works too:

| After | Say |
|---|---|
| The weather | "And tomorrow?" or "What about in Paris?" |
| Any request on this page | "Again", "Do it again" or "Once more" |
| A reminder with a date | "Yes" or "Add it", to put it on your list. "No" ends it |
| Several Wikipedia articles | Which one, such as "The planet" or "The first one" |

If the assistant [asked you something](../README.md#when-it-asks-you-something), you don't need the wake
phrase first.
"""


def parse(phrase: str):
    """A phrase as nested lists: ("all", [...]), ("any", [...]), ("maybe", item) or a word."""
    tokens = re.findall(r"\{\w+\}|[\[\]()|]|[^\s\[\]()|{}]+", phrase)

    def options(end):
        found = [[]]
        while tokens and tokens[0] != end:
            token = tokens.pop(0)
            if token == "|":
                found.append([])
            elif token in "[(":
                inner = options("]" if token == "[" else ")")
                tokens.pop(0)
                found[-1].append(("maybe", inner) if token == "[" else inner)
            else:
                found[-1].append(token)
        return ("any", [("all", parts) for parts in found])
    return options(None)


def to_say(phrase: str) -> str:
    """The phrase without the mishearings, which have a ~. They work, but nobody should have to say them."""
    kept, depth, skipping = "", 0, None
    for letter in phrase:
        depth += (letter in "([") - (letter in ")]")
        if skipping is None and letter == "~":
            skipping = depth
            kept = kept.removesuffix("|")
        elif skipping is not None and (depth < skipping or depth == skipping and letter == "|"):
            skipping = None
        if skipping is None:
            kept += letter
    return kept


# Shared words with only one way to say them, which the page writes out.
SINGLE = {name: only[1] for name, words in WORDS.items() if (only := re.fullmatch(r"\((\w+)\)", to_say(words)))}


def example(node) -> str:
    """One natural way of saying a phrase."""
    if isinstance(node, str):
        name = node.strip("{}")
        if name == node:
            return node
        return SLOTS[name][1] if name in SLOTS else BETTER.get(name) or example(parse(to_say(WORDS[name])))
    kind, inside = node
    if kind == "all":
        return " ".join(filter(None, map(example, inside)))
    if kind == "any":
        return example(inside[0])
    said = example(inside)
    return said if said in KEEP or said.startswith("what is") else ""


def sentence(phrase: str) -> str:
    phrase = phrase.removeprefix("~")
    said = BETTER.get(phrase) or example(parse(to_say(phrase)))
    said = " ".join(NAMES.get(word, word) for word in said.replace("a 10 minutes", "a 10 minute").split())
    asks = re.match(r"(what|who|how|will|can|do|did|any)\b", said, re.IGNORECASE)
    return f"{said[0].upper()}{said[1:]}{'?' if asks else ''}"


def pattern(phrase: str) -> str:
    phrase = re.sub(r"\{(\w+)\}", lambda m: f"<{m[1]}>" if m[1] in SLOTS else SINGLE.get(m[1], m[0]), to_say(phrase))
    return f"`{phrase.replace('|', ' / ')}`"


def page() -> str:
    sections = {}
    for tool, _, phrases in COMMANDS:
        sections.setdefault(TITLES[tool], []).extend(phrases)
    lines = [INTRO]
    for title, phrases in sections.items():
        lines += [f"## {title}\n", *([NOTES[title]] if title in NOTES else []), "| For example | Every way |", "|---|---|"]
        lines += [f"| {sentence(phrase)} | {pattern(phrase)} |" for phrase in dict.fromkeys(phrases) if to_say(phrase)]
        lines.append("")
    lines += ["## Shared words\n", "| Name | Stands for |", "|---|---|"]
    lines += [f"| `{{{name}}}` | {pattern(words)} |" for name, words in WORDS.items() if name not in SINGLE]
    lines += ["", "## Values\n", "| Name | What you can say | For example |", "|---|---|---|"]
    lines += [f"| `<{name}>` | {what} | {such} |" for name, (what, such) in SLOTS.items()]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    PAGE.write_text(page(), encoding="utf-8")
    print(f"Wrote {PAGE.relative_to(ROOT)}")
