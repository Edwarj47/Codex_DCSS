#!/usr/bin/env sh
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
HOST_PYTHON="${HOST_PYTHON:-python3}"

if [ "${1:-}" = "--all-platforms" ]; then
  exec "$HOST_PYTHON" -m tools.assets --root "$ROOT_DIR" --all-platforms
fi

if [ -n "${PLATFORM:-}" ]; then
  exec "$HOST_PYTHON" -m tools.assets --root "$ROOT_DIR" --platform "$PLATFORM"
fi

exec "$HOST_PYTHON" -m tools.assets --root "$ROOT_DIR"
