from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .detect import GpuInfo
from .runtime import PlatformInfo


@dataclass(frozen=True)
class LlamaBinarySpec:
    asset_name: str
    archive_kind: str
    extracted_dir: Path
    executable: Path
    wrapper: Path | None = None


LLAMA_BINARY_SPECS = {
    "linux-x64": {
        "cpu": LlamaBinarySpec(
            asset_name="llama-b8855-bin-ubuntu-x64.tar.gz",
            archive_kind="tar.gz",
            extracted_dir=Path("bin/llama-b8855-linux-x64"),
            executable=Path("bin/llama-b8855-linux-x64/llama-server"),
            wrapper=Path("bin/llama-server-linux-cpu"),
        ),
    },
    "mac-arm": {
        "cpu": LlamaBinarySpec(
            asset_name="llama-b8855-bin-macos-arm64.tar.gz",
            archive_kind="tar.gz",
            extracted_dir=Path("bin/llama-b8855-mac-arm"),
            executable=Path("bin/llama-b8855-mac-arm/llama-server"),
            wrapper=Path("bin/llama-server-mac-arm"),
        ),
    },
    "mac-x86": {
        "cpu": LlamaBinarySpec(
            asset_name="llama-b8855-bin-macos-x64.tar.gz",
            archive_kind="tar.gz",
            extracted_dir=Path("bin/llama-b8855-mac-x86"),
            executable=Path("bin/llama-b8855-mac-x86/llama-server"),
            wrapper=Path("bin/llama-server-mac-x86"),
        ),
    },
    "win-x64": {
        "cpu": LlamaBinarySpec(
            asset_name="llama-b8855-bin-win-cpu-x64.zip",
            archive_kind="zip",
            extracted_dir=Path("bin/llama-b8855-win-x64"),
            executable=Path("bin/llama-b8855-win-x64/llama-server.exe"),
        ),
    },
}


def resolve_llama_binary(root: str | Path, platform_info: PlatformInfo, gpu: GpuInfo, gpu_mode: str = "auto") -> Path:
    root_path = Path(root)
    os_key = platform_info.os_key
    gpu_enabled = gpu_mode.lower() != "disabled" and gpu.gpu_type != "none"

    candidates: list[Path] = []
    if os_key == "linux-x64":
        if gpu_enabled and gpu.binary_suffix:
            candidates.append(root_path / "bin" / f"llama-server-linux{gpu.binary_suffix}")
        candidates.append(root_path / "bin" / "llama-b8855-linux-x64" / "llama-server")
        candidates.append(root_path / "bin" / "llama-server-linux-cpu")
        candidates.append(root_path / "bin" / "llama-b8855" / "llama-server")
    elif os_key == "win-x64":
        if gpu_enabled and gpu.binary_suffix:
            candidates.append(root_path / "bin" / f"llama-server-win{gpu.binary_suffix}.exe")
        candidates.append(root_path / "bin" / "llama-b8855-win-x64" / "llama-server.exe")
        candidates.append(root_path / "bin" / "llama-server-win-cpu.exe")
    elif os_key == "mac-arm":
        candidates.append(root_path / "bin" / "llama-server-mac-arm")
        candidates.append(root_path / "bin" / "llama-b8855-mac-arm" / "llama-server")
        candidates.append(root_path / "bin" / "llama-server-mac-arm")
    elif os_key == "mac-x86":
        candidates.append(root_path / "bin" / "llama-server-mac-x86")
        candidates.append(root_path / "bin" / "llama-b8855-mac-x86" / "llama-server")
        candidates.append(root_path / "bin" / "llama-server-mac-x86")
    else:
        raise ValueError(f"Unsupported platform key: {os_key}")

    for candidate in candidates:
        if candidate.exists():
            return candidate

    return candidates[-1]


def get_llama_binary_spec(platform_info: PlatformInfo | str, variant: str = "cpu") -> LlamaBinarySpec:
    os_key = platform_info if isinstance(platform_info, str) else platform_info.os_key
    try:
        return LLAMA_BINARY_SPECS[os_key][variant]
    except KeyError as exc:
        raise ValueError(f"Unsupported llama binary target: {os_key} {variant}") from exc
