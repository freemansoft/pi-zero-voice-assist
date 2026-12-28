#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Let the assistant read the Discord channel: save a bot's token on the Pi, add the bot
# to your server, and check it. docs/setup-discord.md shows how to make the bot.
# Run scripts/deploy-program.sh and scripts/setup-discord.sh first. Safe to run again.
# Usage: scripts/setup-discord-reading.sh user@host
set -euo pipefail
case "$#:${1:-}" in
    1:[!-]*) PI="$1" ;;
    *) echo "Which Pi? Usage: scripts/setup-discord-reading.sh user@host, such as zap@sparky" >&2; exit 2 ;;
esac
echo "Make a bot at https://discord.com/developers/applications, and on its Bot page:"
echo "  1. Turn on Message Content Intent, and save."
echo "  2. Click Reset Token, and copy the token."
echo "Paste it here. It will not be shown, because it works like a password."
ssh -t "$PI" 'if ! [ -s ~/.config/voice/discord ]; then
        echo "Run scripts/setup-discord.sh first. Nothing was changed."; exit 1
    fi
    if [ -s ~/.config/voice/discord-bot ]; then echo "Press Return to keep the saved token."; fi
    read -rsp "Bot token: " token; echo
    if [ -n "$token" ]; then
        (umask 077; printf %s "$token" > ~/.config/voice/discord-bot)
    elif ! [ -s ~/.config/voice/discord-bot ]; then
        echo "No token. Nothing was changed."; exit 1
    fi
    link="$(python3 voice/discord_reader.py --invite)" || exit 1
    echo "Open this in a browser, and add the bot to your server:"
    echo "  $link"
    echo "If the channel is private, also add the bot in Edit Channel > Permissions."
    read -rp "Press Return when that is done. " _
    python3 voice/discord_reader.py --check'
