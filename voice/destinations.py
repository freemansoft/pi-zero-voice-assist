# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Where transcribed text goes, and where the reply comes from.

DESTINATIONS maps a name to a function that is given the Tools and returns the
destination: a function that takes the user's text and returns the text to speak.
Choose one with voice_loop.py --destination NAME.

A destination can raise SpokenError to have a message read out to the user.
"""
from about import setup
from assistant import Assistant
from gemini import Gemini, read_key
from local import LocalFirst
from openai_style import OpenAIStyle, read_settings


def ask(tools, service) -> Assistant:
    setup.service, setup.models = service.name, service.describe()
    tools.service = service  # for the self-test
    return Assistant(tools, service)


def make_gemini(tools):
    """Simple requests are handled on the Pi, and the rest go to Gemini, if there is a key."""
    try:
        read_key()
    except OSError as error:
        print(f"No Gemini key, so only handling simple requests: {error}", flush=True)
        return make_local(tools, "I can't do that without a Gemini key.")
    return LocalFirst(tools, ask(tools, Gemini()))


def make_openai(tools):
    """The same, but the rest go to the service that scripts/setup-openai.sh saved."""
    try:
        service = OpenAIStyle(**read_settings())
    except (OSError, ValueError) as error:
        print(f"No OpenAI-style service, so only handling simple requests: {error}", flush=True)
        return make_local(tools, "I can't do that until you set up an A I service.")
    return LocalFirst(tools, ask(tools, service))


def make_local(tools, cannot="I can't do that by myself, and no A I service is in use."):
    """Simple requests only. Nothing goes to an AI service. cannot is the answer to the others."""
    setup.service = ""
    return LocalFirst(tools, None, cannot)


def without_local(destination):
    """The same, but the AI service gets the simple requests too."""
    if isinstance(destination, LocalFirst):
        if destination.other:
            return destination.other
        print("There is no AI service, so --no-local does nothing.", flush=True)
    return destination


def make_echo(_tools):
    """Repeat the user's words. Useful for testing without a network."""
    return lambda text: f"You said: {text}"


DESTINATIONS = {"gemini": make_gemini, "openai": make_openai, "local": make_local, "echo": make_echo}
