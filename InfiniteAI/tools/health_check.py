from __future__ import annotations

import importlib
from dataclasses import dataclass
from pathlib import Path

from .binaries import resolve_llama_binary
from .bootstrap import is_docker_mode
from .config import load_mcp_config, load_user_settings
from .detect import detect_gpu
from .machine_manager import list_machines
from .model_manifest import load_manifest
from .runtime import detect_platform, resolve_bundled_python, resolve_venv_python


@dataclass(frozen=True)
class HealthCheckResult:
    ok: bool
    messages: list[str]


REQUIRED_IMPORTS = {
    "aider": "aider",
    "textual": "textual",
}


def run_health_check(root: str | Path) -> HealthCheckResult:
    root_path = Path(root)
    failures: list[str] = []

    try:
        platform_info = detect_platform()
        runtime_path = resolve_bundled_python(root_path, platform_info)
        if not runtime_path.exists():
            failures.append(f"Selected runtime is missing: {runtime_path}")
    except Exception as exc:
        failures.append(f"Unable to resolve the bundled runtime: {exc}")
        runtime_path = None
        platform_info = None

    if not _venv_exists_or_creatable(root_path, runtime_path):
        failures.append("Machine Python environment is missing and cannot be created from the selected runtime.")

    for module_name, label in REQUIRED_IMPORTS.items():
        if importlib.util.find_spec(module_name) is None:
            failures.append(f"Required package import failed: {label}")

    try:
        if platform_info is None:
            raise RuntimeError("platform detection failed")
        llama_binary = resolve_llama_binary(root_path, platform_info, detect_gpu())
        if not llama_binary.exists():
            failures.append(f"Selected llama binary is missing: {llama_binary}")
    except Exception as exc:
        failures.append(f"Unable to resolve the llama binary: {exc}")

    if not any((root_path / "models").glob("*.gguf")):
        failures.append("No GGUF model files are available in models/.")

    try:
        load_manifest(root_path / "models" / "manifest.json")
    except Exception as exc:
        failures.append(f"Model manifest is unreadable: {exc}")

    palace = root_path / "mempalace" / "palace"
    try:
        palace.mkdir(parents=True, exist_ok=True)
        probe = palace / ".write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        failures.append(f"Palace directory is not writable: {exc}")

    if not (root_path / "workspace").exists():
        failures.append("Workspace directory is missing.")
    if not (root_path / "logs").exists():
        failures.append("Logs directory is missing.")

    try:
        load_user_settings(root_path)
    except Exception as exc:
        failures.append(f"User settings could not be read or recovered: {exc}")

    try:
        load_mcp_config(root_path)
    except Exception as exc:
        failures.append(f"MCP config could not be read or recovered: {exc}")

    messages = ["1. Health check passed."] if not failures else [f"{index}. {message}" for index, message in enumerate(failures, start=1)]
    return HealthCheckResult(ok=not failures, messages=messages)


def _venv_exists_or_creatable(root: Path, runtime_path: Path | None) -> bool:
    if is_docker_mode():
        return True
    for machine in list_machines(root):
        venv_python = resolve_venv_python(root / "machines" / machine.machine_id / "venv", machine.os_key)
        if venv_python.exists():
            return True
    return runtime_path is not None and runtime_path.exists()


def main() -> int:
    result = run_health_check(Path(__file__).resolve().parents[1])
    for message in result.messages:
        print(message)
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
