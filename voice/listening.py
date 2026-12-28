# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The microphone, and deciding when a request starts and ends.

Audio is only held in memory. Nothing is written to disk.
"""
import array
import math
import subprocess
import tempfile
from collections import deque

AUDIO_DEVICE = "plughw:CARD=sndrpigooglevoi,DEV=0"
RATE = 16000
BLOCK_S = 0.08
BLOCK_BYTES = int(RATE * BLOCK_S) * 2


def blocks(seconds: float) -> int:
    return round(seconds / BLOCK_S)


MAX_RECORD = blocks(10)  # what Whisper is set up to take, see FULL_WINDOW in voice_loop.py
RELEASE_TAIL = blocks(0.16)  # people let go of the button on their last syllable
TAP = blocks(1.0)  # a shorter press is a tap: keep listening after it
TAP_MARGIN = 9.0  # how many decibels above the background is speech, after a tap
MIC_START = blocks(0.24)  # the microphone can click as it is turned on
CLICK = 2  # blocks at each end of a press that can hold the button's own noise

# After the wake phrase or a tap:
HISTORY = blocks(5)  # how far back to look for the room's background level
PHRASE = blocks(1.2)  # the wake phrase itself, kept in case the request follows at once
PHRASE_TAIL = blocks(0.4)  # the detector can react before the phrase has quite ended
WAIT_FOR_SPEECH = blocks(4)
# Raise this if you are cut off when you pause. Up to about 3 s costs no time with Whisper base,
# because it starts EARLY and is still busy then.
END_SILENCE = blocks(2.0)
# After a pause, only this many loud blocks, this close together, start END_SILENCE again. A noise in the
# room is often shorter. So is a word such as "up", so the recording still has it.
SPEECH = 3
SPEECH_WITHIN = blocks(0.4)
MARGIN = blocks(0.32)  # kept either side of the speech
KEEP = blocks(0.24)  # and either side of a pause in it: the rest of a longer pause is left out
# Transcribing starts after this much quiet, in case that was the end. At least MARGIN, so that it
# gets the same audio as in the end. More than END_SILENCE turns it off.
EARLY = blocks(0.4)
EARLY_IF_KEPT = blocks(0.72)  # if it can't be dropped when you carry on: at 0.56, pauses of 0.6 s wasted some


class Microphone:
    """A running recording, read one block at a time."""

    def __init__(self):
        self.errors = tempfile.TemporaryFile()
        self.recorder = subprocess.Popen(
            ["arecord", "-q", "-D", AUDIO_DEVICE, "-f", "S16_LE", "-r", str(RATE), "-c", "1", "-t", "raw"],
            stdout=subprocess.PIPE, stderr=self.errors)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def read(self) -> bytes:
        block = self.recorder.stdout.read(BLOCK_BYTES)
        if len(block) < BLOCK_BYTES:
            self.recorder.wait(timeout=5)
            self.errors.seek(0)
            raise RuntimeError(f"The microphone stopped: {self.errors.read().decode(errors='replace').strip()}")
        return block

    def close(self) -> None:
        if self.recorder.poll() is None:
            self.recorder.terminate()
            self.recorder.wait(timeout=5)
        self.recorder.stdout.close()
        self.errors.close()


def level(block: bytes) -> float:
    """Loudness in decibels below full scale, ignoring any constant offset."""
    samples = array.array("h", block)[::4]  # enough to judge by, and quick
    mean = sum(samples) / len(samples)
    variance = sum(s * s for s in samples) / len(samples) - mean * mean
    return 10 * math.log10(max(1.0, variance)) - 20 * math.log10(32768)


SETTLE = blocks(0.32)  # of the room to hear before a request, if the button was tapped very early


def wait_for_start(mic, pressed, wake, level, busy):
    """Wait for the button or the wake phrase.

    pressed is an event that is set by a press, so that even a very quick tap counts,
    and so does one from just before this. Returns whether it was the button, and the recent (block, level)
    pairs. Neither is acted on while busy(), when the assistant itself is speaking.
    wake is None if there is no detector.
    """
    recent = deque(maxlen=HISTORY)
    if wake:
        wake.reset()
    was_busy = False
    while True:
        block = mic.read()
        if busy():
            was_busy = True
            continue
        if was_busy:
            was_busy = False
            recent.clear()
            if wake:
                wake.reset()
        recent.append((block, level(block)))
        if pressed.is_set() and len(recent) >= SETTLE:
            pressed.clear()
            return True, list(recent)
        if wake and wake.heard(block):
            return False, list(recent)


def record_after_press(mic, button, level, recent, cancelled=lambda: False, early=None) -> bytes | None:
    """Record while the button is held or, after a tap, until the speaker stops. early is for until_quiet().

    Returns None if nobody speaks after a tap, or if it is cancelled by another.
    """
    recording = []
    while button.is_pressed and len(recording) < MAX_RECORD:
        recording.append(mic.read())
    if len(recording) >= TAP:
        for _ in range(min(RELEASE_TAIL, MAX_RECORD - len(recording))):
            recording.append(mic.read())
        return b"".join(recording)
    quiet = background([l for _, l in recent])
    threshold = quiet + TAP_MARGIN
    # Something said during the press counts, but not the clicks of the button.
    spoken = [i for i, block in enumerate(recording[:-CLICK]) if i >= CLICK and level(block) > threshold]
    return until_quiet(mic, level, recording, threshold, spoken, quiet, cancelled, early)


def background(levels: list[float]) -> float:
    """The level of the room when nobody is speaking."""
    return sorted(levels)[len(levels) // 5]


def speech_threshold(levels: list[float]) -> float:
    """A level between the background and the voice that just said the phrase."""
    quiet = background(levels)
    return quiet + max(6.0, 0.4 * (max(levels[-PHRASE:]) - quiet))


def record_until_quiet(mic, level, recent, cancelled=lambda: False, early=None) -> bytes | None:
    """Record the request that follows the wake phrase, until the speaker stops.

    Returns None if nobody speaks, or if it is cancelled. The wake phrase is included only when the
    request followed it without a pause, so that no word of it is lost. early is for until_quiet().
    """
    threshold = speech_threshold([l for _, l in recent])
    return until_quiet(mic, level, [b for b, _ in recent][-PHRASE:], threshold, cancelled=cancelled, early=early)


def record_answer(mic, level, recent, cancelled=lambda: False, early=None) -> bytes | None:
    """Record the answer to a question that was just asked aloud. mic has only just been turned on.

    recent is from before the request, for the level of the room. Returns None if nobody speaks, or if
    it is cancelled. early is for until_quiet().
    """
    for _ in range(MIC_START):
        mic.read()
    quiet = background([l for _, l in recent])
    return until_quiet(mic, level, [], quiet + TAP_MARGIN, (), quiet, cancelled, early)


def until_quiet(mic, level, recording, threshold, spoken=(), quiet=None, cancelled=lambda: False, early=None) -> bytes | None:
    """Add to the recording until the speaker stops. None if nobody speaks, or cancelled() is true.

    spoken has the positions of any speech so far. If the background level is given
    as quiet, the threshold rises to suit how loud the speaker turns out to be.

    early, if any, is a HeadStart. After early.after blocks of quiet, its begin() gets what will be
    returned if the speaker has already stopped. If it returns False, it was busy, so it is called again
    with the next block. If the speaker carries on, that was wrong, so its drop() is called. Both have
    to return at once.
    """
    after = len(recording)  # where the detector reacted, or the button was released
    # Positions of the first and last loud blocks.
    first, last = (spoken[0], spoken[-1]) if spoken else (None, None)
    loud = len(spoken)
    heard = list(spoken)  # the positions of all the loud blocks
    spoke = last  # the last loud block that was not just a short noise
    since = []  # the levels after the last loud block
    guessed = False  # whether early() has taken what was said up to this pause
    loudest = []  # the three loudest so far, so that a knock is not taken for the voice
    # The end of the wake phrase is not the request, nor is the click of the button.
    tail = PHRASE_TAIL if quiet is None else CLICK
    while True:
        block = mic.read()
        if cancelled():
            return None
        position = len(recording)
        recording.append(block)
        loudness = level(block)
        since.append(loudness)
        if loudness > threshold:
            if loud >= 2 and len(since) > MARGIN:  # these help to choose EARLY and END_SILENCE
                print(f"Carried on after a pause of {(len(since) - 1) * BLOCK_S:.1f} s", flush=True)
            last = position
            heard.append(position)
            if loud < 2 or position - spoke <= MARGIN or sum(position - h < SPEECH_WITHIN for h in heard[-SPEECH:]) >= SPEECH:
                spoke = position
            since.clear()
            if guessed:
                early.drop()
            guessed = False
            if position >= after + tail:
                loudest = sorted([*loudest, loudness])[-3:]
                if quiet is not None and len(loudest) == 3:
                    threshold = max(threshold, quiet + 0.4 * (loudest[0] - quiet))
                loud += 1
                first = position if first is None else first
        speaking = loud >= 2  # one loud block alone could be a knock
        if not speaking and position - after >= WAIT_FOR_SPEECH:
            return None
        if speaking:
            start = start_of_request(first, after, recording, level, threshold)
            if position - spoke >= END_SILENCE and position - last >= MARGIN or position + 1 - start >= MAX_RECORD:
                if since:  # if this is close to the level of speech, a quiet voice was cut off
                    print(f"Stopped after {(position - spoke) * BLOCK_S:.1f} s of quiet, at up to {max(since):.0f} dB. "
                          f"Speech is above {threshold:.0f} dB", flush=True)
                if last > spoke:
                    print(f"Short noises in that: {sum(h > spoke for h in heard) * BLOCK_S:.1f} s", flush=True)
                end = min(last + 1 + MARGIN, start + MAX_RECORD, len(recording))
                request = shorten_pauses(recording, start, end, heard)
                if len(request) < end - start:
                    print(f"Left out {(end - start - len(request)) * BLOCK_S:.1f} s of pauses", flush=True)
                return b"".join(request)
            if early and not guessed and position - last >= early.after:
                guessed = early.begin(b"".join(shorten_pauses(recording, start, last + 1 + MARGIN, heard))) is not False


def shorten_pauses(recording, start, end, heard) -> list:
    """The blocks from start to end, without the middle of any long pause.

    Text takes longer to make from a longer recording, and a long pause can lead to mistakes.
    heard has the positions of the loud blocks, in order.
    """
    request, at = [], start
    for before, after in zip(heard, heard[1:]):
        if before >= start and after - before - 1 > 2 * KEEP:
            request += recording[at:before + 1 + KEEP]
            at = after - KEEP
    return request + recording[at:end]


def start_of_request(first, after, recording, level, threshold) -> int:
    before = recording[max(0, first - MARGIN):first]
    paused = first - MARGIN >= after and all(level(b) <= threshold for b in before)
    return first - MARGIN if paused else 0
