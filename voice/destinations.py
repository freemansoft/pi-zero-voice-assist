# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Where transcribed text goes, and where the reply comes from.

DESTINATIONS maps a name to a function that is given the Tools and returns the
destination: a function that takes the user's text and returns the text to speak.
Choose one with voice_loop.py --destination NAME.

A destination can raise SpokenError to have a message read out to the user.
"""
from about import setup
from gemini import Gemini, read_key
from local import LocalFirst


def make_gemini(tools):
    """Simple requests are handled on the Pi, and the rest go to Gemini, if there is a key."""
    try:
        read_key()
    except OSError as error:
        print(f"No Gemini key, so only handling simple requests: {error}", flush=True)
        return make_local(tools, "I can't do that without a Gemini key.")
    return LocalFirst(tools, Gemini(tools))


def make_local(tools, cannot="I can't do that by myself, and asking Google is turned off."):
    """Simple requests only. Nothing goes to Google. cannot is the answer to the others."""
    setup.uses_google = False
    return LocalFirst(tools, None, cannot)


def make_echo(_tools):
    """Repeat the user's words. Useful for testing without a network."""
    return lambda text: f"You said: {text}"


DESTINATIONS = {"gemini": make_gemini, "gemini-only": Gemini, "local": make_local, "echo": make_echo}
