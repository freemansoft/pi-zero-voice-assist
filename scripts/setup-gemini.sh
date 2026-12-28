#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Use Google's Gemini: save its key on the Pi, and check it. docs/gemini.md says how to get one.
# Run scripts/deploy-program.sh first. Safe to run again.
# Usage: scripts/setup-gemini.sh user@host
set -euo pipefail
case "$#:${1:-}" in
    1:[!-]*) PI="$1" ;;
    *) echo "Which Pi? Usage: scripts/setup-gemini.sh user@host, such as zap@sparky" >&2; exit 2 ;;
esac
echo "Create a key at https://aistudio.google.com/apikey"
echo "A key works like a password, so it will not be shown."
ssh -t "$PI" "if [ ! -f voice/ai_setup.py ]; then echo 'Run scripts/deploy-program.sh $PI first.'; exit 1; fi
    python3 voice/gemini.py --setup"
echo "To use it:"
echo "  ssh -t $PI 'sudo bash voice/install-service.sh --destination gemini'"
