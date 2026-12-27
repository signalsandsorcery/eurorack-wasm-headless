#!/usr/bin/env bash
# Reproducible Emscripten build script for headless Plaits + Rings/Clouds WebAssembly.
# Independent headless WebAssembly port of Mutable Instruments STM32F DSP modules
# (MIT, Copyright Émilie Gillet). Not affiliated with or endorsed by Mutable Instruments.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD_DIR="${BUILD_DIR:-${ROOT_DIR}/build-wasm}"

# Initialize ONLY the MIT-licensed stmlib submodule (never AVR submodules).
if [ ! -f "${ROOT_DIR}/stmlib/stmlib.h" ]; then
  git -C "${ROOT_DIR}" submodule update --init stmlib
fi

if ! command -v emcmake >/dev/null 2>&1; then
  if [ -n "${EMSDK:-}" ] && [ -f "${EMSDK}/emsdk_env.sh" ]; then
    # shellcheck source=/dev/null
    source "${EMSDK}/emsdk_env.sh" >/dev/null
  elif [ -f "${HOME}/emsdk/emsdk_env.sh" ]; then
    # shellcheck source=/dev/null
    source "${HOME}/emsdk/emsdk_env.sh" >/dev/null
  else
    echo "Error: emcmake not found on PATH. Source your emsdk_env.sh first." >&2
    exit 1
  fi
fi

GEN_ARGS=()
if command -v ninja >/dev/null 2>&1; then
  GEN_ARGS=(-G Ninja)
fi

COMMIT="$(git -C "${ROOT_DIR}" rev-parse HEAD 2>/dev/null || echo unknown)"

emcmake cmake -S "${ROOT_DIR}" -B "${BUILD_DIR}" "${GEN_ARGS[@]}" \
  -DCMAKE_BUILD_TYPE=Release \
  -DPLAITS_WASM_SOURCE_COMMIT="${COMMIT}"

cmake --build "${BUILD_DIR}" --target plaits_headless -j"$(nproc)"
