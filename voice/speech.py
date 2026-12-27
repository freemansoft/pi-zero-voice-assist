# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Speaking: a Piper neural voice if there is memory for it, otherwise RHVoice.

Flite is used if they fail.
"""
import array
import json
import math
import re
import subprocess
import sys
import tempfile
import threading
import time
import wave
from concurrent.futures import ThreadPoolExecutor, wait
from operator import mul
from pathlib import Path

from listening import AUDIO_DEVICE, RATE
from spoken import Spoken
from volume import Volume

RHVOICE = "RHVoice-test"  # what Debian calls its command
RHVOICE_VOICE = "slt"  # or clb, bdl, alan
RHVOICE_LOUDNESS = {"slt": 160}  # percent, to match the other voices; 100 if not listed
PIPER_VOICE = Path.home() / "voice" / "models" / "en_US-lessac-low.onnx"

# Piper needs about 200 MB, so it is only the first choice on systems with more
# memory than this. A 512 MB system reports a little less than 512.
SMALL_SYSTEM_MB = 512
MEMORY_FILE = Path("/proc/meminfo")

# Sentences longer than this are made in pieces, split at commas. Speech starts
# sooner, and Piper needs less memory at once.
LONG_SENTENCE = 60
SHORTEST_PIECE = 20
# Piper takes 0.7 s to make each second of speech, even on a Pi 3. So a phrase this long
# is split before one of these words, or there would be silence while it is made.
LONG_PHRASE = 60
JOINING = r"(?<!\bsuch)\s+(?=(?:and|or|but|as|at|by|for|from|in|on|such|that|to|when|where|which|while|who|with)\s|\()"
# The first sentence is split sooner, because the listener is waiting for it.
LONG_FIRST = 30
SHORTEST_FIRST = 10
# With Piper, so is a first phrase with more speech sounds than this. It can also be split before
# these words, which follow what the sentence is about.
LONG_OPENING = 40
VERB = r"(?<!\bthat)(?<!\bwhich)(?<!\bwho)(?<!\bit)(?<!\bthere)\s+(?=(?:is|are|was|were|has|have|had|can|will)\s)"

MP3_RATE = 24000  # what MP3s are turned into, whatever they were
CANNOT_PLAY = "Sorry, I couldn't play the answer."
FILTER_LENGTH = 16  # samples used for each one that resample() makes

volume = Volume()
in_use = threading.Lock()  # Piper can only make one thing at a time
piper = None  # the loaded voice, or None to use RHVoice
rhvoice = True  # False to use only Flite
started_after = 0.0  # seconds that the last speech took to start
player = None  # the running aplay, if any
on_start = on_end = lambda: None  # called when sound starts and ends, to show it on the light
stopped = threading.Event()  # set by stop(), and cleared by the caller of speak() before the next reply


def small_system() -> bool:
    """Whether memory is too short for Piper, or unknown."""
    try:
        memory = dict(line.split(":") for line in MEMORY_FILE.read_text().splitlines())
        return int(memory["MemTotal"].split()[0]) <= SMALL_SYSTEM_MB * 1024
    except (OSError, KeyError, ValueError):
        return True


def should_use_piper(model: Path = PIPER_VOICE) -> bool:
    """Whether Piper is installed and the system is big enough for it."""
    return model.exists() and not small_system()


def load_piper(model: Path = PIPER_VOICE) -> None:
    """Load the Piper voice, which takes several seconds the first time."""
    global piper
    start = time.monotonic()
    try:
        import onnxruntime
        from piper_tts import PiperVoice
        from piper_tts.config import PiperConfig

        config = PiperConfig.from_dict(json.loads(Path(f"{model}.json").read_text(encoding="utf-8")))
        mapped = model.with_suffix(".ort")
        if not mapped.exists() or mapped.stat().st_mtime < model.stat().st_mtime:
            print("Preparing the voice. This happens once.", flush=True)
            # In its own process, so that the memory it needs is given back.
            subprocess.run([sys.executable, __file__, str(model), str(mapped)], check=True)
        # Made here and not by PiperVoice.load(), to set the options. The weights
        # are used straight from the file, which halves the memory that is held,
        # and idle threads do not slow Whisper.
        options = onnxruntime.SessionOptions()
        options.enable_cpu_mem_arena = False
        for name in ("use_memory_mapped_ort_model", "use_ort_model_bytes_for_initializers", "disable_prepacking"):
            options.add_session_config_entry(f"session.{name}", "1")
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        session = onnxruntime.InferenceSession(str(mapped), sess_options=options, providers=["CPUExecutionProvider"])
        voice = PiperVoice(session=session, config=config, download_dir=model.parent)
        list(voice.synthesize("Ready."))  # the first use is slow
    except Exception as error:  # any problem must leave a voice that works
        print(f"No Piper voice, using RHVoice: {error}", flush=True)
        return
    piper = voice
    print(f"Loaded {model.stem} in {time.monotonic() - start:.1f} s", flush=True)


def prepare(model: str, mapped: str) -> None:
    """Save the voice in the format that can be used straight from the file."""
    import onnxruntime
    part = Path(f"{mapped}.part")
    options = onnxruntime.SessionOptions()
    options.add_session_config_entry("session.save_model_format", "ORT")
    options.optimized_model_filepath = str(part)
    onnxruntime.InferenceSession(model, sess_options=options, providers=["CPUExecutionProvider"])
    part.replace(mapped)


def pieces(text: str) -> list[str]:
    """Split text into sentences, and long sentences at commas."""
    result = []
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        longest, shortest = (LONG_SENTENCE, SHORTEST_PIECE) if result else (LONG_FIRST, SHORTEST_FIRST)
        if len(sentence) <= longest:
            result.append(sentence)
            continue
        piece = ""
        for part in re.split(r"(?<=[,;:])\s+", sentence):
            piece = f"{piece} {part}".strip()
            if len(piece) >= shortest:
                result.append(piece)
                piece = ""
        if piece:  # too short to stand alone
            result[-1:] = [f"{result[-1]} {piece}"] if result else [piece]
    return [r for r in result if r]


def phrases(piece: str) -> list[str]:
    """Split a long piece near its middle, before a word that joins two phrases."""
    if len(piece) <= LONG_PHRASE:
        return [piece]
    places = [m for m in re.finditer(JOINING, piece) if SHORTEST_PIECE <= m.start() <= len(piece) - SHORTEST_PIECE]
    if not places:
        return [piece]
    middle = min(places, key=lambda m: abs(m.start() - len(piece) / 2))
    return phrases(piece[:middle.start()]) + phrases(piece[middle.end():])


def sounds(text: str) -> int:
    """How many speech sounds Piper would make. "1889" is short to write, but long to say."""
    try:
        with in_use:
            return sum(map(len, piper.phonemize(text)))
    except Exception:  # speak() deals with a broken voice
        return len(text)


def in_time(before: str, after: str) -> bool:
    """Whether Piper can make one part while the other is said, give or take 0.3 s. Measured on a Pi 3."""
    return sounds(after) <= 1.4 * sounds(before) + 18


def opening(phrase: str) -> list[str]:
    """Split a long first phrase in two or three, so that speech starts sooner without a silence later."""
    if sounds(phrase) <= LONG_OPENING:
        return [phrase]
    places = [m for m in re.finditer(f"{JOINING}|{VERB}", phrase, re.IGNORECASE)
              if m.start() >= SHORTEST_FIRST and not phrase[m.end():].startswith("that ")  # as in "I can't find that"
              and sounds(phrase[m.end():]) >= SHORTEST_FIRST]
    for i, place in enumerate(places):
        first, rest = phrase[:place.start()], phrase[place.end():]
        if in_time(first, rest):
            return [first, rest]
        for later in reversed(places[i + 1:]):
            second, third = phrase[place.end():later.start()], phrase[later.end():]
            if len(second) >= SHORTEST_FIRST and in_time(first, second) and in_time(second, third):
                return [first, second, third]
    return [phrase]


def for_piper(text: str) -> list[str]:
    first, *rest = [phrase for piece in pieces(text) for phrase in phrases(piece)] or [""]
    return [*opening(first), *rest]


def warm_up() -> None:
    """Get Piper ready while something else is being waited for.

    Whisper pushes it out of memory, and reading it back delays the reply.
    """
    def run():
        with in_use:
            try:
                list(piper.synthesize("Ready."))
            except Exception as error:  # speak() deals with a broken voice
                print(f"Piper warm-up failed: {error}", file=sys.stderr, flush=True)
    if piper:
        threading.Thread(target=run, daemon=True).start()


def stop() -> None:
    """Cut short what is being said, or is about to be."""
    stopped.set()
    if playing := player:
        playing.kill()  # which drops the sound that aplay still holds


def speak(text: str) -> bool:
    """Say it, or play the sound that it came with. False if that sound couldn't be played."""
    start = time.monotonic()  # before splitting, which may have to wait for warm_up()
    try:
        if not isinstance(text, Spoken):
            speak_with_voice(text, start)
            return True
        if play_mp3(text.audio, start):
            return True
        speak_with_voice(CANNOT_PLAY, start)
        return False
    finally:
        on_end()


def speak_with_voice(text: str, start: float) -> None:
    if piper and play_pieces(make_with_piper, for_piper(text), 1, start):
        return
    if rhvoice and play_pieces(make_with_rhvoice, pieces(text), 2, start):  # each piece uses only one core
        return
    speak_with_flite(text)


def play_pieces(make, parts: list[str], at_once: int, start: float) -> bool:
    """Make the next pieces while one is played, so that there is less silence between them."""
    makers = ThreadPoolExecutor(at_once)
    try:
        return play(as_made([makers.submit(make, part) for part in parts]), start)
    finally:
        makers.shutdown(wait=False, cancel_futures=True)  # if it was stopped, the rest isn't needed


def play_mp3(audio: bytes, start: float) -> bool:
    """Play a sound that came from elsewhere. False if it failed, but not if stop() was used."""
    maker = ThreadPoolExecutor(1)  # so that stop() needn't wait for it
    try:
        return play(in_seconds(as_made([maker.submit(decode, audio)])), start)
    finally:
        maker.shutdown(wait=False)


def decode(mp3: bytes) -> tuple[int, bytes]:
    """Return (samples per second, 16-bit audio). There is no audio if it isn't an MP3."""
    # sox needs Debian's libsox-fmt-mp3 for this. -V1 hides warnings, and -D adds no noise.
    made = subprocess.run(["sox", "-V1", "-D", "-t", "mp3", "-", "-t", "raw", "-r", str(MP3_RATE), "-c", "1", "-b", "16",
                           "-e", "signed-integer", "-L", "-"], input=mp3, stdout=subprocess.PIPE, timeout=20)
    return MP3_RATE, made.stdout


def in_seconds(sounds):
    """The same sounds, a second at a time, because it takes a while to set the volume of a long one."""
    for rate, pcm in sounds:
        for start in range(0, len(pcm), 2 * rate):
            yield rate, pcm[start:start + 2 * rate]


def recording(text: str) -> bytes:
    """What speak() would say, as 16 kHz 16-bit audio, for something that has to hear it."""
    for wanted, make in ((piper, make_with_piper), (rhvoice, make_with_rhvoice), (True, make_with_flite)):
        if not wanted:
            continue
        try:
            rate, pcm = make(text)
            if pcm:
                return resample(pcm, rate)
        except Exception as error:  # the next voice may work
            print(f"Recording failed: {error}", file=sys.stderr, flush=True)
    raise RuntimeError("No voice could make the recording")


def resample(pcm: bytes, rate: int, wanted: int = RATE) -> bytes:
    """Change the samples per second of 16-bit audio, without the high sounds that would come out wrong.

    Each new sample is a weighted sum of those around its place. The weights are a windowed sinc,
    worked out once for each place between two samples that a new one can have.
    """
    if rate == wanted:
        return pcm
    common = math.gcd(rate, wanted)
    up, down = wanted // common, rate // common
    cutoff = 0.9 * min(1, wanted / rate)  # of the highest sound that the old rate can hold
    half = FILTER_LENGTH // 2
    weights = []
    for place in range(up):
        away = [n - half + 1 - place / up for n in range(FILTER_LENGTH)]
        raw = [(math.sin(math.pi * cutoff * d) / (math.pi * cutoff * d) if d else 1) * (0.5 + 0.5 * math.cos(math.pi * d / half))
               for d in away]
        weights.append([w / sum(raw) for w in raw])
    samples = array.array("h", bytes(2 * (half - 1)) + pcm[:len(pcm) // 2 * 2] + bytes(2 * (half + 1)))
    made = array.array("h")
    for n in range(len(pcm) // 2 * up // down):
        first, place = divmod(n * down, up)
        value = int(sum(map(mul, weights[place], samples[first:first + FILTER_LENGTH])))
        made.append(max(-32768, min(32767, value)))
    return made.tobytes()


def as_made(futures: list):
    """Each result in turn, without waiting for one that stop() has made useless."""
    for future in futures:
        while not wait([future], timeout=0.05).done:
            if stopped.is_set():
                return
        yield future.result()


def make_with_piper(text: str) -> tuple[int, bytes]:
    """Return (samples per second, 16-bit audio), or no audio if there is nothing to say."""
    with in_use:
        made = list(piper.synthesize(text))
    return made[0].sample_rate if made else 0, b"".join(sentence.audio_int16_bytes for sentence in made)


def make_with_rhvoice(text: str) -> tuple[int, bytes]:
    """Return (samples per second, 16-bit audio)."""
    with tempfile.NamedTemporaryFile(suffix=".wav") as wav:
        subprocess.run([RHVOICE, "-p", RHVOICE_VOICE, "-v", str(RHVOICE_LOUDNESS.get(RHVOICE_VOICE, 100)),
                        "-o", wav.name], input=text.encode(),
                       check=True, timeout=20, stdout=subprocess.DEVNULL)
        with wave.open(wav.name) as made:
            return made.getframerate(), made.readframes(made.getnframes())


def play(sounds, start: float) -> bool:
    """Play each sound as soon as it is made. False if it failed, but not if stop() was used.

    start is when speaking was asked for.
    """
    global started_after, player
    try:
        for rate, pcm in sounds:
            if stopped.is_set():
                break
            if not pcm:
                continue
            if player is None:
                started_after = time.monotonic() - start
                print(f"Speaking after {started_after:.1f} s", flush=True)
                player = subprocess.Popen(
                    ["aplay", "-q", "-D", AUDIO_DEVICE, "-t", "raw", "-f", "S16_LE",
                     "-r", str(rate), "-c", "1"], stdin=subprocess.PIPE)
                if stopped.is_set():  # just before there was a player to stop
                    player.kill()
                on_start()
            player.stdin.write(volume.apply(pcm))
            player.stdin.flush()
    except Exception as error:
        if not stopped.is_set():
            print(f"Speaking failed: {error}", file=sys.stderr, flush=True)
    finished = player  # stop() can still end it while it plays what is left
    if finished:
        try:
            finished.stdin.close()
        except BrokenPipeError:
            pass
        finished.wait()
        player = None
    if stopped.is_set():
        print("Stopped speaking", flush=True)
        return True
    return finished is not None and finished.returncode == 0


def make_with_flite(text: str) -> tuple[int, bytes]:
    with tempfile.NamedTemporaryFile(suffix=".wav") as wav:
        subprocess.run(["flite", "-voice", "slt", "-t", text, "-o", wav.name], check=True)
        with wave.open(wav.name) as made:
            return made.getframerate(), made.readframes(made.getnframes())


def speak_with_flite(text: str) -> None:
    if not play(map(make_with_flite, [text]), time.monotonic()):
        raise RuntimeError("Flite could not speak")


if __name__ == "__main__":
    prepare(*sys.argv[1:])
