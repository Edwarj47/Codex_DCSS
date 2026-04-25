from __future__ import annotations

import json
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from .filesafe import atomic_write_json
from .runtime import PlatformInfo, resolve_bundled_python, resolve_venv_python


@dataclass(frozen=True)
class MachineSummary:
    machine_id: str
    display_name: str
    os_key: str
    model_override: str | None
    gpu_mode: str
    storage_bytes: int


def list_machines(root: str | Path) -> list[MachineSummary]:
    root_path = Path(root)
    machines: list[MachineSummary] = []
    for profile_path in sorted(root_path.glob("machines/*/profile.json")):
        data = json.loads(profile_path.read_text(encoding="utf-8"))
        machine_dir = profile_path.parent
        machines.append(
            MachineSummary(
                machine_id=str(data["machine_id"]),
                display_name=str(data.get("display_name", data["machine_id"])),
                os_key=str(data.get("os_key", "linux-x64")),
                model_override=data.get("model_override"),
                gpu_mode=str(data.get("gpu", {}).get("mode", "auto")),
                storage_bytes=_dir_size(machine_dir),
            )
        )
    return machines


def total_machine_storage(root: str | Path) -> int:
    return sum(item.storage_bytes for item in list_machines(root))


def rename_machine(root: str | Path, machine_id: str, display_name: str) -> dict:
    profile_path = _profile_path(root, machine_id)
    data = json.loads(profile_path.read_text(encoding="utf-8"))
    data["display_name"] = display_name.strip() or machine_id
    atomic_write_json(profile_path, data)
    return data


def set_machine_model_override(root: str | Path, machine_id: str, model_override: str | None) -> dict:
    profile_path = _profile_path(root, machine_id)
    data = json.loads(profile_path.read_text(encoding="utf-8"))
    data["model_override"] = model_override
    atomic_write_json(profile_path, data)
    return data


def set_machine_gpu_mode(root: str | Path, machine_id: str, gpu_mode: str) -> dict:
    normalized = gpu_mode.strip().lower() or "auto"
    if normalized not in {"auto", "cpu", "gpu"}:
        raise ValueError(f"Unsupported GPU mode: {gpu_mode}")
    profile_path = _profile_path(root, machine_id)
    data = json.loads(profile_path.read_text(encoding="utf-8"))
    gpu = dict(data.get("gpu", {}))
    gpu["mode"] = normalized
    data["gpu"] = gpu
    atomic_write_json(profile_path, data)
    return data


def rebuild_machine_env(root: str | Path, machine_id: str) -> Path:
    profile_path = _profile_path(root, machine_id)
    data = json.loads(profile_path.read_text(encoding="utf-8"))
    platform_info = _platform_info_from_profile(data)
    machine_dir = profile_path.parent
    venv_python = resolve_venv_python(machine_dir / "venv", platform_info)
    if venv_python.exists():
        return venv_python
    runtime_python = resolve_bundled_python(root, platform_info)
    if not runtime_python.exists():
        runtime_python = Path(sys.executable)
    machine_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(runtime_python), "-m", "venv", str(machine_dir / "venv")], check=True)
    return venv_python


def delete_machine(root: str | Path, machine_id: str) -> None:
    machine_dir = _profile_path(root, machine_id).parent
    shutil.rmtree(machine_dir)


def _profile_path(root: str | Path, machine_id: str) -> Path:
    path = Path(root) / "machines" / machine_id / "profile.json"
    if not path.exists():
        raise FileNotFoundError(path)
    return path


def _dir_size(path: Path) -> int:
    total = 0
    for child in path.rglob("*"):
        if child.is_file():
            total += child.stat().st_size
    return total


def _platform_info_from_profile(profile: dict) -> PlatformInfo:
    return PlatformInfo(
        os=str(profile.get("os", "linux")),
        arch=str(profile.get("arch", "x86_64")),
        os_key=str(profile.get("os_key", "linux-x64")),
    )
