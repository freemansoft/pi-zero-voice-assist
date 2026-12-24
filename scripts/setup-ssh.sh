#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# First set-up of a new Pi, from the Mac: copy your SSH key, install the packages,
# turn on the Voice HAT, save the Gemini key, and reboot. Safe to run again.
# Usage: scripts/setup-ssh.sh [user@host]
set -euo pipefail
PI="${1:-zap@sparky}"
cd "$(dirname "$0")/.."

# Skips a key that is already there. Asks for the Pi's password the first time.
ssh-copy-id "$PI"
scp scripts/setup-pi.sh "$PI:"
ssh -t "$PI" "sudo bash setup-pi.sh"

# Optional: create a key at https://aistudio.google.com/apikey first. Without one, only
# simple requests work, and nothing goes to Google. scripts/setup-openai.sh sets up
# another AI service instead.
if ssh "$PI" 'test -s ~/.config/voice/gemini.key'; then
    echo "The Gemini key is already saved."
else
    ssh -t "$PI" 'read -rsp "Gemini key, or Return for none: " k; echo
        if [ -z "$k" ]; then echo "No key saved. Only simple requests will work."; exit 0; fi
        mkdir -p ~/.config/voice && (umask 077; printf %s "$k" > ~/.config/voice/gemini.key) && echo "Saved."'
fi

# The Voice HAT works after a reboot, which also ends the connection.
ssh -t "$PI" "sudo reboot" || true
echo "Rebooting. Wait about a minute before the next step."
