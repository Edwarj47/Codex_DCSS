from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .bootstrap import is_docker_mode
from .config import (
    ALLOWED_AGENT_MODES,
    default_user_settings,
    load_user_settings,
    read_user_settings_if_exists,
    user_settings_exists,
)
from .detect import detect_gpu, detect_ram
from .filesafe import atomic_write_json
from .memory import MemoryManager


@dataclass(frozen=True)
class OnboardingContext:
    suggested_model_tier: str
    gpu_type: str
    gpu_mode: str
    drive_speed_mbps: float | None
    docker_mode: bool


@dataclass(frozen=True)
class OnboardingAnswers:
    user_name: str
    agent_name: str
    agent_mode: str = "architect"
    brave_search_api_key: str = ""
    auto_update_check: bool = False
    model_tier_override: str | None = None
    gpu_mode: str = "auto"


def onboarding_required(root: str | Path) -> bool:
    return not user_settings_exists(root)


def build_onboarding_context(root: str | Path) -> OnboardingContext:
    root_path = Path(root)
    settings = read_user_settings_if_exists(root_path) or default_user_settings()
    ram = detect_ram()
    gpu = detect_gpu()
    profile = _load_latest_profile(root_path)
    return OnboardingContext(
        suggested_model_tier=str(profile.get("model_tier", _choose_model_tier(ram.available_gb))) if profile else _choose_model_tier(ram.available_gb),
        gpu_type=gpu.gpu_type,
        gpu_mode=str(profile.get("gpu", {}).get("mode", settings.get("gpu_mode", "auto"))) if profile else str(settings.get("gpu_mode", "auto")),
        drive_speed_mbps=float(profile["drive_speed_mbps"]) if profile and "drive_speed_mbps" in profile else None,
        docker_mode=is_docker_mode(),
    )


def complete_onboarding(root: str | Path, answers: OnboardingAnswers) -> dict[str, Any]:
    root_path = Path(root)
    normalized_mode = answers.agent_mode.lower().strip() or "architect"
    if normalized_mode not in ALLOWED_AGENT_MODES:
        raise ValueError(f"Unsupported agent mode: {answers.agent_mode}")

    settings = default_user_settings()
    settings.update(
        {
            "user_name": answers.user_name.strip(),
            "agent_name": answers.agent_name.strip() or settings["agent_name"],
            "agent_mode": normalized_mode,
            "brave_search_api_key": answers.brave_search_api_key.strip(),
            "auto_update_check": bool(answers.auto_update_check),
            "model_tier_override": answers.model_tier_override,
            "gpu_mode": answers.gpu_mode.strip() or "auto",
            "onboarding_completed": True,
        }
    )

    config_dir = root_path / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(config_dir / "user_settings.json", settings)
    _persist_machine_preferences(root_path, settings)

    active_project = _read_active_project(root_path)
    memory = MemoryManager(root_path)
    memory.ensure_bootstrap_memory(
        agent_name=settings["agent_name"],
        active_project=active_project,
        user_name=settings["user_name"],
    )
    return settings


def ensure_onboarding_defaults(root: str | Path) -> dict[str, Any]:
    result = load_user_settings(root)
    return dict(result.data)


def _read_active_project(root: Path) -> str:
    path = root / "workspace" / ".active_project"
    if path.exists():
        value = path.read_text(encoding="utf-8").strip()
        if value:
            return value
    return "default"


def _choose_model_tier(available_gb: float) -> str:
    if available_gb >= 24:
        return "32B"
    if available_gb >= 12:
        return "14B"
    return "7B"


def _load_latest_profile(root: Path) -> dict[str, Any] | None:
    machines_dir = root / "machines"
    candidates = sorted(p for p in machines_dir.glob("*/profile.json") if p.is_file())
    if not candidates:
        return None
    latest = max(candidates, key=lambda p: p.stat().st_mtime)
    import json

    return json.loads(latest.read_text(encoding="utf-8"))


def _persist_machine_preferences(root: Path, settings: dict[str, Any]) -> None:
    profile = _load_latest_profile(root)
    if profile is None:
        return
    import json

    candidates = sorted(p for p in (root / "machines").glob("*/profile.json") if p.is_file())
    latest = max(candidates, key=lambda p: p.stat().st_mtime)
    profile["model_override"] = settings["model_tier_override"]
    gpu = dict(profile.get("gpu", {}))
    gpu["mode"] = settings["gpu_mode"]
    profile["gpu"] = gpu
    atomic_write_json(latest, profile)
