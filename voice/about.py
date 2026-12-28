# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""What the assistant can say about its own setup and speed.

voice_loop.py fills in the values as it starts and as it answers. tools.py fills in Discord.
"""
from dataclasses import dataclass, field

import speech

TOPICS = ["speech_to_text", "voice", "ai_model", "wake_phrase", "timing", "all"]
VOICE_NAMES = {"slt": "S L T", "clb": "C L B", "bdl": "B D L"}  # so that they are spelled out


@dataclass
class Request:
    """How long each part of a request took, in seconds."""
    recorded: float = 0
    window: float = 0
    whisper: float = 0  # or Moonshine or Parakeet; only the wait after the recording, if it started early
    reply: float = 0
    speech: float = 0


@dataclass
class Setup:
    engine: str = "Whisper"  # or Moonshine or Parakeet
    whisper: str = ""  # the name of its model, such as base
    whisper_mb: int = 0
    windows: list = field(default_factory=list)  # (longest recording, window) in seconds
    wake_phrase: str = ""  # empty if only the button is used
    service: str = "Google"  # what is asked when the Pi can't answer, or "" for nothing
    models: str = ""  # its models, in words
    alexa: bool = False  # whether requests can be sent to Alexa too
    discord: str = ""  # what it is set up for, in words, or "" for nothing
    current: Request = field(default_factory=Request)
    last: Request | None = None  # the last one that was answered aloud

    def finished(self, speech_after: float) -> None:
        self.current.speech = speech_after
        self.last, self.current = self.current, Request()

    def describe(self, about: str) -> str:
        topics = {"speech_to_text": self.speech_to_text, "voice": self.voice, "ai_model": self.ai_model,
                  "wake_phrase": self.waking, "timing": self.timing, "all": self.everything}
        if about not in topics:
            raise ValueError(f"about must be one of {', '.join(TOPICS)}")
        return topics[about]()

    def speech_to_text(self) -> str:
        if not self.whisper:
            return "I am not turning speech into text, because this request was typed."
        *shorter, (longest, full) = self.windows
        sizes = "".join(f"{window:.1f} seconds for recordings up to {limit:.0f}, " for limit, window in shorter)
        window = (f"Its window is {sizes}{'and ' if sizes else ''}{full:.1f} seconds{' for longer ones' if sizes else ''}."
                  if full else "It has no fixed window.")
        return (f"I turn speech into text with {self.engine}'s {self.whisper} English model, which is {self.whisper_mb} "
                f"megabytes. {window} A request can last {longest:.0f} seconds.")

    def voice(self) -> str:
        if speech.piper:
            return f"I am speaking with Piper, using the voice {speech.PIPER_VOICE.stem.split('-')[1].title()}."
        name = speech.RHVOICE_VOICE if speech.rhvoice else "slt"
        return f"I am speaking with {'R H Voice' if speech.rhvoice else 'Flite'}, using the voice {VOICE_NAMES.get(name, name)}."

    def ai_model(self) -> str:
        alexa = " I only ask Alexa if you tell me to." if self.alexa else ""
        if not self.service:
            return f"I answer simple requests myself, and don't ask an A I service for the rest.{alexa}"
        return f"I answer simple requests myself. For the rest I ask {self.models}.{alexa}"

    def waking(self) -> str:
        if not self.wake_phrase:
            return "I only listen when you press the button."
        return f"Say {self.wake_phrase}, or press the button."

    def timing(self) -> str:
        r = self.last
        if not r:
            return "I have no timings yet. Ask me again after another request."
        total = r.whisper + r.reply + r.speech
        window = f", in a window of {r.window:.1f}" if r.window else ""
        return (f"Your last request took {total:.1f} seconds. The recording was {r.recorded:.1f} seconds long"
                f"{window}. Waiting for the text took {r.whisper:.1f}, "
                f"finding the answer {r.reply:.1f}, and starting to speak {r.speech:.1f}.")

    def connections(self) -> str:
        """What is set up besides the AI service. It doesn't check that each one answers."""
        others = [self.discord, "Alexa" if self.alexa else "", "Wikipedia"]
        return f"I'm also set up with {', '.join(filter(None, others))}, and Open Meteo for the weather."

    def everything(self) -> str:
        """A summary, because all the details would take half a minute to say."""
        engine = "Piper" if speech.piper else "R H Voice" if speech.rhvoice else "Flite"
        hearing = f"hear you with {self.engine}'s {self.whisper} model, " if self.whisper else ""
        helper = f"ask {self.service} when I need help" if self.service else "work without an A I service"
        return (f"I {hearing}speak with {engine}, and {helper}. {self.connections()} "
                f"For more, ask about my {self.engine} model, voice, AI model, wake word or timing.")


setup = Setup()
