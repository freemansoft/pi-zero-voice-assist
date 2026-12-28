# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Read the latest posts in the Discord channel, through a bot. Nothing is saved.

    python3 discord_reader.py --invite    # print the address that adds the bot to a server
    python3 discord_reader.py --check     # check the set-up, without showing any posts

The channel is the one that discord_webhook.py posts to. The bot's token works like a
password, so it is never printed, and only sent to discord.com.
"""
import http.client
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import discord_webhook
from net import Connection
from outbox import FOLDER, KINDS
from whoami import NUMBERS

TOKEN_FILE = FOLDER / "discord-bot"
HOST = "discord.com"
API = "/api/v10"
TIMEOUT_S = 5
PAGE = 100  # the most that Discord sends at once
MAX_PAGES = 5
MAX_CHARS = 200  # of one post, because longer is tiring to hear
WRITTEN = (0, 19)  # posts and replies, not notices such as "Sam joined"
DONE = {"✅", "☑", "✔"}
READ_CONTENT = 1 << 18 | 1 << 19  # the bot has the Message Content Intent
VIEW_AND_READ_HISTORY = 1 << 10 | 1 << 16


class Problem(Exception):
    """Something the user has to put right. The message is fit to be read out."""


@dataclass
class Post:
    kind: str
    text: str
    senders: tuple[str, ...] = ()  # the names of whoever posted it, as name_key() gives them


def name_key(name: str) -> str:
    """The same for "sparky2", "Sparky-2" and "sparky two"."""
    words = re.findall(r"[^\W_]+", name.lower())
    if len(words) > 1:
        words[-1] = NUMBERS.get(words[-1], words[-1])
    return "".join(words)


def parse(message: dict) -> Post | None:
    """A post, or None for a notice, an empty post or something that is done."""
    text = " ".join((message.get("content") or "").split())
    if message.get("type") not in WRITTEN or not text:
        return None
    marks = {(r.get("emoji") or {}).get("name") or "" for r in message.get("reactions") or []}
    if DONE & {mark.rstrip("\ufe0f") for mark in marks} or re.fullmatch(r"(?:\w+: ?)?~~.*~~", text):
        return None
    tag, colon, rest = text.partition(":")
    # What people and bots write has no tag, so it counts as a message.
    kind, text = (tag.lower(), rest.strip()) if colon and tag.lower() in KINDS else ("message", text)
    text = re.sub(r"https?://\S+", "a link", text).replace("~~", "")
    text = re.sub(r"<a?:(\w+):\d+>", r"\1", re.sub(r"<@[!&]?\d+>", "someone", re.sub(r"<#\d+>", "a channel", text)))
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS].rsplit(" ", 1)[0] + ", and more"
    # A webhook's post has the name it was sent with. People can have a display name too.
    author = message.get("author") or {}
    senders = tuple(name_key(name) for name in (author.get("username"), author.get("global_name")) if name)
    return Post(kind, text, senders) if text else None


class Reader:
    def __init__(self, token_file: Path = TOKEN_FILE, webhook: discord_webhook.Discord | None = None):
        self.token_file = token_file
        self.webhook = webhook or discord_webhook.Discord()

    def latest(self, count: int, kind: str | None = None, sender: str | None = None) -> list[Post]:
        """Up to count posts, newest first. Raises Problem, or OSError if Discord can't be reached."""
        found, before, hidden = [], "", False
        connection = Connection(HOST, timeout=TIMEOUT_S)
        try:
            channel = self.webhook_facts(connection)["channel_id"]
            for _ in range(MAX_PAGES):
                page = self.get(connection, f"/channels/{channel}/messages?limit={PAGE}{before}")
                hidden = hidden or any(self.is_hidden(m) for m in page)
                found += [p for p in map(parse, page) if p and kind in (None, p.kind)
                          and (sender is None or name_key(sender) in p.senders)]
                if len(found) >= count or len(page) < PAGE:
                    break
                before = f"&before={page[-1]['id']}"
        finally:
            connection.close()
        if hidden and not found:
            raise Problem("Discord is hiding the words from me. Turn on the bot's Message Content Intent.")
        return found[:count]

    @staticmethod
    def is_hidden(message: dict) -> bool:
        """Without the intent, everything in a post is empty."""
        return message.get("type") in WRITTEN and not any(
            message.get(part) for part in ("content", "embeds", "attachments", "components", "poll", "sticker_items",
                                           "message_snapshots"))

    def webhook_facts(self, connection) -> dict:
        """The webhook knows its channel, so nobody has to look that up."""
        try:
            path = self.webhook.check().path
        except OSError as error:
            raise Problem("Discord isn't set up yet.") from error
        facts = self.request(connection, path, {})
        if not facts.get("channel_id"):
            raise Problem("The Discord webhook has no channel.")
        return facts

    def get(self, connection, path: str):
        try:
            token = self.token_file.read_text(encoding="utf-8").strip()
        except OSError:
            token = ""
        if not re.fullmatch(r"[\w.-]+", token, re.ASCII):
            raise Problem("Reading from Discord isn't set up yet. It needs a bot.")
        return self.request(connection, API + path, {"Authorization": f"Bot {token}"})

    @staticmethod
    def request(connection, path: str, headers: dict):
        # Discord wants this form of name from bots.
        headers = {"User-Agent": "DiscordBot (voice-assistant, 1.0)", **headers}
        try:
            connection.request("GET", path, headers=headers)
            response = connection.getresponse()
            reply = response.read()
        except http.client.HTTPException as error:
            raise OSError(repr(error)) from error
        if response.status == 200:
            try:
                return json.loads(reply)
            except ValueError as error:
                raise OSError("Discord sent something that is not JSON") from error
        print(f"Discord answered {response.status}: {reply[:200]!r}", file=sys.stderr, flush=True)
        if response.status == 401:
            raise Problem("Discord didn't accept the bot's token.")
        if response.status == 403:
            raise Problem("The bot isn't allowed to read that channel.")
        if response.status == 404:
            raise Problem("Discord can't find that webhook or channel.")
        raise OSError(f"Discord answered {response.status}")

    def reach(self) -> None:
        """Check the webhook, and the bot if there is one, without posting or reading. Raises as latest() does."""
        connection = Connection(HOST, timeout=TIMEOUT_S)
        try:
            channel = self.webhook_facts(connection)["channel_id"]
            if self.token_file.exists():
                self.get(connection, f"/channels/{channel}")
        finally:
            connection.close()

    def invite(self) -> str:
        """The address that adds the bot to the webhook's server. It holds no secrets."""
        connection = Connection(HOST, timeout=TIMEOUT_S)
        try:
            server = self.webhook_facts(connection).get("guild_id")
            bot = self.get(connection, "/applications/@me")
        finally:
            connection.close()
        return (f"https://{HOST}/oauth2/authorize?client_id={bot['id']}&scope=bot&permissions={VIEW_AND_READ_HISTORY}"
                + (f"&guild_id={server}" if server else ""))

    def check(self) -> str:
        connection = Connection(HOST, timeout=TIMEOUT_S)
        try:
            bot = self.get(connection, "/applications/@me")
            if not (bot.get("flags") or 0) & READ_CONTENT:
                raise Problem("Turn on Message Content Intent, on the bot's page in the Developer Portal.")
        finally:
            connection.close()
        if not self.latest(1):
            return ("The bot can open the channel, but found nothing to read. Unless the channel is empty, "
                    "give the bot the Read Message History permission.")
        return "The bot can read the channel."


if __name__ == "__main__":
    actions = {"--invite": Reader.invite, "--check": Reader.check}
    if len(sys.argv) != 2 or sys.argv[1] not in actions:
        sys.exit(__doc__)
    try:
        print(actions[sys.argv[1]](Reader()))
    except (OSError, Problem) as problem:
        sys.exit(f"It did not work: {problem}")
