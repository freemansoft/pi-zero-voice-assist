#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
# Build whisper.cpp for the Pi Zero 2 W in a Debian trixie arm64 container.
# Much faster than compiling on the Pi. Needs an arm64 Docker engine.
# The binaries land in build/pi/. Set DOCKER_CONTEXT to pick the engine.
set -euo pipefail

VERSION="${WHISPER_VERSION:-v1.9.6}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/build/pi"
mkdir -p "$OUT"

# The Zero 2 W's Cortex-A53 has no dot-product instructions, so the CPU target
# is set explicitly; a native build here would crash on the Pi.
docker run --rm --platform linux/arm64 -v "$OUT:/out" -e VERSION="$VERSION" debian:trixie bash -euc '
  apt-get update -qq
  apt-get install -y -qq --no-install-recommends git ca-certificates cmake g++ make >/dev/null
  git clone -q --depth 1 --branch "$VERSION" https://github.com/ggml-org/whisper.cpp /src

  # Let requests cap the length of a transcript. Without a cap, a clip that sends
  # Whisper into a repeating loop takes over 20 seconds on the Pi.
  F=/src/examples/server/server.cpp
  LINE="wparams.temperature_inc  = params.temperature_inc;"
  grep -qF "$LINE" "$F" || { echo "server.cpp changed: update the max_tokens patch" >&2; exit 1; }
  sed -i "s|$LINE|&\n            if (req.has_file(\"max_tokens\")) { wparams.max_tokens = std::stoi(req.get_file_value(\"max_tokens\").content); }|" "$F"
  grep -n "max_tokens" "$F"

  cmake -S /src -B /b -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF \
    -DGGML_NATIVE=OFF -DGGML_CPU_ARM_ARCH=armv8-a+crc \
    -DCMAKE_C_FLAGS=-mtune=cortex-a53 -DCMAKE_CXX_FLAGS=-mtune=cortex-a53 \
    -DWHISPER_BUILD_TESTS=OFF >/dev/null
  cmake --build /b -j"$(nproc)" --target whisper-cli whisper-server whisper-bench | tail -3
  cp /b/bin/whisper-cli /b/bin/whisper-server /b/bin/whisper-bench /out/
'
ls -lh "$OUT"
