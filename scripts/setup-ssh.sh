#!/bin/zsh
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT

# is this idempotent?
ssh-copy-id -i ~/.ssh/id_rsa.pub zap@sparky

# Run this command later to use the key for ssh
# ssh zap@sparky
# or
# ssh -i ~/.ssh/id_rsa 'zap@sparky'


# Copy and run the pi setup script
scp "$(dirname "$0")/setup-pi.sh" zap@sparky: && ssh -t zap@sparky "sudo bash setup-pi.sh"

# set up the google gemini api key
# you will prompted for a key you got form
ssh -t zap@sparky 'read -rsp "Gemini key: " k && mkdir -p ~/.config/voice && (umask 077; printf %s "$k" > ~/.config/voice/gemini.key) && echo " saved"'

# to get the voice hat loaded
# echo rebooting pi zero to enable hat
ssh -t zap@sparky "sudo reboot"

