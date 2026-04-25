from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from tools.mcp_logging import log_mcp_event


DEFAULT_TIMEOUT_SECONDS = 30
MAX_OUTPUT_BYTES = 1024 * 1024


def get_server_tools(root: Path) -> dict[str, Any]:
    return {
        "shell_run": lambda **kwargs: shell_run(root, **kwargs),
        "shell_run_python": lambda **kwargs: shell_run_python(root, **kwargs),
        "shell_run_node": lambda **kwargs: shell_run_node(root, **kwargs),
    }


def shell_run(root: Path, command: list[str], cwd: str | None = None, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> dict[str, Any]:
    return _run_command(root, command=command, cwd=cwd, timeout=timeout, tool_name="shell_run")


def shell_run_python(root: Path, command: list[str], cwd: str | None = None, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> dict[str, Any]:
    python_bin = shutil.which("python3") or shutil.which("python")
    if python_bin is None:
        return {"ok": False, "error_type": "missing_runtime", "error": "Python runtime is not available."}
    return _run_command(root, command=[python_bin, *command], cwd=cwd, timeout=timeout, tool_name="shell_run_python")


def shell_run_node(root: Path, command: list[str], cwd: str | None = None, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> dict[str, Any]:
    node_bin = shutil.which("node")
    if node_bin is None:
        return {"ok": False, "error_type": "missing_runtime", "error": "Node.js runtime is not available."}
    return _run_command(root, command=[node_bin, *command], cwd=cwd, timeout=timeout, tool_name="shell_run_node")


def _run_command(
    root: Path,
    *,
    command: list[str],
    cwd: str | None,
    timeout: int,
    tool_name: str,
) -> dict[str, Any]:
    if not command:
        raise ValueError("Command must not be empty.")
    project_dir = _active_project_dir(root)
    resolved_cwd = _resolve_cwd(project_dir, cwd)
    try:
        result = subprocess.run(
            command,
            cwd=str(resolved_cwd),
            capture_output=True,
            text=False,
            shell=False,
            timeout=max(1, min(timeout, DEFAULT_TIMEOUT_SECONDS)),
            check=False,
            env=_clean_env(),
        )
    except subprocess.TimeoutExpired as exc:
        log_mcp_event(root, "shell", tool_name, "timeout", {"command": command, "cwd": str(resolved_cwd)})
        return {
            "ok": False,
            "error_type": "timeout",
            "error": f"Command timed out after {max(1, min(timeout, DEFAULT_TIMEOUT_SECONDS))} seconds.",
            "command": command,
            "cwd": str(resolved_cwd),
        }
    except FileNotFoundError:
        return {"ok": False, "error_type": "missing_runtime", "error": f"Executable not found: {command[0]}"}

    stdout = _cap_output(result.stdout)
    stderr = _cap_output(result.stderr)
    status = "ok" if result.returncode == 0 else "error"
    log_mcp_event(
        root,
        "shell",
        tool_name,
        status,
        {"command": command, "cwd": str(resolved_cwd), "returncode": result.returncode},
    )
    return {
        "ok": result.returncode == 0,
        "command": command,
        "cwd": str(resolved_cwd),
        "returncode": result.returncode,
        "stdout": stdout,
        "stderr": stderr,
    }


def _active_project_dir(root: Path) -> Path:
    active_project = (root / "workspace" / ".active_project").read_text(encoding="utf-8").strip() or "default"
    project_dir = root / "workspace" / active_project
    project_dir.mkdir(parents=True, exist_ok=True)
    return project_dir


def _resolve_cwd(project_dir: Path, cwd: str | None) -> Path:
    if cwd is None or cwd == ".":
        return project_dir
    candidate = Path(cwd)
    if candidate.is_absolute():
        resolved = candidate.resolve()
    else:
        resolved = (project_dir / candidate).resolve()
    if project_dir.resolve() not in (resolved, *resolved.parents):
        raise ValueError("Requested cwd is outside the active project workspace.")
    return resolved


def _clean_env() -> dict[str, str]:
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    return env


def _cap_output(value: bytes) -> str:
    capped = value[:MAX_OUTPUT_BYTES]
    text = capped.decode("utf-8", "replace")
    if len(value) > MAX_OUTPUT_BYTES:
        text += "\n[output truncated]"
    return text
