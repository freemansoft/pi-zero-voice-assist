# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Speech to text with Moonshine, in place of Whisper.

On a Pi Zero 2 W it is almost three times as fast as Whisper base, because its time
depends on the length of the recording. It makes a few more mistakes in short
requests, and needs about twice the memory, so voice_loop.py only uses it on a Pi with
1 GB or more.

It runs inside this program. It has the same methods as Whisper in voice_loop.py.
"""
import array
import io
import wave
from pathlib import Path

MODEL = Path.home() / "voice" / "models" / "moonshine-base-en"
FILES = {"encoder": "encoder_model.ort", "decoder": "decoder_model_merged.ort", "tokens": "tokens.txt"}


def size_mb() -> int:
    return round(sum((MODEL / file).stat().st_size for file in FILES.values()) / 10**6)


def load_library(name: str, model: Path, files):
    """sherpa_onnx, once it and the model's files are known to be there."""
    try:
        import sherpa_onnx
    except ImportError as error:
        raise RuntimeError(f"{name} is not installed ({error}). Run scripts/install-downloads.sh USER@HOST {name.lower()} on the Mac.") from error
    if missing := [file for file in files if not (model / file).exists()]:
        raise RuntimeError(f"{name} model not found: {', '.join(missing)}. "
                           f"Run scripts/install-downloads.sh USER@HOST {name.lower()} on the Mac.")
    return sherpa_onnx


class Moonshine:
    def __init__(self):
        """Load the model, which takes about 20 seconds on a Pi Zero 2 W."""
        library = load_library("Moonshine", MODEL, FILES.values())
        self.recognizer = library.OfflineRecognizer.from_moonshine_v2(
            **{name: str(MODEL / file) for name, file in FILES.items()}, num_threads=4)

    def wait_ready(self) -> None:
        """It is ready once it has been made."""

    def check_running(self) -> None:
        """It can't stop without the program."""

    def transcribe(self, wav: bytes) -> str:
        with wave.open(io.BytesIO(wav)) as file:
            rate, samples = file.getframerate(), array.array("h", file.readframes(file.getnframes()))
        stream = self.recognizer.create_stream()
        stream.accept_waveform(rate, [sample / 32768 for sample in samples])
        self.recognizer.decode_stream(stream)
        return stream.result.text

    def stop(self) -> None:
        """Nothing to stop."""
