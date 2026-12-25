# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The assistant's own name, which is the Pi's hostname."""
import re
import socket

# How a number in a name such as sparky2 can be heard.
NUMBERS = {"one": "1", "two": "2", "to": "2", "too": "2", "do": "2", "three": "3", "four": "4", "for": "4", "five": "5"}


def device_name() -> str:
    """The hostname, which posts to Discord appear under."""
    return socket.gethostname().split(".")[0]


def parts(hostname: str) -> list[str]:
    return re.findall(r"[a-z]+|\d+", hostname.lower())


def spoken(hostname: str) -> str:
    """ "Sparky 2" for sparky2."""
    return " ".join(part.capitalize() for part in parts(hostname)) or "the assistant"


def pattern(hostname: str) -> str:
    """The ways that Whisper could write it, for lower case text. Never matches nothing."""
    heard = ["|".join([part, *(word for word, number in NUMBERS.items() if number == part)]) for part in parts(hostname)]
    return r"[\W_]*".join(f"(?:{words})" for words in heard) or r"the assistant"


SPOKEN = spoken(device_name())
PATTERN = pattern(device_name())
