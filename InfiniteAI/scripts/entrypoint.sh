#!/usr/bin/env sh
set -eu

export INFINITEAI_ROOT="${INFINITEAI_ROOT:-/app}"
export INFINITEAI_MODE="${INFINITEAI_MODE:-docker}"
export MACHINE_ID="${MACHINE_ID:-docker}"

cd "$INFINITEAI_ROOT"
exec python -m tools.docker_bootstrap
