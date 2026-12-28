# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Speech to text with NVIDIA's Parakeet TDT 0.6B v2, in place of Whisper.

On a Pi 400, it got as many quiet test recordings right as Whisper small, in about a
third of the time. That depends on the length of the recording: about 0.6 s for each
second. It needs over 800 MB of memory, so voice_loop.py only uses it on a large
Pi, with 2 GB or more. It is the normal choice there, if it is installed.

It runs inside this program, with sherpa-onnx, like Moonshine.
"""
from importlib.util import find_spec
from pathlib import Path

from moonshine import Moonshine, load_library

MODEL = Path.home() / "voice" / "models" / "parakeet-tdt-0.6b-v2-int8"
FILES = {"encoder": "encoder.int8.onnx", "decoder": "decoder.int8.onnx", "joiner": "joiner.int8.onnx", "tokens": "tokens.txt"}
WEIGHTS = "encoder.int8.weights"  # which the encoder loads by itself


def installed() -> bool:
    return find_spec("sherpa_onnx") is not None and all((MODEL / file).exists() for file in (*FILES.values(), WEIGHTS))


def size_mb() -> int:
    return round(sum((MODEL / file).stat().st_size for file in (*FILES.values(), WEIGHTS)) / 10**6)


class Parakeet(Moonshine):
    def __init__(self):
        """Load the model, which took 7 to 15 seconds on a Pi 400."""
        library = load_library("Parakeet", MODEL, [*FILES.values(), WEIGHTS])
        self.recognizer = library.OfflineRecognizer.from_transducer(
            **{name: str(MODEL / file) for name, file in FILES.items()}, num_threads=4, model_type="nemo_transducer")
