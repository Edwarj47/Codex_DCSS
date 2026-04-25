from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .bootstrap import is_docker_mode
from .config import load_user_settings
from .detect import detect_gpu, detect_ram
from .mode_manager import get_mode, set_mode


@dataclass(frozen=True)
class LauncherState:
    agent_name: str
    mode: str
    model_tier: str
    model_name: str
    active_project: str
    gpu_label: str
    gpu_type: str
    ram_gb: float
    online: bool
    port: int
    usb_speed_mbps: float | None
    docker_mode: bool


def load_launcher_state(root: str | Path) -> LauncherState:
    root_path = Path(root)
    docker_mode = is_docker_mode()
    mode = get_mode(root_path).mode
    gpu = detect_gpu()
    ram = detect_ram()
    active_project = _read_active_project(root_path)
    profile = _load_profile_for_state(root_path, docker_mode)
    settings = load_user_settings(root_path).data
    model_tier = str(profile.get("model_tier", "7B")) if profile else _fallback_model_tier(root_path)
    port = int(profile.get("llama_port", 11434)) if profile else 11434
    usb_speed = float(profile["drive_speed_mbps"]) if profile and "drive_speed_mbps" in profile else None
    model_name = _resolve_model_name(root_path, model_tier)
    gpu_label = "●" if gpu.gpu_type != "none" else "○"
    return LauncherState(
        agent_name=str(settings.get("agent_name", "InfiniteAI")) or "InfiniteAI",
        mode=mode,
        model_tier=model_tier,
        model_name=model_name,
        active_project=active_project,
        gpu_label=gpu_label,
        gpu_type=gpu.gpu_type,
        ram_gb=ram.available_gb,
        online=True,
        port=port,
        usb_speed_mbps=usb_speed,
        docker_mode=docker_mode,
    )


def cycle_launcher_mode(root: str | Path) -> LauncherState:
    current = get_mode(root).mode
    order = ["chat", "architect", "agent"]
    next_mode = order[(order.index(current) + 1) % len(order)]
    set_mode(root, next_mode)
    return load_launcher_state(root)


def _read_active_project(root: Path) -> str:
    path = root / "workspace" / ".active_project"
    if path.exists():
        value = path.read_text(encoding="utf-8").strip()
        if value:
            return value
    return "default"


def _load_profile_for_state(root: Path, docker_mode: bool) -> dict[str, object] | None:
    if docker_mode:
        machines_dir = root / "machines"
        if not machines_dir.exists():
            return None
        for profile_path in sorted(machines_dir.glob("*/profile.json")):
            if profile_path.is_file():
                return json.loads(profile_path.read_text(encoding="utf-8"))
        return None

    machines_dir = root / "machines"
    if not machines_dir.exists():
        return None
    candidates = sorted(p for p in machines_dir.glob("*/profile.json") if p.is_file())
    if not candidates:
        return None
    latest = max(candidates, key=lambda p: p.stat().st_mtime)
    return json.loads(latest.read_text(encoding="utf-8"))


def _fallback_model_tier(root: Path) -> str:
    manifest = root / "models" / "manifest.json"
    if manifest.exists():
        data = json.loads(manifest.read_text(encoding="utf-8"))
        for entry in data:
            filename = entry.get("filename")
            if filename and (root / "models" / filename).exists():
                return str(entry.get("tier", "7B"))
    return "7B"


def _resolve_model_name(root: Path, tier: str) -> str:
    manifest = root / "models" / "manifest.json"
    if manifest.exists():
        data = json.loads(manifest.read_text(encoding="utf-8"))
        for entry in data:
            if str(entry.get("tier", "")).upper() == tier.upper():
                return str(entry.get("name", tier))
    return tier
