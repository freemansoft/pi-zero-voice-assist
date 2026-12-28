# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Two servos that move the ears, on the Voice HAT's servo headers 4 and 2.

They need a Pi with 1 GB of memory or more, and hardware PWM, which scripts/install-system.sh turns on. See docs/hardware-tools.md.
"""
import atexit
import os
import sys
import threading
import time
from pathlib import Path

from speech import small_system

CHIP = Path("/sys/class/pwm/pwmchip0")
# For each channel, the way that a longer pulse turns the ear: 1 is forward, -1 is back. The
# servos face opposite ways. Channel 0 is GPIO 12 (servo 4), and channel 1 is GPIO 13 (servo 2).
DIRECTIONS = (-1, 1)
PERIOD_US, MIDDLE_US = 20_000, 1500
QUARTER_US = 900  # how much longer or shorter a pulse is for a quarter turn, which is the furthest to go
QUARTER_S = 0.5  # how long a quarter turn takes
STEP_S = 0.02
SETTLE_S = 0.3  # to reach the middle before and after
# Where the ears go in turn: -1 is a quarter turn back, 0 is the middle and 1 is a quarter turn forward.
WIGGLE = (-0.5, 0.5, -0.5, 0.5, 0)


class Ears:
    def __init__(self, chip: Path = CHIP, numbers: tuple = (0, 1)):
        """`numbers` are the channels to move. scripts/check_ears.py moves one at a time."""
        self.chip = chip
        self.channels = {number: chip / f"pwm{number}" for number in numbers}
        self.wanted = False  # whether to wiggle after this reply
        self.moving = threading.Lock()
        self.failed = False  # whether the last move did

    def can_move(self) -> bool:
        """Whether this Pi is big enough and has hardware PWM. It can't tell if servos are connected."""
        return (self.chip / "export").exists() and not small_system()

    def wiggle(self) -> bool:
        """Wiggle once the reply has been spoken. False if they can't move.

        Not at once: moving while the voice was made ready pulled a Pi 3's voltage too low.
        """
        self.wanted = self.can_move()
        return self.wanted

    def reply_ended(self, stopped: bool = False) -> threading.Thread | None:
        """Start to move, if that was asked for. If the user stopped the reply, that stops this too."""
        wanted, self.wanted = self.wanted, False
        if not wanted or stopped or not self.moving.acquire(blocking=False):
            return None
        thread = threading.Thread(target=self._move, args=(WIGGLE,), daemon=True)
        thread.start()
        return thread

    def hold_middle(self, wait) -> None:
        """Hold the ears in the middle until `wait` returns. This is for fitting them."""
        try:
            self._on()
            wait()
        finally:
            self._off()

    def _move(self, places) -> None:
        atexit.register(self._off)  # so that the program can't leave a signal on
        self.failed = False
        try:
            self._on()
            at = 0
            for place in places:
                steps = max(1, round(abs(place - at) * QUARTER_S / STEP_S))
                for step in range(1, steps + 1):
                    self._place(at + (place - at) * step / steps)
                    time.sleep(STEP_S)
                at = place
            time.sleep(SETTLE_S)
        except OSError as error:
            self.failed = True
            print(f"The ears failed: {error}", file=sys.stderr, flush=True)
        finally:
            self._off()  # so that they are quiet, and use no power
            atexit.unregister(self._off)
            self.moving.release()

    def _on(self) -> None:
        for number, channel in self.channels.items():
            if not channel.exists():
                self._write(self.chip / "export", number)
            give_up = time.monotonic() + 2
            while not os.access(channel / "enable", os.W_OK):  # the system takes a moment to allow it
                if time.monotonic() > give_up:
                    raise OSError(f"{channel} can't be used")
                time.sleep(0.05)
            self._write(channel / "period", PERIOD_US * 1000)
        self._place(0)
        for channel in self.channels.values():
            self._write(channel / "enable", 1)
        time.sleep(SETTLE_S)

    def _place(self, place: float) -> None:
        for number, channel in self.channels.items():
            self._write(channel / "duty_cycle", round((MIDDLE_US + DIRECTIONS[number] * place * QUARTER_US) * 1000))

    def _off(self) -> None:
        for channel in self.channels.values():
            try:
                self._write(channel / "enable", 0)
            except OSError:
                pass  # it was never on

    @staticmethod
    def _write(file: Path, value: int) -> None:
        file.write_text(str(value))
