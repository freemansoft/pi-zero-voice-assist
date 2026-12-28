# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""How big the Pi is, which decides its defaults. The README's Memory section lists them.

This is the only place that defines the limits. The scripts on the Mac read them from here.
scripts/install-system.sh runs on the Pi before this file is there, so it has its own copy
of the first, which a test compares.
"""
from pathlib import Path

# A Pi is medium or large if Linux reports more memory than this. That is always less than the
# Pi has: 415 MB of 512 MB, and 904 MB of 1 GB. So each limit is well below the next size of Pi.
MEDIUM_PI_MB = 512  # a Pi with 1 GB: Piper, Alexa and the ears
LARGE_PI_MB = 1536  # a Pi with 2 GB or more: Parakeet too

MEMORY_FILE = Path("/proc/meminfo")


def size() -> str:
    """small, medium or large. It is small if that is unknown."""
    try:
        reported = dict(line.split(":") for line in MEMORY_FILE.read_text().splitlines())
        kilobytes = int(reported["MemTotal"].split()[0])
    except (OSError, KeyError, ValueError):
        return "small"
    return "large" if kilobytes > LARGE_PI_MB * 1024 else "medium" if kilobytes > MEDIUM_PI_MB * 1024 else "small"


def small() -> bool:
    return size() == "small"


def large() -> bool:
    return size() == "large"
