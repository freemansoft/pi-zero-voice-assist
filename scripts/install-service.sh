#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Start the voice loop at boot. Run on the Pi: sudo bash voice/install-service.sh
# Safe to run again. "--print USER" only shows the service file.
set -euo pipefail

unit() {
    local user="$1" home python=/usr/bin/python3
    home="$(getent passwd "$user" | cut -d: -f6)"
    # The environment with the wake word detector, if it is installed.
    if [ -x "$home/voice/venv/bin/python" ]; then python="$home/voice/venv/bin/python"; fi
    cat <<UNIT
[Unit]
Description=Voice assistant
After=sound.target
# Give up after 5 failed starts in 5 minutes, for example if the key is missing.
StartLimitIntervalSec=300
StartLimitBurst=5

[Service]
User=$user
WorkingDirectory=$home
Environment=PYTHONUNBUFFERED=1
ExecStart=$python $home/voice/voice_loop.py
Restart=always
RestartSec=5
TimeoutStopSec=15

[Install]
WantedBy=multi-user.target
UNIT
}

if [ "${1:-}" = "--print" ]; then
    unit "${2:?give a user name}"
    exit 0
fi
if [ "$(id -u)" -ne 0 ] || [ -z "${SUDO_USER:-}" ] || [ "$SUDO_USER" = root ]; then
    echo "Run this with sudo from your normal account." >&2
    exit 1
fi

unit "$SUDO_USER" > /etc/systemd/system/voice.service
systemctl daemon-reload
systemctl enable voice.service
systemctl restart voice.service
sleep 5
systemctl --no-pager --lines=5 status voice.service
