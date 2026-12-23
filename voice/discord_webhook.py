# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Send items to a Discord channel, through a webhook. outbox.py does the rest.

    python3 discord_webhook.py --test     # post a test message, to check the set-up

The webhook's address works like a password for the channel, so it is never printed.
"""
import http.client
import json
import sys
from pathlib import Path
from urllib.parse import SplitResult, urlsplit

from net import Connection
from outbox import FOLDER, Refused

URL_FILE = FOLDER / "discord"
HOSTS = ("discord.com", "discordapp.com")
TIMEOUT_S = 5


class Discord:
    name = "Discord"

    def __init__(self, url_file: Path = URL_FILE):
        self.url_file = url_file

    def check(self) -> SplitResult:
        """The webhook's address. Raises OSError if there is none, or it is not one."""
        url = urlsplit(self.url_file.read_text(encoding="utf-8").strip())
        if url.scheme != "https" or url.netloc not in HOSTS or not url.path.startswith("/api/webhooks/"):
            raise OSError("the saved address is not a Discord webhook")
        return url

    def send(self, item: str) -> None:
        """Post one item. Raises Refused, or OSError if it is worth trying again."""
        url = self.check()
        connection = Connection(url.netloc, timeout=TIMEOUT_S)
        # Without allowed_mentions, saying "at everyone" could notify the whole server.
        body = json.dumps({"content": item, "allowed_mentions": {"parse": []}}).encode()
        try:
            connection.request("POST", url.path, body,
                               {"Content-Type": "application/json", "User-Agent": "VoiceAssistant/1.0"})
            response = connection.getresponse()
            reply = response.read()
        except http.client.HTTPException as error:
            raise OSError(repr(error)) from error
        finally:
            connection.close()
        if response.status == 400:
            raise Refused(f"Discord answered 400: {reply[:200]!r}")
        if not 200 <= response.status < 300:
            raise OSError(f"Discord answered {response.status}: {reply[:200]!r}")


if __name__ == "__main__":
    if sys.argv[1:] != ["--test"]:
        sys.exit(__doc__)
    try:
        Discord().send("message: Your voice assistant can post here.")
    except (OSError, Refused) as error:
        sys.exit(f"It did not work: {error}")
    print("Posted a test message.")
