#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Install Whisper base and the wake word detector on the Pi. It also gets Piper if it has 1 GB of
# memory or more, and Parakeet if it has 2 GB or more.
# The detector, Piper and what connects to Alexa go in the program's own Python environment (voice/venv).
# Run on the Mac. Safe to run again: downloads are kept in build/, and nothing is removed from the Pi.
# Usage: scripts/install-downloads.sh user@host [MODEL...]
#
# Name anything else that you want to use:
#   tiny         for --stt whisper-tiny, and for Piper on a 512 MB board (32 MB)
#   small        for --stt whisper-small (190 MB)
#   moonshine    for --stt moonshine (111 MB)
#   parakeet     for --stt parakeet (482 MB), if the Pi has too little memory to get it anyway
#   piper        for --tts piper on a 512 MB board (63 MB)
#
# Everything is downloaded here and copied over, because pip on the Pi
# stalls on a network that advertises IPv6 but does not carry it.
set -euo pipefail
case "${1:-}" in
    [!-]*) PI="$1"; shift ;;
    *) echo "Which Pi? Usage: scripts/install-downloads.sh user@host [MODEL...], such as zap@sparky" >&2; exit 2 ;;
esac
for model in "$@"; do
    case "$model" in
        tiny|small|moonshine|parakeet|piper) ;;
        *) echo "There is no $model to install. After the name of the Pi, you can give tiny, small, moonshine, parakeet or piper." >&2; exit 2 ;;
    esac
done
cd "$(dirname "$0")/.."
WHEELS=build/wheels
MODELS_URL=https://huggingface.co/ggerganov/whisper.cpp/resolve/main
VOICE=en_US-lessac-low
VOICE_URL="https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/low"
SHERPA_URL=https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models
PACKAGES=(pymicro-wakeword==2.5.0 pymicro-features==2.0.2 numpy==2.5.5
          h2==4.4.1 hpack==4.2.0 hyperframe==6.2.1)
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

# One that runs in sherpa-onnx: the name of its folder on the Pi, its archive and its checksum.
fetch_sherpa() {
    fetch "$SHERPA_URL" "$2" "$3"
    mkdir -p "build/$1"
    tar -xjf "build/models/$2" -C "build/$1" --strip-components 1 --exclude '*/test_wavs*'
    FILES+=("build/$1")
    IMPORTS="$IMPORTS, sherpa_onnx"
}

limit() { sed -n "s/^$1 = \([0-9]*\).*/\1/p" voice/memory.py; }
MEDIUM_PI_MB=$(limit MEDIUM_PI_MB)
LARGE_PI_MB=$(limit LARGE_PI_MB)
memory=$(ssh "$PI" "awk '/^MemTotal:/ {print \$2}' /proc/meminfo")
PIPER=""
[ "${memory:-0}" -le $((MEDIUM_PI_MB * 1024)) ] || PIPER=yes
if [ "${memory:-0}" -gt $((LARGE_PI_MB * 1024)) ]; then
    case " $* " in *" parakeet "*) ;; *) set -- "$@" parakeet ;; esac
fi

mkdir -p build/models
FILES=()
IMPORTS="gpiozero, pymicro_wakeword, h2.connection, hpack, hyperframe"
for model in base "$@"; do
    case "$model" in
        base) sha256=4baf70dd0d7c4247ba2b81fafd9c01005ac77c2f9ef064e00dcf195d0e2fdd2f ;;
        tiny) sha256=c77c5766f1cef09b6b7d47f21b546cbddd4157886b3b5d6d4f709e91e66c7c2b ;;
        small) sha256=bfdff4894dcb76bbf647d56263ea2a96645423f1669176f4844a1bf8e478ad30 ;;
        moonshine)
            fetch_sherpa moonshine-base-en sherpa-onnx-moonshine-base-en-quantized-2026-02-27.tar.bz2 \
                43232c1d13013d37317163baec3135bd771a186a4356f28c889bab453bb0e891
            continue ;;
        parakeet)
            fetch_sherpa parakeet-tdt-0.6b-v2-int8 sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2 \
                32138e576b4f074155bb3c51f3a7c242c741948b5fce2c6e670cfbf43ccd4775
            continue ;;
        piper) PIPER=yes; continue ;;
    esac
    fetch "$MODELS_URL" "ggml-$model.en-q5_1.bin" "$sha256"
    FILES+=("build/models/ggml-$model.en-q5_1.bin")
done
case "$IMPORTS" in *sherpa_onnx*) PACKAGES+=(sherpa-onnx==2.0.4) ;; esac
if [ "$PIPER" ]; then
    PACKAGES+=(piper-tts==1.9.2 onnxruntime==1.32.0)
    IMPORTS="$IMPORTS, piper_tts"
    mkdir -p build/voices
    for file in "$VOICE.onnx" "$VOICE.onnx.json"; do
        [ -s "build/voices/$file" ] || {
            curl -4fL -o "build/voices/$file.part" "$VOICE_URL/$file"
            mv "build/voices/$file.part" "build/voices/$file"
        }
        FILES+=("build/voices/$file")
    done
else
    echo "Not installing Piper, because this Pi has less than 1 GB of memory. It speaks with RHVoice."
fi
ssh "$PI" 'mkdir -p voice/models'
rsync -a "${FILES[@]}" "$PI:voice/models/"

rm -rf "$WHEELS"  # so that only what is needed is copied. pip keeps its own downloads
mkdir -p "$WHEELS"
python3 -m pip download --quiet --disable-pip-version-check --dest "$WHEELS" \
    --only-binary=:all: --python-version 3.13 --implementation cp \
    --abi cp313 --abi abi3 --abi none "${PLATFORMS[@]}" \
    "${PACKAGES[@]}"
rsync -az --delete "$WHEELS/" "$PI:voice/wheels/"
# The system packages stay visible, because gpiozero comes from apt. pip would warn about
# faults among those, which don't matter here.
ssh "$PI" "PACKAGES='${PACKAGES[*]}'; IMPORTS='$IMPORTS'; "'cd voice && python3 -m venv --system-site-packages venv &&
    venv/bin/pip install --quiet --no-warn-conflicts --no-index --find-links wheels $PACKAGES &&
    rm -r wheels && venv/bin/python -c "import $IMPORTS; print(\"Installed.\")"'
