# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Post notes, to-dos and messages to a service, such as Discord.

Each item is saved before it is sent, and tried again later if that fails. An item can
be posted twice if the network drops just as the service accepts it, but none is lost.

A service is an object with a name, and two methods. discord_webhook.py is an example:

    check()       raises OSError if the service is not set up
    send(item)    raises OSError if it is worth trying again, or Refused if not
"""
import os
import sys
import threading
import time
from pathlib import Path

FOLDER = Path.home() / ".config" / "voice"
KINDS = ["todo", "note", "message"]
MAX_CHARS = 1500  # Discord allows 2000 in all
MAX_WAITING = 200
RETRY_S, LONGEST_RETRY_S = 60, 900


class Refused(Exception):
    """The service will never accept this item."""


class Outbox:
    def __init__(self, service, waiting_file: Path | None = None):
        self.service = service
        self.waiting_file = waiting_file or FOLDER / f"waiting-{service.name.lower()}"
        self.file_lock = threading.Lock()
        self.sending = threading.Lock()  # one at a time, so that the order is kept
        self.retrying = False

    def post(self, kind: str, text: str) -> str:
        """Save an item and try to send it. Returns the words to speak."""
        if kind not in KINDS:
            raise ValueError(f"kind must be one of {', '.join(KINDS)}")
        text = " ".join(str(text).split())
        if not 1 <= len(text) <= MAX_CHARS:
            raise ValueError(f"text must have 1 to {MAX_CHARS} characters")
        try:
            self.service.check()
        except OSError as error:
            print(f"{self.service.name} is not set up: {error}", file=sys.stderr, flush=True)
            return f"{self.service.name} isn't set up yet, so I didn't save that."
        text = text[0].upper() + text[1:]
        with self.file_lock:
            waiting = self._read()
            if len(waiting) >= MAX_WAITING:
                return f"Too many posts are waiting for {self.service.name}, so I didn't save that."
            self._write([*waiting, f"{kind}: {text}"])
        if not waiting and self.sending.acquire(blocking=False):
            try:
                self._send_first()
                return f"I posted that to {self.service.name}: {text}"
            except Refused as error:
                print(f"Post refused: {error}", file=sys.stderr, flush=True)
                return f"{self.service.name} refused that."
            except OSError as error:
                print(f"Post failed: {error}", file=sys.stderr, flush=True)
            finally:
                self.sending.release()
        self.resume()
        return f"I can't reach {self.service.name}, so I'll post it later: {text}"

    def resume(self) -> None:
        """Send what is waiting, in the background."""
        with self.file_lock:
            if self.retrying or not self._read():
                return
            self.retrying = True
        threading.Thread(target=self._retry, daemon=True).start()

    def _retry(self) -> None:
        wait = 1
        while True:
            time.sleep(wait)
            try:
                with self.sending:
                    self._send_first()
                wait = 1
            except Refused as error:
                print(f"Post refused: {error}", file=sys.stderr, flush=True)
            except Exception as error:
                wait = min(LONGEST_RETRY_S, max(RETRY_S, wait * 2))
                print(f"Post failed, trying again in {wait} s: {error}", file=sys.stderr, flush=True)
            with self.file_lock:
                try:
                    done = not self._read()
                except OSError:
                    done = False
                if done:
                    self.retrying = False
                    return

    def _send_first(self) -> None:
        """Send the oldest item, and forget it unless it is worth trying again."""
        with self.file_lock:
            waiting = self._read()
        if not waiting:
            return
        try:
            self.service.send(waiting[0])
        except Refused:
            self._forget_first()
            raise
        self._forget_first()
        print(f"Posted to {self.service.name}", flush=True)

    def _forget_first(self) -> None:
        with self.file_lock:
            self._write(self._read()[1:])

    def _read(self) -> list[str]:
        try:
            lines = self.waiting_file.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return []
        return [line for line in lines if line]  # items never hold a line break

    def _write(self, waiting: list[str]) -> None:
        """Replace the file in one step, so that a power cut leaves the old or the new."""
        self.waiting_file.parent.mkdir(parents=True, exist_ok=True)
        new = self.waiting_file.with_suffix(".new")
        with open(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as file:
            file.writelines(line + "\n" for line in waiting)
            file.flush()
            os.fsync(file.fileno())
        new.replace(self.waiting_file)
