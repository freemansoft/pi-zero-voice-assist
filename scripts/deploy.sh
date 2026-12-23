#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Copy the program (and whisper.cpp binaries, if built) to the Pi.
# Usage: scripts/deploy.sh [user@host]
set -euo pipefail
PI="${1:-zap@sparky}"
cd "$(dirname "$0")/.."
ssh "$PI" 'mkdir -p voice/bin voice/models'
rsync -az --exclude __pycache__ voice/ scripts/check_button.py scripts/bench_whisper.py \
    scripts/wake_trial.py scripts/install-service.sh "$PI:voice/"
if [ -d build/pi ]; then rsync -az build/pi/ "$PI:voice/bin/"; fi
echo "Copied. To use it:"
echo "  as a service:  ssh -t $PI 'sudo systemctl restart voice'"
echo "  by hand:       ssh -t $PI 'voice/venv/bin/python voice/voice_loop.py'"
