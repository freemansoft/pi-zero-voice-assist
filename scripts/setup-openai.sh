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
cat <<'END'
This works with any AI service that has an OpenAI-style address, in the cloud or on your network.
It asks for an address, one or more models, and a key if the service needs one.

  If you use Groq:
    Address: https://api.groq.com/openai/v1
    Models:  choose from https://console.groq.com/docs/models
    Key:     create one at https://console.groq.com/keys

  If you use Ollama on your Mac:
    Address: http://your-mac.local:11434/v1, with your Mac's name
    Models:  choose from what "ollama list" shows
    Key:     none, so press Return

For OpenAI and others, see "Set it up" in docs/openai.md.
END
echo "A key works like a password, so it will not be shown."
ssh -t "$PI" "if [ ! -f voice/ai_setup.py ]; then echo 'Run scripts/deploy-program.sh $PI first.'; exit 1; fi
    python3 voice/openai_style.py --setup"
echo "To use it:"
echo "  ssh -t $PI 'sudo bash voice/install-service.sh --destination openai'"
