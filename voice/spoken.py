# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""A reply that brings its own sound, so that it needn't be spoken with the Pi's voice."""


class Spoken(str):
    """Words to speak that come with their own sound."""

    audio: bytes  # MP3
    expects_answer: bool  # it was a question, so listen again

    def __new__(cls, text: str, audio: bytes, expects_answer: bool = False):
        spoken = super().__new__(cls, text)
        spoken.audio = audio
        spoken.expects_answer = expects_answer
        return spoken
