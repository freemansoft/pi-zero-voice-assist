# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Volume. The Voice HAT has no volume control, so the audio itself is scaled."""
import array
from pathlib import Path

FILE = Path.home() / ".config" / "voice" / "volume"
LOWEST, NORMAL, STEP = 10, 40, 15  # percent
UNCHANGED = 70  # where the speech is played as it was made; NORMAL is 12 dB quieter
KNEE = 20000  # when louder than UNCHANGED, samples above this are squeezed, not cut off


class Volume:
    """A level from LOWEST to 100 percent, remembered after a restart.

    It never reaches 0, because a silent assistant could not be told apart from
    a broken one, and timers would go unheard.
    """

    def __init__(self, file: Path = FILE):
        self.file = file
        try:
            self.percent = min(100, max(LOWEST, int(file.read_text())))
        except (OSError, ValueError):
            self.percent = NORMAL

    def set(self, percent: int) -> None:
        self.percent = min(100, max(LOWEST, percent))
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            self.file.write_text(str(self.percent))
        except OSError as error:  # it still applies until the program stops
            print(f"Could not save the volume: {error}", flush=True)

    @property
    def gain(self) -> float:
        """From -24 dB at LOWEST, through 0 dB at UNCHANGED, to +6 dB at 100."""
        steps = self.percent - UNCHANGED
        return 10 ** (steps * (0.4 if steps < 0 else 0.2) / 20)

    def apply(self, pcm: bytes) -> bytes:
        """Scale 16-bit samples."""
        gain = self.gain
        if gain == 1:
            return pcm
        samples = array.array("h", pcm[:len(pcm) // 2 * 2])
        if gain < 1:
            return array.array("h", (int(s * gain) for s in samples)).tobytes()
        squeeze = (32767 - KNEE) / (gain * 32768 - KNEE)

        def louder(sample):
            size = abs(sample) * gain
            if size > KNEE:
                size = KNEE + (size - KNEE) * squeeze
            return int(size) if sample >= 0 else -int(size)
        return array.array("h", map(louder, samples)).tobytes()
