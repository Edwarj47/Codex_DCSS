from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import secrets
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .detect import benchmark_drive, choose_model_tier, detect_gpu, detect_os_arch, detect_ram
from .filesafe import atomic_write_json
from .ports import find_available_port
from .runtime import PlatformInfo, resolve_bundled_python, resolve_venv_python


PROFILE_REQUIRED_KEYS = {
    "machine_id",
    "os",
    "arch",
    "os_key",
    "ram_total_gb",
    "ram_available_gb",
    "gpu",
    "drive_speed_mbps",
    "drive_warned",
    "model_tier",
    "llama_port",
    "first_seen",
    "last_seen",
    "launch_count",
}


@dataclass(frozen=True)
class BootstrapResult:
    machine_id: str
    profile_path: Path
    venv_python: Path | None
    created: bool
    skipped: bool = False


def is_docker_mode() -> bool:
    return os.environ.get("MACHINE_ID") == "docker" or os.environ.get("INFINITEAI_MODE") == "docker"


def get_machine_fingerprint(usb_root: str | Path) -> str:
    root = Path(usb_root)
    host = platform.node().strip() or "unknown-host"
    arch = platform.machine().strip() or "unknown-arch"
    system = platform.system().strip() or "unknown-os"

    seed = f"{host}|{arch}|{system}"
    seed_hash = hashlib.sha256(seed.encode()).hexdigest()[:12]

    secret_dir = root / "machines" / ".machine-secrets"
    secret_dir.mkdir(parents=True, exist_ok=True)
    secret_path = secret_dir / f"{seed_hash}.secret"

    if secret_path.exists():
        secret = secret_path.read_text(encoding="utf-8").strip()
    else:
        secret = secrets.token_hex(16)
        tmp_path = secret_path.with_name(secret_path.name + ".tmp")
        with open(tmp_path, "w", encoding="utf-8") as handle:
            handle.write(secret)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, secret_path)

    raw = f"{seed}|{secret}"
    digest = hashlib.sha256(raw.encode()).hexdigest()[:10]
    slug = host.lower().replace(" ", "-")[:12] or "machine"
    return f"{slug}-{digest}"


def bootstrap_machine(
    root: str | Path,
    *,
    docker_mode: bool | None = None,
    benchmark_size_mb: int = 100,
    install_requirements: bool = True,
) -> BootstrapResult:
    root_path = Path(root).resolve()
    if docker_mode if docker_mode is not None else is_docker_mode():
        return BootstrapResult(
            machine_id="docker",
            profile_path=root_path / "machines" / "docker" / "profile.json",
            venv_python=None,
            created=False,
            skipped=True,
        )

    root_path.mkdir(parents=True, exist_ok=True)
    machine_id = get_machine_fingerprint(root_path)
    profile_dir = root_path / "machines" / machine_id
    profile_path = profile_dir / "profile.json"
    venv_dir = profile_dir / "venv"

    if profile_path.exists():
        profile = _load_profile(profile_path)
        _validate_profile(profile)
        profile["last_seen"] = _now()
        profile["launch_count"] = int(profile.get("launch_count", 0)) + 1
        atomic_write_json(profile_path, profile)
        return BootstrapResult(
            machine_id=machine_id,
            profile_path=profile_path,
            venv_python=_venv_python(venv_dir, _platform_info_from_profile(profile)),
            created=False,
        )

    print(f"New machine detected: {machine_id}")
    os_arch = detect_os_arch()
    runtime = resolve_bundled_python(root_path, os_arch)
    if not runtime.exists():
        raise FileNotFoundError(f"Bundled Python runtime is missing: {runtime}")

    ram = detect_ram()
    gpu = detect_gpu()
    drive = benchmark_drive(root_path / "logs", size_mb=benchmark_size_mb)
    model_tier = choose_model_tier(ram.available_gb)
    venv_python = create_machine_venv(runtime, venv_dir)
    if install_requirements:
        install_machine_requirements(root_path, venv_python)
    port = find_available_port(11434)

    now = _now()
    profile = {
        "machine_id": machine_id,
        "display_name": platform.node().strip() or machine_id,
        "os": os_arch.os,
        "arch": os_arch.arch,
        "os_key": os_arch.os_key,
        "ram_total_gb": ram.total_gb,
        "ram_available_gb": ram.available_gb,
        "gpu": {
            "type": gpu.gpu_type,
            "vram_mb": gpu.vram_mb,
            "binary_suffix": gpu.binary_suffix,
            "n_gpu_layers_auto": gpu.n_gpu_layers_auto,
            "mode": "auto",
            "n_gpu_layers_override": None,
        },
        "drive_speed_mbps": round(drive.average_mbps, 2),
        "drive_warned": drive.warned,
        "model_tier": model_tier,
        "model_override": None,
        "llama_port": port,
        "health_ok": False,
        "first_seen": now,
        "last_seen": now,
        "launch_count": 1,
    }
    profile_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(profile_path, profile)
    print(f"Machine bootstrap complete: {profile_path}")
    return BootstrapResult(machine_id=machine_id, profile_path=profile_path, venv_python=venv_python, created=True)


def create_machine_venv(runtime_python: str | Path, venv_dir: str | Path) -> Path:
    runtime_path = Path(runtime_python)
    target = Path(venv_dir)
    target_platform = detect_os_arch()
    if _venv_python(target, target_platform).exists():
        return _venv_python(target, target_platform)

    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(runtime_path), "-m", "ensurepip", "--upgrade"], check=True)
    subprocess.run([str(runtime_path), "-m", "venv", str(target)], check=True)
    return _venv_python(target, target_platform)


def install_machine_requirements(root: str | Path, venv_python: str | Path) -> None:
    requirements = Path(root) / "requirements.txt"
    if not requirements.exists() or not _has_installable_requirements(requirements):
        return
    subprocess.run([str(venv_python), "-m", "pip", "install", "-r", str(requirements)], check=True)


def _load_profile(profile_path: Path) -> dict[str, Any]:
    try:
        data = json.loads(profile_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        backup = profile_path.with_name(f"corrupt_{_timestamp_for_filename()}_{profile_path.name}")
        profile_path.replace(backup)
        raise ValueError(f"Machine profile was corrupt and moved to {backup.name}; rerun bootstrap.") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Machine profile must be a JSON object: {profile_path}")
    return data


def _validate_profile(profile: dict[str, Any]) -> None:
    missing = sorted(PROFILE_REQUIRED_KEYS - set(profile))
    if missing:
        raise ValueError(f"Machine profile is missing required keys: {', '.join(missing)}")


def _venv_python(venv_dir: Path, platform_info: PlatformInfo | None = None) -> Path:
    return resolve_venv_python(venv_dir, platform_info)


def _has_installable_requirements(path: Path) -> bool:
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            return True
    return False


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _timestamp_for_filename() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")


def _platform_info_from_profile(profile: dict[str, Any]) -> PlatformInfo:
    return PlatformInfo(
        os=str(profile.get("os", "linux")),
        arch=str(profile.get("arch", "x86_64")),
        os_key=str(profile["os_key"]),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bootstrap an InfiniteAI USB machine profile.")
    parser.add_argument("--root", default=os.environ.get("USB_ROOT", Path(__file__).resolve().parents[1]))
    parser.add_argument("--benchmark-size-mb", type=int, default=100)
    parser.add_argument("--skip-requirements", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = bootstrap_machine(
            args.root,
            benchmark_size_mb=args.benchmark_size_mb,
            install_requirements=not args.skip_requirements,
        )
    except Exception as exc:
        print(f"Bootstrap failed: {exc}", file=sys.stderr)
        return 1
    if result.skipped:
        print("Docker mode detected; USB machine bootstrap skipped.")
    else:
        print(f"Machine ID: {result.machine_id}")
        print(f"Profile: {result.profile_path}")
        if result.venv_python:
            print(f"Venv Python: {result.venv_python}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
