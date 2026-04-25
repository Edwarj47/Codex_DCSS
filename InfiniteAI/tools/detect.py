from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from .runtime import PlatformInfo, map_platform


ALLOWED_MODEL_TIERS = ("32B", "14B", "7B")


@dataclass(frozen=True)
class RamInfo:
    total_gb: float
    available_gb: float
    fallback_used: bool = False


@dataclass(frozen=True)
class GpuInfo:
    gpu_type: str
    vram_mb: int
    binary_suffix: str
    n_gpu_layers_auto: int


@dataclass(frozen=True)
class DriveBenchmark:
    write_mbps: float
    read_mbps: float
    average_mbps: float
    warned: bool


def detect_os_arch() -> PlatformInfo:
    return map_platform(platform.system(), platform.machine())


def detect_ram() -> RamInfo:
    if platform.system().lower() == "linux":
        parsed = _read_linux_meminfo(Path("/proc/meminfo"))
        if parsed is not None:
            return parsed

    total = _safe_int(getattr(os, "sysconf", lambda _name: 0)("SC_PHYS_PAGES"))
    page_size = _safe_int(getattr(os, "sysconf", lambda _name: 0)("SC_PAGE_SIZE"))
    if total > 0 and page_size > 0:
        total_gb = _bytes_to_gb(total * page_size)
        return RamInfo(total_gb=total_gb, available_gb=max(1.0, total_gb * 0.5), fallback_used=True)

    return RamInfo(total_gb=8.0, available_gb=4.0, fallback_used=True)


def detect_gpu() -> GpuInfo:
    system = platform.system().lower()
    machine = platform.machine().lower()
    if system == "darwin" and machine in {"arm64", "aarch64"}:
        return GpuInfo("apple", -1, "", 999)

    nvidia = _detect_nvidia()
    if nvidia is not None:
        return nvidia

    if shutil.which("vulkaninfo") or Path("/dev/dri").exists():
        return GpuInfo("vulkan", 0, "-vulkan", 0)

    return GpuInfo("none", 0, "", 0)


def choose_model_tier(available_gb: float, override: str | None = None) -> str:
    if override is not None:
        normalized = override.upper()
        if normalized not in ALLOWED_MODEL_TIERS:
            raise ValueError(f"Unsupported model tier override: {override}")
        return normalized

    if available_gb >= 28:
        return "32B"
    if available_gb >= 12:
        return "14B"
    return "7B"


def fallback_tiers(preferred_tier: str) -> list[str]:
    preferred = preferred_tier.upper()
    if preferred not in ALLOWED_MODEL_TIERS:
        raise ValueError(f"Unsupported preferred tier: {preferred_tier}")
    tiers = list(ALLOWED_MODEL_TIERS)
    return tiers[tiers.index(preferred) :]


def benchmark_drive(logs_dir: str | Path, size_mb: int = 100) -> DriveBenchmark:
    directory = Path(logs_dir)
    directory.mkdir(parents=True, exist_ok=True)
    chunk = b"\0" * (1024 * 1024)
    temp_path = Path(tempfile.mkstemp(prefix="drive_benchmark_", suffix=".tmp", dir=directory)[1])
    try:
        start = time.perf_counter()
        with open(temp_path, "wb") as handle:
            for _ in range(size_mb):
                handle.write(chunk)
            handle.flush()
            os.fsync(handle.fileno())
        write_elapsed = max(time.perf_counter() - start, 0.001)

        start = time.perf_counter()
        with open(temp_path, "rb") as handle:
            while handle.read(1024 * 1024):
                pass
        read_elapsed = max(time.perf_counter() - start, 0.001)
    finally:
        temp_path.unlink(missing_ok=True)

    write_mbps = size_mb / write_elapsed
    read_mbps = size_mb / read_elapsed
    average = (write_mbps + read_mbps) / 2.0
    return DriveBenchmark(write_mbps=write_mbps, read_mbps=read_mbps, average_mbps=average, warned=average < 150.0)


def _read_linux_meminfo(path: Path) -> RamInfo | None:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None

    values: dict[str, int] = {}
    for line in lines:
        key, _, rest = line.partition(":")
        if not rest:
            continue
        parts = rest.strip().split()
        if parts:
            values[key] = _safe_int(parts[0]) * 1024

    total = values.get("MemTotal")
    available = values.get("MemAvailable")
    if not total or not available:
        return None
    return RamInfo(total_gb=_bytes_to_gb(total), available_gb=_bytes_to_gb(available))


def _detect_nvidia() -> GpuInfo | None:
    if shutil.which("nvidia-smi") is None:
        return None
    try:
        output = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            text=True,
            timeout=5,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return None

    values = [_safe_int(line.strip()) for line in output.splitlines() if line.strip()]
    vram_mb = max(values) if values else 0
    return GpuInfo("nvidia", vram_mb, "-cuda", 0)


def _safe_int(value: object) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _bytes_to_gb(value: int) -> float:
    return round(value / (1024**3), 2)
