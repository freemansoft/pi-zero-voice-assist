#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# First set-up of a new Pi, from the Mac: copy your SSH key, install the packages,
# turn on the Voice HAT, and reboot. Safe to run again.
# Usage: scripts/prepare-pi.sh user@host
set -euo pipefail
case "$#:${1:-}" in
    1:[!-]*) PI="$1" ;;
    *) echo "Which Pi? Usage: scripts/prepare-pi.sh user@host, such as zap@sparky" >&2; exit 2 ;;
esac
cd "$(dirname "$0")/.."

# Skips a key that is already there. Asks for the Pi's password the first time.
ssh-copy-id "$PI"
scp scripts/install-system.sh "$PI:"
ssh -t "$PI" "sudo bash install-system.sh"

# The Voice HAT works after a reboot, which also ends the connection.
ssh -t "$PI" "sudo reboot" || true
echo "Rebooting. Wait about a minute before the next step: scripts/install-downloads.sh $PI"
