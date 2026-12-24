#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Start the voice loop at boot. Run on the Pi: sudo bash voice/install-service.sh
# Options, which replace the ones from last time:
#   --piper, --rhvoice or --flite   use this voice, whatever the memory size
#   --destination NAME              use something other than Gemini, such as local (nothing goes to Google)
#   --whisper base or tiny          turn speech into text accurately, or quickly
#   --moonshine                     turn speech into text with Moonshine: quicker, but needs more than 512 MB of memory
#   --wake-phrase NAME              listen for jarvis, nabu, mycroft or alexa
#   --no-wake-word                  only listen after a press of the button
# Safe to run again. "--print USER [OPTIONS]" only shows the service file.
set -euo pipefail

# Set home and python for the user.
find_program() {
    home="$(getent passwd "$1" | cut -d: -f6)"
    python=/usr/bin/python3
    # The environment with the wake word detector, if it is installed.
    if [ -x "$home/voice/venv/bin/python" ]; then python="$home/voice/venv/bin/python"; fi
}

# Only allow options that suit a service, with plain names.
check_options() {
    while [ $# -gt 0 ]; do
        case "$1" in
            --piper|--rhvoice|--flite|--moonshine|--no-wake-word) shift ;;
            --destination|--wake-phrase|--whisper)
                [[ "${2:-}" =~ ^[A-Za-z0-9_][A-Za-z0-9_-]*$ ]] || { echo "Give a name after $1" >&2; exit 1; }
                shift 2 ;;
            *) echo "Unknown option: $1" >&2; exit 1 ;;
        esac
    done
}

unit() {
    local user="$1"
    shift
    cat <<UNIT
[Unit]
Description=Voice assistant
After=sound.target
# Give up after 5 failed starts in 5 minutes, for example if whisper-server cannot start.
StartLimitIntervalSec=300
StartLimitBurst=5

[Service]
User=$user
WorkingDirectory=$home
Environment=PYTHONUNBUFFERED=1
ExecStart=$python $home/voice/voice_loop.py${*:+ $*}
Restart=always
RestartSec=5
TimeoutStopSec=15

[Install]
WantedBy=multi-user.target
UNIT
}

if [ "${1:-}" = "--print" ]; then
    user="${2:?give a user name}"
    shift 2
    check_options "$@"
    find_program "$user"
    unit "$user" "$@"
    exit 0
fi
check_options "$@"
if [ "$(id -u)" -ne 0 ] || [ -z "${SUDO_USER:-}" ] || [ "$SUDO_USER" = root ]; then
    echo "Run this with sudo from your normal account." >&2
    exit 1
fi

find_program "$SUDO_USER"
# Let the program check them too, so that a wrong name doesn't stop the service.
sudo -u "$SUDO_USER" "$python" "$home/voice/voice_loop.py" "$@" --help > /dev/null

unit "$SUDO_USER" "$@" > /etc/systemd/system/voice.service
systemctl daemon-reload
systemctl enable voice.service
systemctl restart voice.service
sleep 5
systemctl --no-pager --lines=5 status voice.service
