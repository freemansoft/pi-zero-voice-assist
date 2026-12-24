# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Asks another model when one is slow, busy or over its limit. Knows no service's format."""
import queue
import threading
import time


def ready(models: list, resting: dict) -> list:
    """The models to ask now. resting says when each one over its limit can be used again."""
    return [m for m in models if resting.get(m, 0) <= time.monotonic()] or models


def first_answer(attempts: list, hopeless, wait: float | None = None) -> tuple:
    """Run the attempts until one gives a good result, and return that.

    A result is a status and a reply, and 200 is good. The next one starts at once if
    one fails, or if there has been no result after the wait, if any. Earlier ones carry
    on, and only the winner is used, so a tool never runs twice.

    hopeless(result or exception) says if no other model could do better.
    """
    results = queue.Queue()

    def run(attempt):
        try:
            results.put(attempt())
        except Exception as error:
            results.put(error)

    attempts = list(attempts)
    failure = None
    running = 0
    start = True
    while True:
        if start:
            threading.Thread(target=run, args=(attempts.pop(0),), daemon=True).start()
            running += 1
            start = False
        try:
            result = results.get(timeout=wait if attempts else None)
        except queue.Empty:
            start = True
            continue
        running -= 1
        if not isinstance(result, Exception) and result[0] == 200:
            return result
        failure = result
        if hopeless(result):
            attempts = []
        if attempts:
            start = True
        elif not running:
            if isinstance(failure, Exception):
                raise failure
            return failure
