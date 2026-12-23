#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Live wake word trial for the Voice HAT: how well is a wake phrase heard?

Run on the Pi while the voice service is stopped:

    voice/venv/bin/python voice/wake_trial.py [--wake-phrase NAME] [--save FILE.wav]

It asks you to stand at three distances. Press the button at each one, then say
the phrase each time the button lights up. There is no beep, because a loud
sound just before the phrase makes the detector miss it. At the end, talk
normally to look for false alarms.

Audio is analysed as it arrives. It is only kept if you ask with --save.
"""
import argparse
import queue
import subprocess
import sys
import threading
import time
import wave

import numpy as np
from pymicro_wakeword import MicroWakeWord, MicroWakeWordFeatures, Model

from phrases import DEFAULT, PHRASES
from speech import speak_with_flite

DEVICE = "plughw:CARD=sndrpigooglevoi,DEV=0"
GAIN = 20
BLOCK = 1280  # 80 ms
TRIES = 5
LIT_S = 2.5
DARK_S = 1.5
CUTOFFS = (0.97, 0.8, 0.5)
DISTANCES = ["at arm's length", "two metres away", "across the room"]


class Listener(threading.Thread):
    """Notes the time, loudness and wake word score of every block of audio."""

    def __init__(self, phrase, save):
        super().__init__(daemon=True)
        self.word = MicroWakeWord.from_builtin(Model(phrase.model))
        self.features = MicroWakeWordFeatures()
        self.blocks = queue.Queue()
        self.notes = []  # (time, loudness, score)
        self.save = None
        if save:
            self.save = wave.open(save, "wb")
            self.save.setparams((1, 2, 16000, 0, "NONE", ""))
        self.recorder = subprocess.Popen(
            ["arecord", "-q", "-D", DEVICE, "-f", "S16_LE", "-r", "16000", "-c", "1", "-t", "raw"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        while data := self.recorder.stdout.read(BLOCK * 2):
            self.blocks.put((time.monotonic(), data))

    def run(self):
        while True:
            when, data = self.blocks.get()
            if self.save:
                self.save.writeframes(data)
            raw = np.frombuffer(data, np.int16).astype(np.int32)
            audio = np.clip((raw - int(raw.mean())) * GAIN, -32768, 32767).astype(np.int16)
            scores = [self.word.process_streaming_prob(f) for f in self.features.process_streaming(audio.tobytes())]
            self.notes.append((when, raw.std(), max((s for s in scores if s is not None), default=0.0)))

    def between(self, begin, end):
        """The loudest block in decibels and the best score."""
        part = [n for n in self.notes if begin <= n[0] < end]
        loudest = max((n[1] for n in part), default=0)
        return 20 * np.log10(max(loudest, 1) / 32768), max((n[2] for n in part), default=0.0)

    def close(self):
        self.recorder.terminate()
        time.sleep(0.5)
        if self.save:
            self.save.close()


def say(text):
    print(text, flush=True)
    speak_with_flite(text)  # at the assistant's volume


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--save", metavar="FILE", help="keep the audio, to find out why a phrase was missed")
    parser.add_argument("--selftest", metavar="WAV", help="play this phrase instead of waiting for you")
    parser.add_argument("--wake-phrase", choices=sorted(PHRASES), default=DEFAULT)
    args = parser.parse_args()
    phrase = PHRASES[args.wake_phrase]

    from gpiozero import LED, Button
    led, button = LED(25), Button(23, pull_up=True, bounce_time=0.02)
    if args.selftest:  # the speaker is far louder at the microphone than a person
        subprocess.run(["sox", args.selftest, "/tmp/wake_phrase.wav", "vol", "0.04"], check=True)
    listener = Listener(phrase, args.save)
    listener.start()
    results, talk = [], None
    try:
        for place in ["self test"] if args.selftest else DISTANCES:
            if not args.selftest:
                say(f"Press the button, then stand {place}. Say {phrase.words} each time the button lights up.")
                button.wait_for_press()
            time.sleep(1 if args.selftest else 5)
            for _ in range(TRIES):
                begin = time.monotonic()
                led.on()
                if args.selftest:
                    subprocess.run(["aplay", "-q", "-D", DEVICE, "/tmp/wake_phrase.wav"], check=True)
                time.sleep(max(0, begin + LIT_S - time.monotonic()))
                led.off()
                time.sleep(DARK_S)
                results.append((place, *listener.between(begin, time.monotonic())))
                print(f"  {place}: loudness {results[-1][1]:4.0f} dB, score {results[-1][2]:.2f}", flush=True)
        if not args.selftest:
            say("Now talk normally for thirty seconds, without saying the wake phrase.")
            begin = time.monotonic()
            time.sleep(30)
            talk = listener.between(begin, time.monotonic())
            say("Finished. Thank you.")
    finally:
        led.off()
        listener.close()

    if not listener.notes:
        print("The microphone gave no sound. Is the service stopped?", file=sys.stderr)
        return 1
    print()
    for place in dict.fromkeys(r[0] for r in results):
        scores = [r[2] for r in results if r[0] == place]
        print(f"{place:20}" + "   ".join(f"cutoff {c}: {sum(s > c for s in scores)}/{len(scores)}" for c in CUTOFFS))
    if talk:
        print(f"{'ordinary talk':20}loudness {talk[0]:.0f} dB, highest score {talk[1]:.2f} (should stay below the cutoff)")
    quiet = np.percentile([n[1] for n in listener.notes], 10)
    print(f"{'quiet room':20}loudness {20 * np.log10(max(quiet, 1) / 32768):.0f} dB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
