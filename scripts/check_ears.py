#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Check the two servos that move the ears, while you build the head.

  center  holds both servos in the middle until you press Enter, so that you can fit the adapters
  4 or 2  moves the ear on that servo header of the HAT, back first
  both    moves both ears, as "Wiggle your ears" does

It also says if the Pi's voltage went too low. It can't tell if a servo is connected, so watch the ears.
"""
import argparse
import signal
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))  # on the Pi, they are in one folder
from ears import Ears  # noqa: E402

HEADERS = {"4": (0,), "2": (1,)}  # the channels on each servo header
LOW_NOW, LOW_SINCE_START = 1 << 0, 1 << 16


def power() -> int | None:
    """What the Pi says about its power, or None if it can't say."""
    try:
        answer = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=5)
        return int(answer.stdout.strip().partition("=")[2], 16)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def move(ears: Ears) -> int:
    before, low = power(), False
    ears.wiggle()
    moving = ears.reply_ended()
    while moving.is_alive():
        low = low or bool((power() or 0) & LOW_NOW)
        moving.join(0.1)
    after = power()
    if ears.failed:
        return 1  # it has said why
    if before is None or after is None:
        print("Done. This Pi can't say if its voltage was too low.")
    elif low or after & ~before & LOW_SINCE_START:
        print("The voltage went too low. Try a better power supply, or a second one for the servos.")
        return 1
    elif before & LOW_SINCE_START:
        print("Done. No low voltage was seen, but it was low before this. Restart the Pi for a surer check.")
    else:
        print("Done. The voltage was not too low.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["center", *HEADERS, "both"])
    what = parser.parse_args().what
    for number in (signal.SIGTERM, signal.SIGHUP):  # so that closing the terminal turns the signal off too
        signal.signal(number, lambda *_: sys.exit(1))

    ears = Ears(numbers=HEADERS.get(what, (0, 1)))
    if not ears.can_move():
        print("The ears can't move. They need a Pi with 1 GB of memory or more, and hardware PWM.\n"
              "To turn that on, run scripts/install-system.sh, then restart the Pi.", file=sys.stderr)
        return 1
    if what != "center":
        return move(ears)
    try:
        ears.hold_middle(lambda: input("Both servos are in the middle. Fit the adapters, then press Enter. "))
    except (KeyboardInterrupt, EOFError):
        print()
    except OSError as error:
        print(f"The ears failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
