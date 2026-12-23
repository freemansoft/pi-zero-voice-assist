#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Check the AIY Voice HAT v1 button (GPIO 23) and its LED (GPIO 25).

The LED blinks three times, then follows the button for up to 30 seconds.
Exits 0 after three presses, 1 if they were not seen in time.
"""
import sys
import time

from gpiozero import LED, Button

BUTTON_PIN = 23
LED_PIN = 25
PRESSES = 3
TIMEOUT_S = 30


def main() -> int:
    led = LED(LED_PIN)
    button = Button(BUTTON_PIN, pull_up=True, bounce_time=0.02)

    print("The LED should blink three times.", flush=True)
    led.blink(on_time=0.3, off_time=0.3, n=3, background=False)

    if button.is_pressed:
        print("The button already reads as pressed. Check its cable.")
        return 1

    print(f"Press the button {PRESSES} times. The LED lights while it is held.", flush=True)
    deadline = time.monotonic() + TIMEOUT_S
    for count in range(1, PRESSES + 1):
        if not button.wait_for_press(timeout=max(0, deadline - time.monotonic())):
            print(f"Timed out after {count - 1} of {PRESSES} presses.")
            return 1
        led.on()
        started = time.monotonic()
        button.wait_for_release(timeout=10)
        led.off()
        print(f"Press {count}: held {time.monotonic() - started:.2f} s", flush=True)

    print("Button works.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
