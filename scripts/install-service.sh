#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Start the voice loop at boot. Run on the Pi: sudo bash voice/install-service.sh
# Options, which replace the ones from last time:
#   --no-local                      send the AI service everything, even what the Pi can answer by itself
#   --tts NAME                      speak with piper, rhvoice or flite. Without this, the memory size decides
#   --destination NAME              send what the Pi can't answer to gemini, openai or another, or local for nowhere.
#                                   Without this it asks you, or keeps the one from last time if there is no terminal
#   --stt NAME                      turn speech into text with whisper, whisper-base, whisper-tiny, whisper-small,
#                                   moonshine or parakeet. The last three need a Pi with 1 GB or more, and
#                                   parakeet needs 2 GB or more. Without this, the memory size decides
#   --wake-phrase NAME              listen for jarvis, nabu, mycroft or alexa
#   --no-wake-word                  only listen after a press of the button
# Safe to run again. "--print USER [OPTIONS]" only shows the service file.
set -euo pipefail
SERVICE=/etc/systemd/system/voice.service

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
            --no-wake-word|--no-local) shift ;;
            --tts)
                case "${2:-}" in
                    piper|rhvoice|flite) shift 2 ;;
                    *) echo "Give piper, rhvoice or flite after --tts" >&2; exit 1 ;;
                esac ;;
            --stt)
                case "${2:-}" in
                    whisper|whisper-base|whisper-tiny|whisper-small|moonshine|parakeet) shift 2 ;;
                    *) echo "Give whisper, whisper-base, whisper-tiny, whisper-small, moonshine or parakeet after --stt" >&2; exit 1 ;;
                esac ;;
            --destination|--wake-phrase)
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

as_user() { sudo -u "$SUDO_USER" "$@"; }

# Nothing would answer with both of these. The program refuses them too, but only once it starts.
check_someone_answers() {
    if [[ " $* " == *" --no-local "* && " $* " == *" --destination local "* ]]; then
        echo "--no-local needs an AI service. Nothing was changed." >&2
        exit 1
    fi
}

# The options in use now, if it is installed.
old_options() {
    if [ -f "$SERVICE" ]; then sed -n 's/^ExecStart=.*voice_loop\.py *//p' "$SERVICE"; fi
}

# The destination among some options, if any.
destination_in() {
    while [ $# -gt 0 ]; do
        if [ "$1" = --destination ]; then echo "${2:-}"; fi
        shift
    done
}

# Set destination by asking. Give the one in use now, if any.
ask_destination() {
    local now="$1" default="" openai="" answer number name
    local names=(gemini openai local) labels ready=(yes yes yes)
    if [ ! -s "$home/.config/voice/gemini.key" ]; then ready[0]=""; fi
    openai="$(as_user "$python" "$home/voice/openai_style.py" --show 2> /dev/null)" || ready[1]=""
    labels=("Gemini" "OpenAI-style${openai:+: $openai}" "None: only simple requests are answered")
    case "$now" in
        ""|gemini|openai|local) ;;
        *) names+=("$now"); labels+=("$now"); ready+=(yes) ;;
    esac
    echo "Which AI service should answer what the Pi can't?" >&2
    for number in "${!names[@]}"; do
        if [ -n "${ready[$number]}" ] && { [ -z "$default" ] || [ "${names[$number]}" = "$now" ]; }; then
            default=$((number + 1))
        fi
        name="${labels[$number]}"
        if [ -z "${ready[$number]}" ]; then name+="   (not set up)"; fi
        if [ "${names[$number]}" = "$now" ]; then name+="   (now)"; fi
        echo "  $((number + 1)). $name" >&2
    done
    while true; do
        printf 'Choose [%s]: ' "$default" >&2
        read -r answer || { echo "Nothing was changed." >&2; exit 1; }
        answer="${answer:-$default}"
        if ! [[ "$answer" =~ ^[1-9]$ ]] || [ "$answer" -gt "${#names[@]}" ]; then
            echo "Type a number from 1 to ${#names[@]}." >&2
        elif [ -n "${ready[$((answer - 1))]}" ]; then
            destination="${names[$((answer - 1))]}"
            return
        elif [ "$answer" = 1 ]; then
            echo "Run scripts/setup-gemini.sh on your computer first." >&2
        else
            echo "Run scripts/setup-openai.sh on your computer first." >&2
        fi
    done
}

is_terminal() { [ -t 0 ]; }

# Set destination to the one to add to these options, or to nothing.
choose_destination() {
    destination=""
    if [ -n "$(destination_in "$@")" ]; then return; fi
    # shellcheck disable=SC2046  # they are plain words
    destination="$(destination_in $(old_options))"
    if [ -z "$destination" ] && [ -f "$SERVICE" ]; then destination=gemini; fi  # which is what it uses if not told
    if is_terminal; then ask_destination "$destination"; fi
}

# The tests only want the functions.
if [ "${BASH_SOURCE[0]}" != "$0" ]; then return; fi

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
before="$(old_options)"
choose_destination "$@"
if [ -n "$destination" ]; then set -- "$@" --destination "$destination"; fi
check_someone_answers "$@"
# Let the program check them too, so that a wrong name doesn't stop the service.
as_user "$python" "$home/voice/voice_loop.py" "$@" --help > /dev/null
if [ -f "$SERVICE" ] && [ "$before" != "$*" ]; then
    echo "Options before: ${before:-none}"
    echo "Options now:    ${*:-none}"
fi

unit "$SUDO_USER" "$@" > "$SERVICE"
systemctl daemon-reload
systemctl enable voice.service
systemctl restart voice.service
sleep 5
systemctl --no-pager --lines=5 status voice.service
