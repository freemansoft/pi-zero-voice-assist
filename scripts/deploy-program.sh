#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Copy the program (and whisper.cpp binaries, if built) to the Pi.
# Usage: scripts/deploy-program.sh [--restart] user@host
# --restart also restarts the service, which clears any timers.
set -euo pipefail
USAGE="Usage: scripts/deploy-program.sh [--restart] user@host, such as zap@sparky"
PI="" RESTART=""
for arg in "$@"; do
    case "$arg" in
        --restart) RESTART=1 ;;
        -*) echo "Unknown option: $arg. $USAGE" >&2; exit 2 ;;
        *) if [ -n "$PI" ]; then echo "Give one Pi at a time." >&2; exit 2; fi; PI="$arg" ;;
    esac
done
if [ -z "$PI" ]; then echo "Which Pi? $USAGE" >&2; exit 2; fi
cd "$(dirname "$0")/.."
ssh "$PI" 'mkdir -p voice/bin voice/models'
rsync -az --exclude __pycache__ voice/ scripts/check_button.py scripts/check_ears.py \
    scripts/bench_whisper.py scripts/wake_trial.py scripts/install-service.sh "$PI:voice/"
if [ -d build/pi ]; then rsync -az build/pi/ "$PI:voice/bin/"; fi
if [ -n "$RESTART" ]; then
    echo "Copied. Restarting the service..."
    ssh -t "$PI" "sudo systemctl restart voice"
    echo "Restarted."
    exit
fi
echo "Copied. To use it:"
echo "  as a service:  scripts/deploy-program.sh --restart $PI"
echo "  by hand:       ssh -t $PI 'voice/venv/bin/python voice/voice_loop.py'"
