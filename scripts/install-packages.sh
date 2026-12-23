#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Install the Whisper model and the wake word detector on the Pi. The detector goes
# in the program's own Python environment (voice/venv). Run on the Mac. Safe to run
# again: what has been downloaded already is kept in build/.
# Usage: scripts/install-packages.sh [user@host]
# To add the Piper voice too: PIPER=1 scripts/install-packages.sh [user@host]
#
# Everything is downloaded here and copied over, because pip on the Pi
# stalls on a network that advertises IPv6 but does not carry it.
set -euo pipefail
PI="${1:-zap@sparky}"
cd "$(dirname "$0")/.."
WHEELS=build/wheels
MODEL=ggml-tiny.en-q5_1.bin
MODEL_URL="https://huggingface.co/ggerganov/whisper.cpp/resolve/main/$MODEL"
MODEL_SHA256=c77c5766f1cef09b6b7d47f21b546cbddd4157886b3b5d6d4f709e91e66c7c2b
VOICE=en_US-lessac-low
VOICE_URL="https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/low"
PACKAGES=(pymicro-wakeword==2.5.0 pymicro-features==2.0.2 numpy==2.5.5)
NAMES="pymicro-wakeword"
MODULES="gpiozero, pymicro_wakeword"
if [ -n "${PIPER:-}" ]; then
    PACKAGES+=(piper-tts==1.9.2 onnxruntime==1.32.0)
    NAMES+=" piper-tts"
    MODULES+=", piper_tts"
fi
PLATFORMS=(--platform manylinux2014_aarch64)
for glibc in 17 27 28 34 35; do PLATFORMS+=(--platform "manylinux_2_${glibc}_aarch64"); done

mkdir -p build/models
[ -s "build/models/$MODEL" ] || {
    curl -4fL -o "build/models/$MODEL.part" "$MODEL_URL"
    echo "$MODEL_SHA256  build/models/$MODEL.part" | shasum -a 256 -c - > /dev/null || {
        echo "The Whisper model did not download correctly. Run this again." >&2
        rm "build/models/$MODEL.part"
        exit 1
    }
    mv "build/models/$MODEL.part" "build/models/$MODEL"
}
ssh "$PI" 'mkdir -p voice/models'
rsync -a "build/models/$MODEL" "$PI:voice/models/"

mkdir -p "$WHEELS"
python3 -m pip download --quiet --disable-pip-version-check --dest "$WHEELS" \
    --only-binary=:all: --python-version 3.13 --implementation cp \
    --abi cp313 --abi abi3 --abi none "${PLATFORMS[@]}" \
    "${PACKAGES[@]}"
if [ -n "${PIPER:-}" ]; then
  mkdir -p build/voices
  for file in "$VOICE.onnx" "$VOICE.onnx.json"; do
    [ -s "build/voices/$file" ] || {
        curl -4fL -o "build/voices/$file.part" "$VOICE_URL/$file"
        mv "build/voices/$file.part" "build/voices/$file"
    }
  done
  rsync -az build/voices/ "$PI:voice/models/"
fi
rsync -az --delete "$WHEELS/" "$PI:voice/wheels/"
# The system packages stay visible, because gpiozero comes from apt.
ssh "$PI" "cd voice && python3 -m venv --system-site-packages venv &&
    venv/bin/pip install --quiet --no-index --find-links wheels $NAMES &&
    rm -r wheels && venv/bin/python -c 'import $MODULES; print(\"Installed.\")'"
