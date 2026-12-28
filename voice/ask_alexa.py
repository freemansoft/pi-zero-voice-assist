# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Requests that start by addressing Alexa: "Ask Alexa to turn off the kitchen lights."

If Alexa is set up, these go to Amazon whatever the destination is, and before the Pi tries to
handle them itself. alexa.py does the asking. All other requests go on as if this wasn't here.
When it is unclear whether a request is for Alexa, it isn't sent to her.

Most people can't set Alexa up, and she needs a Pi with 1 GB of memory or more. Without either,
"ask Alexa" gets a short reply from the Pi, and goes nowhere.
"""
import re
import sys
from pathlib import Path

import memory
import speech
import whoami
from about import setup
from assistant import SpokenError
from commands import WORDS
from local import LocalFirst, dismissed, i_heard, means_the_pi, understand
from phrases import PHRASES
from spoken import Spoken

SETTINGS = Path.home() / ".config" / "voice" / "alexa.json"  # as in alexa.py, which isn't loaded without it
NOT_SET_UP = "Alexa isn't set up on this device."
TOO_SMALL = "Alexa needs a Pi with more memory."  # said even if she was set up
NOT_AVAILABLE = "Alexa isn't available right now."  # she is set up, but something is missing or broken
NOTHING_ASKED = "What should I ask Alexa?"  # a question, so the loop listens for what to ask

SERVICES = f"{WORDS['wikipedia']}|{WORDS['service']}".replace("~", "")
WAKING = PHRASES["alexa"].spelling
NAME = rf"(?:{WAKING}|a\W?lexa)\b(?!['’]s\b)"  # "Alexa's birthday" is not said to Alexa
POLITELY = (r"(?:(?:do(?=\W+ask\b)|please|okay|ok|so|now|well|just|hey|hi|oh|um|uh|er|hmm|yes|no|actually|and|then|go|let's|can you|could you|will you"
            r"|would you|i want you to|i'd like you to)\b\W*)*")
# Whisper wrote "Ask a lecture what time it is", "Ask a like, so what time it is" and "an Alexa to tell
# a joke" on a Pi. None makes sense, so they are for her too.
ASK = re.compile(rf"^\W*{POLITELY}(?:(?:ask(?:ed|s)?|ax|tell)\W+{NAME}|ask(?:ed|s)? a (?:lecture|like\W+so)\b"
                 rf"|an {NAME}(?=,? to (?!do\b)))\W*(?P<rest>.*)$", re.IGNORECASE)
# After the name there is a pause, or the start of a command or question. "Alexa can hear me" is about her.
COMMAND = (r"(?:(?:turn|switch|set|play|stop|pause|resume|skip|volume|tell|add|remind|open|start|cancel|give|make|dim|lock|unlock|call|show"
           r"|find|read|put|good (?:morning|night)|what|what['’]s|who|who['’]s|when|where|why|how)\b"
           r"|(?:is|are|was|will|can|could|do|does|did) (?:it|there|you|i|we)\b)")
CALL = re.compile(rf"^\W*{POLITELY}{NAME}(?:\s*[,.!?:;…—]+(?:\s+|$)|\s+-+\s+|\s+(?={COMMAND})|$)"
                  r"(?!(?:and |or )?(?:siri|google|cortana)\b)(?P<rest>.*)$", re.IGNORECASE)
# Words for something else, at the start or after the part for Alexa.
ELSEWHERE = re.compile(rf"(?:^\W*|[.,;!?]\s+|\b(?:and|then|also)\s+){POLITELY}"
                       rf"(?:(?:ask|tell|search|check|look (?:on|in))\W+(?:{SERVICES}|discord|{whoami.PATTERN})"
                       rf"|(?:hey|hi|okay|ok) (?:{whoami.PATTERN}))\b", re.IGNORECASE)

SUBJECT = r"(?:it|there|i|you|we|they|he|she|this|that|(?:the|my|our|a|an|any) .+?)"
VERB = r"(?:is|are|was|were|will|can|could|should|would)"
QUESTION = re.compile(rf"(?P<word>what(?: time| day| date)?|who|where|when|why|how(?: \w+)?) "
                      rf"(?P<subject>{SUBJECT}) (?P<verb>{VERB})\b(?P<rest>.*)", re.IGNORECASE)
WHETHER = re.compile(rf"(?:if|whether) (?P<subject>{SUBJECT}) (?P<verb>{VERB})\b(?P<rest>.*)", re.IGNORECASE)
WHETHER_I = re.compile(r"(?:if|whether) (?=(?:i|you|we|they) (?:have|need|know|like|want)\b)", re.IGNORECASE)
# The start of what is asked, and what it becomes.
STARTS = [(r"(?:to|too)\b(?!\Wdos?\W*(?:lists?\b|$))\W*(?:please\b\W*)?", ""),  # but not "to-do list"
          (r"that\s+(?=(?:i|we|it|the|my)\b)", ""), (r"for\s+", "give me "), (r"about\s+", "tell me about ")]
SHORT_FORMS = [(r"\b(it|there)['’]s\b", r"\1 is"), (r"\b(it|there)['’]ll\b", r"\1 will")]


def without_names(text: str) -> str:
    """The text without what the Pi is called, if it starts with that."""
    # With the button, people may still say a wake phrase. If that is "Alexa", it means the Pi.
    for phrase in PHRASES.values():
        if means_the_pi(phrase):
            text = phrase.remove_from(text)
    return re.sub(rf"^\W*(?:(?:hey |hi )?(?:{whoami.PATTERN})\b\W*)?", "", text, flags=re.IGNORECASE)


def request_for_alexa(text: str) -> str | None:
    """What to say to Alexa, "" if there is nothing after the name, or None if it isn't for Alexa."""
    text = without_names(text)
    asked, called = ASK.match(text), CALL.match(text)
    if not (asked or called) or ELSEWHERE.search(text):  # the part for something else is not for Amazon
        return None
    return direct(asked["rest"]) if asked else called["rest"]


def without_wake_phrase(text: str) -> str:
    """The text without the phrase that wakes the Pi, if it starts with that."""
    return next((p.remove_from(text) for p in PHRASES.values() if p.words == setup.wake_phrase), text)


def direct(words: str) -> str:
    """Turn what follows "ask Alexa" into what would be said to her: "what the time is" to "what is the time".

    Only common forms are turned round. Alexa can make sense of most of the others.
    """
    words = re.sub(r"^(?:(?:please|for me)\b\W*)+", "", words, flags=re.IGNORECASE)
    for start, instead in STARTS:
        changed, count = re.subn(f"^{start}", instead, words, flags=re.IGNORECASE)
        if count:
            return changed
    spelled_out = words
    for short, full in SHORT_FORMS:
        spelled_out = re.sub(short, full, spelled_out, flags=re.IGNORECASE)
    if found := QUESTION.fullmatch(spelled_out):
        return f"{found['word']} {found['verb']} {found['subject']}{ending(found['rest'])}"
    if found := WHETHER.fullmatch(spelled_out):
        return f"{found['verb']} {found['subject']}{ending(found['rest'])}"
    return WHETHER_I.sub("do ", words)


def ending(words: str) -> str:
    """The end of a question, so that the Pi's voice asks it as one."""
    return words.rstrip(" .?!") + "?"


def recalled(text: str) -> str | None:
    """Whether the user wants the last "request" or "answer" again, and nothing else."""
    calls = understand(text)
    return calls[-1][1]["what"] if calls and all(name == "recall" for name, _ in calls) else None


class InFront:
    """What comes before other, which is any destination, and remembers the last request if it was for Alexa."""

    def __init__(self, other, handled_by: str):
        self.other = other
        self.handled_by = handled_by  # said after "What did you hear?"
        self.heard = self.answer = ""  # as in LocalFirst, but heard is empty if the last request was passed on

    def pass_on(self, text: str) -> str:
        if self.heard and (what := recalled(text)):
            return self.recall(what)
        if not dismissed(text):  # which leaves the request before as the last one
            self.heard = ""
        return self.other(text)

    def remember(self, text: str, answer: str) -> None:
        if isinstance(self.other, LocalFirst):
            self.other.forget()  # so that "do it again" isn't taken for the request before
        self.heard, self.answer = text, answer

    def recall(self, what: str) -> str:
        print("Alexa: recall", flush=True)
        if what == "request":
            self.answer = i_heard(self.heard, self.handled_by)
        return self.answer or "Alexa had nothing to say."

    @staticmethod
    def dismiss() -> str:
        print("Alexa: dismissed", flush=True)
        return ""


class WithoutAlexa(InFront):
    """Says why Alexa can't be asked, if the user tries to. The name alone may be meant for the Pi.

    She can be set up at any time, so this looks for her again when she is wanted. Once found is set, that takes over.
    """

    def __init__(self, other, handled_by: str, light=None):
        super().__init__(other, handled_by)
        self.light = light
        self.found = None  # an AlexaFirst

    def __call__(self, text: str) -> str:
        if self.found:
            return self.found(text)
        if not ASK.match(without_names(text)):
            return self.pass_on(text)
        if dismissed(text):
            return self.dismiss()
        if self.look_again():
            return self.found(text)
        self.remember(text, self.handled_by)
        return self.answer


    def look_again(self) -> bool:
        """Whether Alexa can be asked now."""
        if self.handled_by == TOO_SMALL:
            return False
        alexa, self.handled_by = load_alexa()
        if alexa:
            print("Alexa has been set up since the start", flush=True)
            self.found = AlexaFirst(alexa, self.light, self.other)
            self.take_answer = self.found.take_answer  # the loop only treats answers differently if there is one
        return bool(alexa)

    def to_check(self):
        """What the self-test runs, or None if Alexa isn't set up here."""
        if self.found or self.look_again():
            return self.found.to_check()

        def fail():
            raise SpokenError(self.handled_by)
        return fail if self.handled_by == NOT_AVAILABLE else None


class AlexaFirst(InFront):
    """Sends Alexa what is meant for her, and passes the rest on."""

    def __init__(self, alexa, light, other):
        super().__init__(other, "I sent it to Alexa.")
        self.alexa = alexa
        self.light = light
        self.wanted = ""  # "answer" if Alexa has just asked something, or "request" if NOTHING_ASKED was said

    def __call__(self, text: str) -> str:
        """Handle a new request, which is never taken for an answer."""
        self.wanted = ""
        request = request_for_alexa(text)
        if request is None:
            return self.pass_on(text)
        if dismissed(request):
            return self.dismiss()
        if not request:
            self.wanted = "request"
            return NOTHING_ASKED
        return self.ask(text, request)

    def take_answer(self, text: str) -> str:
        """Handle what was said straight after a question, from here or from other."""
        wanted, self.wanted = self.wanted, ""
        words = without_wake_phrase(text)
        if not words:
            return ""
        # The wake phrase, or a name, means that it is a new request.
        if not wanted or words != text or ELSEWHERE.search(text) or ASK.match(text):
            return self(words)
        request = request_for_alexa(text)
        if dismissed(request or text):
            return self.dismiss()
        if wanted == "answer" and (what := recalled(text)):
            return self.recall(what, repeat_question=True)
        return self.ask(text, request or text, answering=wanted == "answer")

    def ask(self, text: str, request: str, answering: bool = False) -> str:
        self.remember(text, "I couldn't get a reply.")  # unless there is one
        print(f"Sent to Alexa: {request}", flush=True)
        self.light.waiting()
        try:
            self.answer = self.alexa.ask(request, answering=answering)
        except SpokenError as error:
            self.answer = str(error)
            raise
        finally:
            self.light.working()
        self.expect_answer()
        return self.answer

    def recall(self, what: str, repeat_question: bool = False) -> str:
        again = super().recall(what)
        if repeat_question:
            self.expect_answer()
        elif isinstance(again, Spoken):
            return Spoken(again, again.audio)  # too late to answer it
        return again

    def to_check(self):
        return self.alexa.reach

    def expect_answer(self) -> None:
        if isinstance(self.answer, Spoken) and self.answer.expects_answer:
            self.wanted = "answer"


def load_alexa() -> tuple:
    """What can ask Alexa, or None, and what to say then."""
    alexa, problem = None, NOT_AVAILABLE
    try:
        if memory.small():
            problem = TOO_SMALL
        elif SETTINGS.exists():
            import h2.connection  # noqa: F401  so that a request needn't wait for it, or fail
            from alexa import load
            alexa = load(speech.recording, cancelled=speech.stopped.is_set)  # if it can't, it says why
        else:
            problem = NOT_SET_UP
    except Exception as error:  # the rest must still work. Other details could hold something private
        why = error if isinstance(error, ImportError) else type(error).__name__
        print(f"Alexa can't be used: {why}", file=sys.stderr, flush=True)
    setup.alexa = alexa is not None
    return alexa, problem


def with_alexa(destination, light):
    """The same destination, with what handles requests for Alexa in front of it."""
    alexa, problem = load_alexa()
    return AlexaFirst(alexa, light, destination) if alexa else WithoutAlexa(destination, problem, light)
