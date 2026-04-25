from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .filesafe import RecoveryResult, atomic_write_json, load_json_or_recover, load_toml_or_recover


ALLOWED_AGENT_MODES = {"chat", "architect", "agent"}


def default_user_settings() -> dict[str, Any]:
    return {
        "user_name": "",
        "agent_name": "InfiniteAI",
        "agent_mode": "architect",
        "brave_search_api_key": "",
        "auto_update_check": False,
        "model_tier_override": None,
        "gpu_mode": "auto",
        "onboarding_completed": False,
    }


def default_mcp_toml() -> str:
    return (
        "# InfiniteAI MCP registry\n"
        "[servers]\n"
        "\n"
        "[servers.search]\n"
        "enabled = true\n"
        "path = \"mcp_servers/search/server.py\"\n"
        "\n"
        "[servers.self]\n"
        "enabled = true\n"
        "path = \"mcp_servers/self/server.py\"\n"
        "\n"
        "[servers.shell]\n"
        "enabled = true\n"
        "path = \"mcp_servers/shell/server.py\"\n"
    )


def user_settings_exists(root: str | Path) -> bool:
    return (Path(root) / "config" / "user_settings.json").exists()


def read_user_settings_if_exists(root: str | Path) -> dict[str, Any] | None:
    path = Path(root) / "config" / "user_settings.json"
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return _normalize_user_settings(raw)


def load_user_settings(root: str | Path) -> RecoveryResult:
    root_path = Path(root)
    config_dir = root_path / "config"
    result = load_json_or_recover(
        config_dir / "user_settings.json",
        default_user_settings,
        config_dir / "backups",
    )
    data = _normalize_user_settings(result.data)
    if data != result.data:
        atomic_write_json(result.path, data)
        result = RecoveryResult(
            path=result.path,
            recovered=True,
            backup_path=result.backup_path,
            message="Recovered user_settings.json: invalid settings were replaced with safe defaults.",
            data=data,
        )
    return result


def load_mcp_config(root: str | Path) -> RecoveryResult:
    root_path = Path(root)
    config_dir = root_path / "config"
    return load_toml_or_recover(config_dir / "mcp.toml", default_mcp_toml, config_dir / "backups")


def _normalize_user_settings(data: Any) -> dict[str, Any]:
    defaults = default_user_settings()
    if not isinstance(data, dict):
        return defaults

    mode = data.get("agent_mode", defaults["agent_mode"])
    if mode not in ALLOWED_AGENT_MODES:
        mode = defaults["agent_mode"]

    normalized: dict[str, Any] = {
        "agent_mode": mode,
        "auto_update_check": bool(data.get("auto_update_check", defaults["auto_update_check"])),
    }
    optional_normalizers = {
        "user_name": lambda value: str(value).strip(),
        "agent_name": lambda value: str(value).strip() or defaults["agent_name"],
        "brave_search_api_key": lambda value: str(value).strip(),
        "model_tier_override": lambda value: value,
        "gpu_mode": lambda value: str(value).strip() or defaults["gpu_mode"],
        "onboarding_completed": lambda value: bool(value),
    }
    for key, normalizer in optional_normalizers.items():
        if key in data:
            normalized[key] = normalizer(data[key])
    return normalized
