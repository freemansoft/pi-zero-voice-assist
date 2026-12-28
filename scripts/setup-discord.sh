#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Save the address of a Discord webhook on the Pi, and post a test message.
# docs/setup-discord.md shows how to get it. Run scripts/deploy-program.sh first. Run this again to change the address.
# Usage: scripts/setup-discord.sh user@host
set -euo pipefail
case "$#:${1:-}" in
    1:[!-]*) PI="$1" ;;
    *) echo "Which Pi? Usage: scripts/setup-discord.sh user@host, such as zap@sparky" >&2; exit 2 ;;
esac
echo "In Discord: Edit Channel > Integrations > Webhooks > New Webhook > Copy Webhook URL."
echo "Paste it here. It will not be shown, because anyone who has it can post to the channel."
ssh -t "$PI" 'read -rsp "Webhook URL: " url; echo
    case "$url" in
        https://discord.com/api/webhooks/*|https://discordapp.com/api/webhooks/*) ;;
        *) echo "That is not a Discord webhook URL. Nothing was changed."; exit 1 ;;
    esac
    mkdir -p ~/.config/voice && (umask 077; printf %s "$url" > ~/.config/voice/discord) &&
    python3 voice/discord_webhook.py --test'
