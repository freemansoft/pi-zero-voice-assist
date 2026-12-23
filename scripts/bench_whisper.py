#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Time whisper.cpp on the Pi for one or more 16 kHz mono WAV files.

    python3 bench_whisper.py clip.wav [more.wav ...]

Runs go one at a time, because parallel runs would spoil the timings.
"process" is what a preloaded server would take; "wall" includes loading.
"""
import re
import subprocess
import sys
import time
import wave
from pathlib import Path

BASE = Path.home() / "voice"
CLI = BASE / "bin" / "whisper-cli"

# name, model, window in steps of 0.02 s: the sizes that voice_loop.py uses
CONFIGS = [
    ("base, 6.4 s window", "ggml-base.en-q5_1.bin", 320),
    ("base, 7.7 s window", "ggml-base.en-q5_1.bin", 384),
    ("base, 10.2 s window", "ggml-base.en-q5_1.bin", 512),
    ("tiny, 10.2 s window", "ggml-tiny.en-q5_1.bin", 512),
]


def timing(log: str, name: str) -> float:
    """Return a whisper_print_timings value in seconds."""
    match = re.search(rf"{name} time\s*=\s*([\d.]+) ms", log)
    return float(match.group(1)) / 1000 if match else 0.0


def main() -> int:
    clips = sys.argv[1:]
    if not clips:
        print(__doc__)
        return 2
    for clip in clips:
        with wave.open(clip) as w:
            seconds = w.getnframes() / w.getframerate()
        print(f"\n{clip}: {seconds:.1f} s")
        print(f"{'config':22} {'wall':>6} {'process':>8} {'encode':>7}  text")
        for name, model, ctx in CONFIGS:
            cmd = [str(CLI), "-m", str(BASE / "models" / model), "-f", clip,
                   "-t", "4", "-ac", str(ctx), "-nt", "-nf", "-sns", "-bs", "1", "-bo", "1"]
            start = time.monotonic()
            run = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
            wall = time.monotonic() - start
            if run.returncode:
                print(f"{name:22} FAILED ({run.returncode}): {run.stderr[-300:]}")
                continue
            process = timing(run.stderr, "total") - timing(run.stderr, "load")
            print(f"{name:22} {wall:6.1f} {process:8.1f} "
                  f"{timing(run.stderr, 'encode'):7.1f}  {' '.join(run.stdout.split())}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
