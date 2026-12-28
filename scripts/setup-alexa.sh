#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Let the assistant ask Alexa: type in your product's IDs, approve the Pi in a browser, and check
# that Alexa answers. docs/alexa.md says where the IDs are, and what goes to Amazon.
# It needs a Pi with 1 GB of memory or more. Run scripts/deploy-program.sh first. Safe to run again.
# Usage: scripts/setup-alexa.sh [--check] user@host
# --check only tests what is set up already.
# The exit status is 0 only if every check passed, 3 if the Pi is too small, and 4 if only the
# spoken question failed.
set -euo pipefail
USAGE="Usage: scripts/setup-alexa.sh [--check] user@host, such as zap@sparky"
PI="" ACTION=--setup
for arg in "$@"; do
    case "$arg" in
        --check) ACTION=--check ;;
        -*) echo "Unknown option: $arg. $USAGE" >&2; exit 2 ;;
        *) if [ -n "$PI" ]; then echo "Give one Pi at a time." >&2; exit 2; fi; PI="$arg" ;;
    esac
done
if [ -z "$PI" ]; then echo "Which Pi? $USAGE" >&2; exit 2; fi

# The IDs are typed on the Pi, so they are never part of a command.
# On a small Pi, the program doesn't use Alexa.
MEDIUM_PI_MB=$(sed -n 's/^MEDIUM_PI_MB = \([0-9]*\).*/\1/p' "$(dirname "$0")/../voice/memory.py")
status=0
ssh -t "$PI" "memory=0
    { read -r _ memory _ < \"\${MEMORY_FILE:-/proc/meminfo}\"; } 2> /dev/null
    if [ \"\${memory:-0}\" -le $((MEDIUM_PI_MB * 1024)) ]; then
        echo 'Alexa needs a Pi with 1 GB of memory or more. The rest of the assistant works without it.'; exit 3; fi
    if [ ! -f voice/alexa.py ]; then echo 'Run scripts/deploy-program.sh $PI first.'; exit 1; fi
    if ! voice/venv/bin/python -c 'import h2.connection' 2> /dev/null; then
        echo 'The h2 package is missing. Run scripts/install-downloads.sh $PI first.'; exit 1; fi
    case \" \$(sox --help 2>&1) \" in *' mp3 '*) ;; *)
        echo 'The sox program cannot play MP3s yet. Install what it needs with scripts/install-system.sh first:'
        echo '  scp scripts/install-system.sh $PI:install-system.sh'
        echo '  ssh -t $PI \"sudo bash install-system.sh --packages-only\"'; exit 1 ;; esac
    voice/venv/bin/python voice/alexa.py $ACTION" || status=$?

restart() {
    echo "  ssh -t $PI 'sudo systemctl restart voice'"
}
case "$status" in
    0)
        echo "Alexa works. Try saying \"Ask Alexa what time it is\". Restart the service only if you also copied a new program:"
        restart ;;
    4)
        {
            echo "The login works and is saved, but the spoken question FAILED. The reason is above."
            echo "Once that is fixed, test it again:"
            echo "  scripts/setup-alexa.sh --check $PI"
        } >&2 ;;
    3)
        echo "Alexa was not set up on $PI." >&2 ;;
    255)
        echo "FAILED: the connection to $PI did not work, or was lost. Alexa may not be set up." >&2 ;;
    *)
        echo "FAILED: Alexa is not ready to use. The reason is above. Fix that, then run this again." >&2 ;;
esac
exit "$status"
