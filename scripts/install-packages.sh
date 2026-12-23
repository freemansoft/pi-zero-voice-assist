#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Install the Whisper models, the wake word detector and the Piper voice on the Pi.
# The detector and Piper go in the program's own Python environment (voice/venv).
# Run on the Mac. Safe to run again: downloads are kept in build/.
# Usage: scripts/install-packages.sh [user@host]
#
# Everything is downloaded here and copied over, because pip on the Pi
# stalls on a network that advertises IPv6 but does not carry it.
set -euo pipefail
PI="${1:-zap@sparky}"
cd "$(dirname "$0")/.."
WHEELS=build/wheels
MODELS_URL=https://huggingface.co/ggerganov/whisper.cpp/resolve/main
MODELS="ggml-base.en-q5_1.bin 4baf70dd0d7c4247ba2b81fafd9c01005ac77c2f9ef064e00dcf195d0e2fdd2f
ggml-tiny.en-q5_1.bin c77c5766f1cef09b6b7d47f21b546cbddd4157886b3b5d6d4f709e91e66c7c2b"
VOICE=en_US-lessac-low
VOICE_URL="https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/low"
PACKAGES=(pymicro-wakeword==2.5.0 pymicro-features==2.0.2 numpy==2.5.5 piper-tts==1.9.2 onnxruntime==1.32.0)
PLATFORMS=(--platform manylinux2014_aarch64)
for glibc in 17 27 28 34 35; do PLATFORMS+=(--platform "manylinux_2_${glibc}_aarch64"); done

mkdir -p build/models
while read -r model sha256; do
    file="build/models/$model"
    [ -s "$file" ] && continue
    curl -4fL -o "$file.part" "$MODELS_URL/$model"
    echo "$sha256  $file.part" | shasum -a 256 -c - > /dev/null || {
        echo "$model did not download correctly. Run this again." >&2
        rm "$file.part"
        exit 1
    }
    mv "$file.part" "$file"
done <<< "$MODELS"
ssh "$PI" 'mkdir -p voice/models'
rsync -a build/models/ggml-*.en-q5_1.bin "$PI:voice/models/"

mkdir -p "$WHEELS"
python3 -m pip download --quiet --disable-pip-version-check --dest "$WHEELS" \
    --only-binary=:all: --python-version 3.13 --implementation cp \
    --abi cp313 --abi abi3 --abi none "${PLATFORMS[@]}" \
    "${PACKAGES[@]}"
mkdir -p build/voices
for file in "$VOICE.onnx" "$VOICE.onnx.json"; do
    [ -s "build/voices/$file" ] || {
        curl -4fL -o "build/voices/$file.part" "$VOICE_URL/$file"
        mv "build/voices/$file.part" "build/voices/$file"
    }
done
rsync -az build/voices/ "$PI:voice/models/"
rsync -az --delete "$WHEELS/" "$PI:voice/wheels/"
# The system packages stay visible, because gpiozero comes from apt.
ssh "$PI" "PACKAGES='${PACKAGES[*]}'; "'cd voice && python3 -m venv --system-site-packages venv &&
    venv/bin/pip install --quiet --no-index --find-links wheels $PACKAGES &&
    rm -r wheels && venv/bin/python -c "import gpiozero, pymicro_wakeword, piper_tts; print(\"Installed.\")"'
