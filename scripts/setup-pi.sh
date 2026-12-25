#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Prepare a Raspberry Pi Zero 2 W for the Google AIY Voice HAT v1.
# Run on the Pi with sudo. Safe to run more than once. Reboot afterwards.
#
#   sudo bash setup-pi.sh                 # packages, then config.txt
#   sudo bash setup-pi.sh --packages-only # for a Pi without the Voice HAT
#   bash setup-pi.sh --config-only FILE   # only edit FILE (for testing)
set -euo pipefail

OVERLAY="dtoverlay=googlevoicehat-soundcard"
# What the HAT's ID chip says. The Pi reads the chip when it starts.
HAT_PRODUCT="${HAT_PRODUCT:-/proc/device-tree/hat/product}"
VOICE_HAT="Google AIY audioHAT Board v1"
# The last line is for you to use. The others are needed; some come with the system.
PACKAGES=(alsa-utils rsync libgomp1 sox flite rhvoice rhvoice-english
    python3-venv python3-gpiozero python3-lgpio
    git vim tmux)

# Warn if the Voice HAT isn't there, but carry on: it can be attached later.
check_hat() {
    local found=""
    [ ! -r "$HAT_PRODUCT" ] || found=$(tr -d '\0' < "$HAT_PRODUCT")
    if [ "$found" = "$VOICE_HAT" ]; then
        echo "Found the Voice HAT: $found"
        return
    fi
    {
        echo
        if [ -n "$found" ]; then
            echo "WARNING: this is not the Voice HAT v1. The board says: $found"
        else
            echo "WARNING: no Voice HAT was found, so there will be no sound."
            echo "Turn the Pi off, press the HAT firmly onto all 40 pins, and start it again."
        fi
        echo "The Pi's own sound is turned off for the HAT. To undo that, copy"
        echo "config.txt.before-voicehat over config.txt in /boot/firmware."
        echo
    } >&2
}

configure_audio() {
    local config="$1"

    check_hat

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

apt-get update
apt-get install -y "${PACKAGES[@]}"
if [ "${1:-}" = "--packages-only" ]; then
    echo "Done."
else
    # Last, so that a failed install changes no settings, and a warning stays on the screen.
    configure_audio /boot/firmware/config.txt
    echo "Done. The sound settings take effect after a reboot."
fi
