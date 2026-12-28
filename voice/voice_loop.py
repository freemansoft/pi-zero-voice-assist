#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Voice loop for a Pi Zero 2 W with a Google AIY Voice HAT v1.

Say the wake phrase ("Hey Jarvis" unless you choose another) or tap the button, and
then your request. Or hold the button while you speak. The speech is transcribed on
the Pi, sent to a destination, and the reply is spoken.

LED: on = listening or speaking, slow blinks = working, quick blinks = waiting for the AI
service. Otherwise it is as the user asked, or off.
"""
import argparse
import array
import io
import json
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
import wave
from pathlib import Path

import speech
from about import Request, setup
from destinations import DESTINATIONS, without_local
from ask_alexa import with_alexa
from assistant import SpokenError
from listening import BLOCK_S, MAX_RECORD, RATE, Microphone, level, record_after_press, record_answer, record_until_quiet, wait_for_start
from moonshine import Moonshine, size_mb
from phrases import DEFAULT, PHRASES, Phrase
from speech import load_piper, speak
from spoken import Spoken
from ears import Ears
from tools import Light, Tools

BUTTON_PIN = 23
LED_PIN = 25

# Whisper was made for 30 seconds of audio, and takes as long over silence as over
# speech. So its window is cut down, in steps of 0.02 s. One that only just fits the
# recording makes it repeat itself or lose words, so these leave room to spare.
FULL_WINDOW = 512  # 10.24 s; listening.MAX_RECORD keeps within it
STEP_S = 0.02
WINDOWS = ((4.0, 320), (6.0, 384))  # for recordings up to this many seconds

# Sent with every clip. whisper-server ignores its own --no-fallback option, and
# an unclear clip could take over 20 s: up to five retries, each of which can
# repeat words until it hits Whisper's limit. This allows one retry, and
# most_tokens() caps the length.
WHISPER_FIELDS = {"response_format": "json", "temperature_inc": "0.6"}

# Whisper can get stuck on one letter, word or phrase: "W W W W". The same audio does so every time, but
# a little silence before it can be enough to change that.
STUCK = re.compile(r"([a-z])(?: \1)+"  # nothing but one letter
                   r"|(?:.* )?(?:(\w+)(?: \2){6,}|(\w+(?: \w+){1,3})(?: \3){3,})(?: .*)?")
LEAD_IN = bytes(round(0.3 * RATE) * 2)

# The Voice HAT's microphones are very quiet: normal speech averages about
# -51 dB. Recordings are boosted before Whisper sees them. The gain is capped so
# that a silent recording does not become loud noise.
BOOST_TARGET = 16000  # of 32767, for the loudest 0.5% of samples
MAX_BOOST = 40.0

BASE = Path.home() / "voice"
SERVER_BIN = BASE / "bin" / "whisper-server"
# The first is more accurate. The second is quicker and needs about 40 MB less memory,
# but repeats itself with a window shorter than the full one.
WHISPER_MODELS = {"base": "ggml-base.en-q5_1.bin", "tiny": "ggml-tiny.en-q5_1.bin", "small": "ggml-small.en-q5_1.bin"}
SPEECH_TO_TEXT = ["whisper", *(f"whisper-{name}" for name in WHISPER_MODELS), "moonshine"]
VOICES = ["piper", "rhvoice", "flite"]
SERVER_PORT = 8178

# Held from the start of a request to the spoken reply, so that a timer never talks over the
# user or finds the speaker busy.
conversation = threading.Lock()
MAX_ANSWERS = 2  # in a row without the wake phrase or a tap, in case it is hearing a television
HEARD_S = 1.5  # how much of a reminder has to be said for a tap to mean that it was heard


def window(seconds: float, model: str) -> int:
    """The size of Whisper's window for a recording."""
    if model == "tiny":
        return FULL_WINDOW
    return next((steps for longest, steps in WINDOWS if seconds <= longest), FULL_WINDOW)


def most_tokens(seconds: float) -> int:
    """The longest text to allow for a recording, so that getting stuck wastes little time.

    Ten seconds of fast speech is about 50 tokens. This needs the server built by
    scripts/build-whisper.sh; others ignore it.
    """
    return min(80, 10 + round(7 * seconds))


def stuck(text: str) -> bool:
    """Whether Whisper repeated itself, rather than the speaker: "No, no, no" is not enough."""
    return bool(STUCK.fullmatch(" ".join(re.findall(r"[\w']+", text.lower()))))


def choose_model(name: str | None, prefer_small: bool = False) -> str:
    """The model to use: the one asked for, or else base or tiny, whichever is installed.

    prefer_small is for when Piper leaves little memory. The model called small is the biggest and
    slowest, so it is only used if asked for.
    """
    wanted = [name] if name else ["tiny", "base"] if prefer_small else ["base", "tiny"]
    if found := next((n for n in wanted if (BASE / "models" / WHISPER_MODELS[n]).exists()), None):
        return found
    raise RuntimeError(f"Whisper model not found: {name or 'any'}. Run scripts/install-downloads.sh on the Mac.")


def describe_whisper(model: str) -> None:
    """Note the settings, so that the assistant can be asked about them."""
    longest = MAX_RECORD * BLOCK_S
    limits = [] if model == "tiny" else [(seconds, steps * STEP_S) for seconds, steps in WINDOWS]
    setup.whisper = model
    setup.whisper_mb = round((BASE / "models" / WHISPER_MODELS[model]).stat().st_size / 10**6)
    setup.windows = [*limits, (longest, FULL_WINDOW * STEP_S)]


def describe_moonshine() -> None:
    """The same for Moonshine, which has no window."""
    setup.engine, setup.whisper, setup.whisper_mb = "Moonshine", "base", size_mb()
    setup.windows = [(MAX_RECORD * BLOCK_S, 0)]


class Whisper:
    """A whisper-server process that keeps the model loaded."""

    def __init__(self, model: str):
        self.model = model
        self.url = f"http://127.0.0.1:{SERVER_PORT}"
        self.log = tempfile.TemporaryFile()
        self.process = subprocess.Popen(
            [str(SERVER_BIN), "-m", str(BASE / "models" / WHISPER_MODELS[model]), "--host", "127.0.0.1",
             "--port", str(SERVER_PORT), "-t", "4", "-ac", str(FULL_WINDOW),
             "-nt", "-sns", "-bs", "1", "-bo", "1"],
            stdout=self.log, stderr=subprocess.STDOUT)

    def wait_ready(self, timeout: float = 60) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.check_running()
            try:
                with urllib.request.urlopen(f"{self.url}/health", timeout=2):
                    return
            except (urllib.error.URLError, OSError):
                time.sleep(0.25)
        raise RuntimeError("whisper-server did not become ready")

    def check_running(self) -> None:
        if self.process.poll() is not None:
            self.log.seek(0)
            tail = self.log.read().decode(errors="replace")[-800:]
            raise RuntimeError(f"whisper-server stopped:\n{tail}")

    def transcribe(self, wav: bytes) -> str:
        """The text, or "" if Whisper gets stuck twice."""
        text = self.request(wav)
        if not stuck(text):
            return text
        print(f"Whisper got stuck, so trying again: {text.strip()[:40]}", flush=True)
        text = self.request(to_wav(LEAD_IN + wav[44:]))  # 44 bytes of header
        return "" if stuck(text) else text

    def request(self, wav: bytes) -> str:
        self.check_running()
        boundary = uuid.uuid4().hex
        seconds = (len(wav) - 44) / 2 / RATE  # 44 bytes of header
        settings = {**WHISPER_FIELDS, "audio_ctx": window(seconds, self.model),
                    "max_tokens": most_tokens(seconds)}
        fields = "".join(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
            for name, value in settings.items())
        body = (
            f'{fields}--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\n'
            f"Content-Type: audio/wav\r\n\r\n").encode() + wav + f"\r\n--{boundary}--\r\n".encode()
        request = urllib.request.Request(
            f"{self.url}/inference", data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response).get("text", "")

    def stop(self) -> None:
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()


def clean_transcript(text: str) -> str:
    """Drop sound labels such as [BLANK_AUDIO] or (music); "" means no speech.

    Whisper tiny.en also turns pure silence into the single word "You".
    """
    text = " ".join(re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", text).split())
    words = re.sub(r"[^a-z0-9]", "", text.lower())
    return "" if words in ("", "you") else text


def boost(pcm: bytes) -> tuple[bytes, float]:
    """Remove the DC offset and raise quiet speech. Returns the audio and gain.

    The level is taken near the top of the range, not at the single highest
    peak, so that a button click does not decide the gain.
    """
    samples = array.array("h", pcm[:len(pcm) // 2 * 2])
    if not samples:
        return b"", 1.0
    offset = sum(samples) // len(samples)
    levels = sorted(abs(s - offset) for s in samples[::4])
    level = max(1, levels[int(len(levels) * 0.995)])
    gain = min(MAX_BOOST, max(1.0, BOOST_TARGET / level))
    louder = array.array("h", (max(-32768, min(32767, int((s - offset) * gain))) for s in samples))
    return louder.tobytes(), gain


def to_wav(pcm: bytes) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm[:len(pcm) // 2 * 2])
    return out.getvalue()


class HeadStart:
    """Transcribes what may be the whole request, while the microphone still listens for more.

    It stands in for the transcriber. What it made early is only used if the recording turns out
    to be exactly the same. Otherwise the whole recording is transcribed as usual.
    """

    def __init__(self, transcriber: Whisper | Moonshine):
        self.transcriber = transcriber
        self.check_running = transcriber.check_running
        self.thread = None
        self.made = None  # the audio, and its text or None if that failed

    def begin(self, pcm: bytes) -> bool:
        """Start on a recording. False if still busy with one, because that can't be stopped."""
        if self.thread and self.thread.is_alive():
            return False
        self.made = None
        self.thread = threading.Thread(target=self._run, args=(pcm,), daemon=True)
        self.thread.start()
        return True

    def _run(self, pcm: bytes) -> None:
        start = time.monotonic()
        try:
            wav = to_wav(boost(pcm)[0])
            self.made = wav, self.transcriber.transcribe(wav)
            print(f"Early start: transcribed in {time.monotonic() - start:.1f} s", flush=True)
        except Exception as error:  # transcribe() tries again, and reports it if that fails too
            print(f"Early start failed: {error!r}", file=sys.stderr, flush=True)

    def transcribe(self, wav: bytes) -> str:
        if self.thread:
            self.thread.join()  # only one can be transcribed at a time
            made, self.thread, self.made = self.made, None, None
            if made and made[0] == wav:
                return made[1]
            print("Early start: not used", flush=True)
        return self.transcriber.transcribe(wav)


def announce(text: str) -> None:
    """Speak from another thread, such as a timer, once the device is free.

    A tap in the first moments was probably meant to ask something, by someone who
    has not taken this in, so it is said once more. Another tap stops that.
    """
    with conversation:
        for _ in range(2):
            speech.stopped.clear()
            print(f"Announcing: {text}", flush=True)
            start = time.monotonic()
            speak(text)
            if not speech.stopped.is_set() or time.monotonic() - start - speech.started_after > HEARD_S:
                break
            time.sleep(1)


def on_press(pressed: threading.Event) -> None:
    """The first tap during a request or a reply ends it. Any other is a request to listen."""
    if conversation.locked() and not speech.stopped.is_set():
        speech.stop()
    else:
        pressed.set()


def answer(transcriber: Whisper | Moonshine | HeadStart, wav: bytes, destination, tidy=None) -> str:
    """Transcribe the audio and return the text to speak.

    After the wake phrase, tidy removes that phrase from the text. If nothing is
    left, it was probably a false alarm, so there is nothing to say ("").
    """
    start = time.monotonic()
    text = clean_transcript(transcriber.transcribe(wav))
    if tidy:
        text = tidy(text)
    setup.current.whisper = time.monotonic() - start
    print(f"Heard ({setup.current.whisper:.1f} s): {text or '(no speech)'}", flush=True)
    if not text:
        return "" if tidy else "Sorry, I didn't catch that."
    if speech.stopped.is_set():
        print("Stopped before it was handled", flush=True)
        return ""
    speech.warm_up()
    return ask(destination, text)


def ask(destination, text: str) -> str:
    start = time.monotonic()
    try:
        reply = destination(text)
    except SpokenError as error:
        reply = str(error)
    except Exception as error:  # a failing service must not end the loop
        print(f"Destination failed: {error}", file=sys.stderr, flush=True)
        return "Sorry, I couldn't get a reply."
    setup.current.reply = time.monotonic() - start
    print(f"Reply ({setup.current.reply:.1f} s): {reply}", flush=True)
    return reply


def load_wake_word(phrase: Phrase):
    """The detector, or None if it is not installed."""
    try:
        from wake import WakeWord
    except ImportError as error:
        print(f"No wake word, button only: {error}", flush=True)
        return None
    return WakeWord(phrase)


def run_loop(transcriber: Whisper | Moonshine, destination, button, light: Light, ears: Ears, phrase: Phrase | None) -> None:
    """Answer requests for ever. phrase is None to use only the button."""
    detector = load_wake_word(phrase) if phrase else None
    setup.wake_phrase = phrase.words if detector else ""
    head_start = HeadStart(transcriber)
    pressed = threading.Event()
    button.when_pressed = lambda: on_press(pressed)
    speak("Ready.")
    how = "tap the button and speak, or hold it while you speak."
    print(f'Say "{phrase.words}", {how}' if detector else how.capitalize(), "Press Ctrl+C to stop.", flush=True)
    while True:
        with Microphone() as mic:
            by_button, recent = wait_for_start(mic, pressed, detector, level, conversation.locked)
            with conversation:
                speech.stopped.clear()  # from here on, a tap ends the request
                pressed.clear()
                light.listening()
                try:
                    if by_button:
                        pcm, tidy = record_after_press(mic, button, level, recent, speech.stopped.is_set, early=head_start.begin), None
                    else:
                        print(f"Heard the wake phrase at {max(l for _, l in recent):.0f} dB", flush=True)
                        pcm, tidy = record_until_quiet(mic, level, recent, speech.stopped.is_set, early=head_start.begin), phrase.remove_from
                    mic.close()  # not needed until the reply has been spoken
                    if speech.stopped.is_set():
                        print("Cancelled while listening", flush=True)
                        continue
                    reply = respond_safely(head_start, destination, light, pcm, tidy)
                    asked = say(reply) and is_question(reply)
                    for _ in range(MAX_ANSWERS):
                        if not asked:
                            break
                        pcm = hear_answer(light, recent, head_start)
                        if speech.stopped.is_set():
                            print("Cancelled while listening", flush=True)
                            break
                        # A destination can have its own way to take an answer, which then also gets the wake
                        # phrase, if that was said again. It can get one later, when Alexa is set up.
                        take_answer = getattr(destination, "take_answer", None)
                        tidy_answer = phrase.remove_from if phrase and not take_answer else str.strip
                        # As after the wake phrase, a noise gets no reply.
                        reply = respond_safely(head_start, take_answer or destination, light, pcm, tidy_answer)
                        asked = say(reply) and is_question(reply)
                finally:
                    light.idle()
                    ears.reply_ended(speech.stopped.is_set())


def say(reply: str) -> bool:
    """Speak a reply, if there is one. Whether all of it was said."""
    if not reply:
        return False
    if speech.stopped.is_set():
        print("Stopped before the reply", flush=True)
        return False
    try:
        said = speak(reply) is not False  # which changes the light when the sound starts
    except Exception as error:
        print(f"Could not speak: {error}", file=sys.stderr, flush=True)
        said = False
    setup.finished(speech.started_after)
    return said and not speech.stopped.is_set()


def is_question(reply: str) -> bool:
    """Whether to listen for an answer. A reply with its own sound says so itself, whatever its words."""
    if isinstance(reply, Spoken):
        return reply.expects_answer
    return reply.rstrip(" \"'”’)").endswith("?")


def hear_answer(light: Light, recent, head_start: HeadStart) -> bytes | None:
    """Listen again after asking the user something, so that they can just answer."""
    print("Listening for an answer", flush=True)
    with Microphone() as mic:
        light.listening()
        return record_answer(mic, level, recent, speech.stopped.is_set, early=head_start.begin)


def respond_safely(transcriber: Whisper | Moonshine | HeadStart, destination, light: Light, pcm: bytes | None, tidy) -> str:
    """respond(), but one failure does not end the program, and its timers with it."""
    try:
        return respond(transcriber, destination, light, pcm, tidy)
    except Exception as error:
        transcriber.check_running()  # if it stopped, end after all: a restart brings it back
        print(f"Request failed: {error!r}", file=sys.stderr, flush=True)
        return "Sorry, something went wrong."


def respond(transcriber: Whisper | Moonshine | HeadStart, destination, light: Light, pcm: bytes | None, tidy) -> str:
    """Turn a recording into the words to speak, or "" for none."""
    if pcm is None:
        print("Nobody spoke.", flush=True)
        return ""
    light.working()
    pcm, gain = boost(pcm)
    seconds = len(pcm) / RATE / 2
    size = 0 if setup.engine == "Moonshine" else window(seconds, setup.whisper) * STEP_S
    setup.current = Request(recorded=seconds, window=size)
    print(f"Recorded {seconds:.1f} s, boosted {gain:.0f}x", flush=True)
    return answer(transcriber, to_wav(pcm), destination, tidy)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--destination", choices=sorted(DESTINATIONS), default="gemini",
                        help="where to send what the Pi can't answer; local is nowhere")
    parser.add_argument("--no-local", action="store_true",
                        help="send everything to the AI service, even what the Pi can answer by itself")
    parser.add_argument("--wav", nargs="+", metavar="FILE",
                        help="answer these 16 kHz mono files instead of using the button")
    parser.add_argument("--text", nargs="+", metavar="WORDS",
                        help="send these questions in order, printing the replies, without audio")
    parser.add_argument("--tts", choices=VOICES,
                        help="what speaks. Without this, it is piper with more than 512 MB of memory, or else rhvoice. "
                             "piper sounds the most natural; rhvoice needs little memory; flite is the simplest")
    parser.add_argument("--stt", choices=SPEECH_TO_TEXT, default="whisper",
                        help="what turns speech into text. whisper is normal, and chooses a model; whisper-base makes "
                             "fewer mistakes; whisper-tiny is quicker; whisper-small makes the fewest mistakes, but is slow; moonshine is quick, but needs more than 512 MB of memory")
    waking = parser.add_mutually_exclusive_group()
    waking.add_argument("--wake-phrase", choices=sorted(PHRASES), default=DEFAULT,
                        help="; ".join(f'{name}: "{phrase.words}"' for name, phrase in PHRASES.items()))
    waking.add_argument("--no-wake-word", action="store_true", help="only listen after a tap, or while the button is held")
    args = parser.parse_args()
    if args.no_local and args.destination == "local":
        parser.error("--no-local needs an AI service, so it can't be used with --destination local")

    # Turn a service stop or a dropped SSH session into a normal exit, so that
    # whisper-server is stopped too.
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, lambda *_: sys.exit(0))

    from gpiozero import PWMLED, Button
    light = Light(PWMLED(LED_PIN))
    speech.on_start, speech.on_end = light.speaking, light.idle
    tools = Tools(light, announce, speech.volume)
    destination = DESTINATIONS[args.destination](tools)
    if args.no_local:
        destination = without_local(destination)
    destination = with_alexa(destination, light)
    tools.look_for_alexa = destination.to_check
    if args.text:
        for text in args.text:
            print(f"\nAsked: {text}", flush=True)
            ask(destination, text)
            light.idle()
            if moving := tools.ears.reply_ended():
                moving.join()
        return 0

    speech.rhvoice = args.tts != "flite"
    use_piper = args.tts == "piper" or not args.tts and speech.should_use_piper()
    if args.stt in ("moonshine", "whisper-small") and speech.small_system():
        # It would leave next to nothing free, so everything would crawl.
        print(f"{args.stt.capitalize()} needs more than 512 MB of memory, so using the normal Whisper.", flush=True)
        args.stt = "whisper"
    if args.stt == "moonshine":
        print("Loading Moonshine...", flush=True)
        transcriber = Moonshine()
        describe_moonshine()
    else:
        model = choose_model(args.stt.removeprefix("whisper").strip("-") or None, prefer_small=use_piper and speech.small_system())
        print(f"Loading Whisper ({model})...", flush=True)
        transcriber = Whisper(model)
        describe_whisper(model)
    try:
        if use_piper and not args.wav:
            load_piper()
        transcriber.wait_ready()
        if args.wav:
            for name in args.wav:
                with wave.open(name) as w:
                    if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (RATE, 1, 2):
                        parser.error(f"{name} is not 16 kHz 16-bit mono")
                    pcm = w.readframes(w.getnframes())
                start = time.monotonic()
                pcm, gain = boost(pcm)
                print(f"\n{name}: boosted {gain:.0f}x in {time.monotonic() - start:.2f} s", flush=True)
                answer(transcriber, to_wav(pcm), destination)
        else:
            tools.poster.resume()  # what could not be posted before
            run_loop(transcriber, destination,
                     Button(BUTTON_PIN, pull_up=True, bounce_time=0.02), light, tools.ears,
                     None if args.no_wake_word else PHRASES[args.wake_phrase])
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        transcriber.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
