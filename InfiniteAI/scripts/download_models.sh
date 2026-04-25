#!/usr/bin/env sh
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
HOST_PYTHON="${HOST_PYTHON:-python3}"
MODEL_URL="${MODEL_URL:-https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF/resolve/main/qwen2.5-coder-7b-instruct-q4_k_m.gguf}"
MODEL_PATH="${MODEL_PATH:-$ROOT_DIR/models/qwen2.5-coder-7b-q4_k_m.gguf}"

mkdir -p "$ROOT_DIR/models" "$ROOT_DIR/logs"

if [ "${1:-}" = "--all-platforms" ]; then
  "$HOST_PYTHON" -m tools.assets --root "$ROOT_DIR" --all-platforms
else
  if [ -n "${PLATFORM:-}" ]; then
    "$HOST_PYTHON" -m tools.assets --root "$ROOT_DIR" --platform "$PLATFORM"
  else
    "$HOST_PYTHON" -m tools.assets --root "$ROOT_DIR"
  fi
fi

if [ ! -f "$MODEL_PATH" ]; then
  echo "Downloading Qwen2.5-Coder 7B Q4_K_M GGUF..."
  curl -L --fail --retry 5 --connect-timeout 30 -C - \
    -o "$MODEL_PATH" "$MODEL_URL"
  sha256sum "$MODEL_PATH" > "$ROOT_DIR/logs/$(basename "$MODEL_PATH").sha256"
fi

echo "Assets are ready."
