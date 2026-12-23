# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Where transcribed text goes, and where the reply comes from.

DESTINATIONS maps a name to a function that is given the Tools and returns the
destination: a function that takes the user's text and returns the text to speak.
Choose one with voice_loop.py --destination NAME.

A destination can raise SpokenError to have a message read out to the user.
"""
from gemini import Gemini


def make_echo(_tools):
    """Repeat the user's words. Useful for testing without a network."""
    return lambda text: f"You said: {text}"


DESTINATIONS = {"gemini": Gemini, "echo": make_echo}
