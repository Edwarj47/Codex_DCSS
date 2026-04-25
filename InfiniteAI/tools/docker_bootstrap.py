from __future__ import annotations

import os
import signal
import subprocess
import sys
from pathlib import Path

from .config import load_mcp_config, load_user_settings
from .llama_launcher import (
    LlamaLaunchError,
    config_from_env,
    docker_mode_enabled,
    launch_llama_with_fallback,
    stop_llama_server,
)


def main() -> int:
    root = Path(os.environ.get("INFINITEAI_ROOT", Path(__file__).resolve().parents[1])).resolve()
    if not docker_mode_enabled():
        print("Docker bootstrap must run with MACHINE_ID=docker or INFINITEAI_MODE=docker.", file=sys.stderr)
        return 2

    _ensure_mount_dirs(root)
    settings = load_user_settings(root)
    mcp_config = load_mcp_config(root)
    for result in (settings, mcp_config):
        if result.message:
            print(result.message, file=sys.stderr)

    process: subprocess.Popen[bytes] | None = None
    try:
        launch_config = config_from_env(root)
        result = launch_llama_with_fallback(launch_config)
        process = result.process
        print(f"Starting llama-server on 127.0.0.1:{result.plan.port} with {result.plan.model_path.name}")
        print(f"llama-server healthy at http://127.0.0.1:{result.plan.port}/health")
        return _wait_until_stopped(process)
    except LlamaLaunchError as exc:
        print(f"InfiniteAI Docker bootstrap failed: {exc}", file=sys.stderr)
        if process:
            stop_llama_server(process)
        return 1


def _ensure_mount_dirs(root: Path) -> None:
    for relative in ("models", "mempalace", "workspace", "config", "logs"):
        (root / relative).mkdir(parents=True, exist_ok=True)


def _wait_until_stopped(process: subprocess.Popen[bytes]) -> int:
    def stop(signum: int, _frame: object) -> None:
        stop_llama_server(process)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    exit_code = process.wait()
    stop_llama_server(process)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
