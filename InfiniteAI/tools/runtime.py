from __future__ import annotations

import platform
from dataclasses import dataclass
from pathlib import Path


class UnsupportedPlatformError(RuntimeError):
    pass


@dataclass(frozen=True)
class PlatformInfo:
    os: str
    arch: str
    os_key: str


@dataclass(frozen=True)
class RuntimeSpec:
    platform: PlatformInfo
    python_asset: str
    python_dir: Path
    python_executable: Path
    python_archive_kind: str


RUNTIME_SPECS = {
    "linux-x64": RuntimeSpec(
        platform=PlatformInfo(os="linux", arch="x86_64", os_key="linux-x64"),
        python_asset="cpython-3.12.13+20260414-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz",
        python_dir=Path("python/linux-x64"),
        python_executable=Path("python/linux-x64/bin/python3"),
        python_archive_kind="tar.gz",
    ),
    "mac-arm": RuntimeSpec(
        platform=PlatformInfo(os="darwin", arch="arm64", os_key="mac-arm"),
        python_asset="cpython-3.12.13+20260414-aarch64-apple-darwin-install_only_stripped.tar.gz",
        python_dir=Path("python/mac-arm"),
        python_executable=Path("python/mac-arm/bin/python3"),
        python_archive_kind="tar.gz",
    ),
    "mac-x86": RuntimeSpec(
        platform=PlatformInfo(os="darwin", arch="x86_64", os_key="mac-x86"),
        python_asset="cpython-3.12.13+20260414-x86_64-apple-darwin-install_only_stripped.tar.gz",
        python_dir=Path("python/mac-x86"),
        python_executable=Path("python/mac-x86/bin/python3"),
        python_archive_kind="tar.gz",
    ),
    "win-x64": RuntimeSpec(
        platform=PlatformInfo(os="windows", arch="x86_64", os_key="win-x64"),
        python_asset="cpython-3.12.13+20260414-x86_64-pc-windows-msvc-install_only_stripped.tar.gz",
        python_dir=Path("python/win-x64"),
        python_executable=Path("python/win-x64/python.exe"),
        python_archive_kind="tar.gz",
    ),
}


def detect_platform() -> PlatformInfo:
    system = platform.system().lower()
    machine = platform.machine().lower()
    return map_platform(system, machine)


def map_platform(system: str, machine: str) -> PlatformInfo:
    normalized_system = system.lower()
    normalized_machine = machine.lower()

    if normalized_system == "linux" and normalized_machine in {"x86_64", "amd64"}:
        return PlatformInfo(os="linux", arch="x86_64", os_key="linux-x64")
    if normalized_system == "darwin" and normalized_machine in {"arm64", "aarch64"}:
        return PlatformInfo(os="darwin", arch="arm64", os_key="mac-arm")
    if normalized_system == "darwin" and normalized_machine in {"x86_64", "amd64"}:
        return PlatformInfo(os="darwin", arch="x86_64", os_key="mac-x86")
    if normalized_system in {"windows", "win32"} and normalized_machine in {"amd64", "x86_64"}:
        return PlatformInfo(os="windows", arch="x86_64", os_key="win-x64")

    raise UnsupportedPlatformError(f"Unsupported platform: {system} {machine}")


def resolve_bundled_python(root: str | Path, platform_info: PlatformInfo | None = None) -> Path:
    root_path = Path(root)
    info = platform_info or detect_platform()
    try:
        return root_path / RUNTIME_SPECS[info.os_key].python_executable
    except KeyError as exc:
        raise UnsupportedPlatformError(f"Unsupported platform key: {info.os_key}") from exc


def get_runtime_spec(platform_info: PlatformInfo | str) -> RuntimeSpec:
    os_key = platform_info if isinstance(platform_info, str) else platform_info.os_key
    try:
        return RUNTIME_SPECS[os_key]
    except KeyError as exc:
        raise UnsupportedPlatformError(f"Unsupported platform key: {os_key}") from exc


def resolve_venv_python(venv_dir: str | Path, platform_info: PlatformInfo | str | None = None) -> Path:
    target = Path(venv_dir)
    if platform_info is None:
        info = detect_platform()
    elif isinstance(platform_info, str):
        info = get_runtime_spec(platform_info).platform
    else:
        info = platform_info
    if info.os_key == "win-x64":
        return target / "Scripts" / "python.exe"
    return target / "bin" / "python"
