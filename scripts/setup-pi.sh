#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Prepare a Raspberry Pi Zero 2 W for the Google AIY Voice HAT v1.
# Run on the Pi with sudo. Safe to run more than once. Reboot afterwards.
#
#   sudo bash setup-pi.sh                 # config.txt and packages
#   sudo bash setup-pi.sh --packages-only # for a Pi without the Voice HAT
#   bash setup-pi.sh --config-only FILE   # only edit FILE (for testing)
set -euo pipefail

OVERLAY="dtoverlay=googlevoicehat-soundcard"
# The last line is for you to use. The others are needed; some come with the system.
PACKAGES=(alsa-utils rsync libgomp1 sox flite rhvoice rhvoice-english
    python3-venv python3-gpiozero python3-lgpio
    git vim tmux)

configure_audio() {
    local config="$1"

    # Keep the first, untouched copy; later runs must not overwrite it.
    [ -e "$config.before-voicehat" ] || cp "$config" "$config.before-voicehat"

    # Turn off the default sound handling.
    sed -i.tmp -E 's/^[[:space:]]*(dtparam=audio=on)/#\1/' "$config"
    rm -f "$config.tmp"

    # Turn on the Voice HAT. [all] makes it apply whatever section came before.
    if ! grep -qE "^[[:space:]]*$OVERLAY" "$config"; then
        printf '\n[all]\n# Google AIY Voice HAT v1\n%s\n' "$OVERLAY" >> "$config"
    fi

    echo "Audio settings in $config:"
    grep -nE "dtparam=audio|$OVERLAY" "$config"
}

if [ "${1:-}" = "--config-only" ]; then
    configure_audio "${2:?give the config file to edit}"
    exit 0
fi

if [ "$(id -u)" -ne 0 ]; then
    echo "Run this with sudo." >&2
    exit 1
fi

[ "${1:-}" = "--packages-only" ] || configure_audio /boot/firmware/config.txt
apt-get update
apt-get install -y "${PACKAGES[@]}"
if [ "${1:-}" = "--packages-only" ]; then echo "Done."; else echo "Done. Reboot to turn on the Voice HAT: sudo reboot"; fi
