#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Use an AI service with an OpenAI-style address in place of Gemini: save its address,
# models and key on the Pi, and check them. docs/openai.md has examples.
# Run scripts/deploy-program.sh first. Safe to run again.
# Usage: scripts/setup-openai.sh user@host
set -euo pipefail
case "$#:${1:-}" in
    1:[!-]*) PI="$1" ;;
    *) echo "Which Pi? Usage: scripts/setup-openai.sh user@host, such as zap@sparky" >&2; exit 2 ;;
esac
echo "A key works like a password, so it will not be shown."
ssh -t "$PI" "if [ ! -f voice/ai_setup.py ]; then echo 'Run scripts/deploy-program.sh $PI first.'; exit 1; fi
    python3 voice/openai_style.py --setup"
echo "To use it:"
echo "  ssh -t $PI 'sudo bash voice/install-service.sh --destination openai'"
