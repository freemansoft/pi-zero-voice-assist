#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Install the Whisper and Moonshine models, the wake word detector and the Piper voice on the Pi.
# The detector, Piper, what runs Moonshine and what connects to Alexa go in the program's own
# Python environment (voice/venv).
# Run on the Mac. Safe to run again: downloads are kept in build/.
# Usage: scripts/install-downloads.sh user@host
#
# Everything is downloaded here and copied over, because pip on the Pi
# stalls on a network that advertises IPv6 but does not carry it.
set -euo pipefail
case "$#:${1:-}" in
    1:[!-]*) PI="$1" ;;
    *) echo "Which Pi? Usage: scripts/install-downloads.sh user@host, such as zap@sparky" >&2; exit 2 ;;
esac
cd "$(dirname "$0")/.."
WHEELS=build/wheels
MODELS_URL=https://huggingface.co/ggerganov/whisper.cpp/resolve/main
MODELS="ggml-base.en-q5_1.bin 4baf70dd0d7c4247ba2b81fafd9c01005ac77c2f9ef064e00dcf195d0e2fdd2f
ggml-tiny.en-q5_1.bin c77c5766f1cef09b6b7d47f21b546cbddd4157886b3b5d6d4f709e91e66c7c2b"
VOICE=en_US-lessac-low
VOICE_URL="https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/low"
MOONSHINE=sherpa-onnx-moonshine-base-en-quantized-2026-02-27.tar.bz2
MOONSHINE_URL=https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models
MOONSHINE_SHA256=43232c1d13013d37317163baec3135bd771a186a4356f28c889bab453bb0e891
PACKAGES=(pymicro-wakeword==2.5.0 pymicro-features==2.0.2 numpy==2.5.5 piper-tts==1.9.2 onnxruntime==1.32.0
          sherpa-onnx==2.0.4 h2==4.4.1 hpack==4.2.0 hyperframe==6.2.1)
PLATFORMS=(--platform manylinux2014_aarch64)
for glibc in 17 27 28 34 35; do PLATFORMS+=(--platform "manylinux_2_${glibc}_aarch64"); done

# Download a file to build/models, unless it is there, and check it.
fetch() {
    local url="$1" name="$2" sha256="$3" file="build/models/$2"
    [ -s "$file" ] && return
    curl -4fL -o "$file.part" "$url/$name"
    echo "$sha256  $file.part" | shasum -a 256 -c - > /dev/null || {
        echo "$name did not download correctly. Run this again." >&2
        rm "$file.part"
        exit 1
    }
    mv "$file.part" "$file"
}

mkdir -p build/models
while read -r model sha256; do
    fetch "$MODELS_URL" "$model" "$sha256"
done <<< "$MODELS"
fetch "$MOONSHINE_URL" "$MOONSHINE" "$MOONSHINE_SHA256"
mkdir -p build/moonshine-base-en
tar -xjf "build/models/$MOONSHINE" -C build/moonshine-base-en --strip-components 1
ssh "$PI" 'mkdir -p voice/models'
rsync -a build/models/ggml-*.en-q5_1.bin build/moonshine-base-en "$PI:voice/models/"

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
# The system packages stay visible, because gpiozero comes from apt. pip would warn about
# faults among those, which don't matter here.
ssh "$PI" "PACKAGES='${PACKAGES[*]}'; "'cd voice && python3 -m venv --system-site-packages venv &&
    venv/bin/pip install --quiet --no-warn-conflicts --no-index --find-links wheels $PACKAGES &&
    rm -r wheels && venv/bin/python -c "import gpiozero, pymicro_wakeword, piper_tts, sherpa_onnx, h2.connection, hpack, hyperframe; print(\"Installed.\")"'
