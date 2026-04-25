from __future__ import annotations

import subprocess
import sys
from pathlib import Path


PRODUCT_NAME = "InfiniteAI"


def find_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def run() -> int:
    root = find_root()
    runtime = root / "python" / "win-x64" / "python.exe"
    if not runtime.exists():
        print(f"{PRODUCT_NAME} could not find the bundled Windows runtime: {runtime}")
        return 1

    bootstrap = [str(runtime), "-m", "tools.bootstrap", "--root", str(root)]
    launch = [str(runtime), "-m", "ui.launcher"]

    try:
        bootstrap_result = subprocess.run(bootstrap, cwd=root, check=False)
    except OSError as exc:
        print(f"{PRODUCT_NAME} bootstrap failed to start: {exc}")
        return 1
    if bootstrap_result.returncode != 0:
        print(f"{PRODUCT_NAME} bootstrap failed with exit code {bootstrap_result.returncode}.")
        return bootstrap_result.returncode

    try:
        return subprocess.run(launch, cwd=root, check=False).returncode
    except OSError as exc:
        print(f"{PRODUCT_NAME} launcher failed to start: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(run())
