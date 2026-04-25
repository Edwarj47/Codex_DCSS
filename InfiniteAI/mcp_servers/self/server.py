from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None  # type: ignore[assignment]

from tools.filesafe import atomic_write_json, atomic_write_text
from tools.mcp_logging import log_mcp_event
from tools.mcp_registry import load_server_registry, load_server_tools


SAFE_NAME = re.compile(r"^[A-Za-z0-9._/-]+$")


def get_server_tools(root: Path) -> dict[str, Any]:
    return {
        "self_read_config": lambda **kwargs: self_read_config(root, **kwargs),
        "self_write_config": lambda **kwargs: self_write_config(root, **kwargs),
        "self_register_server": lambda **kwargs: self_register_server(root, **kwargs),
        "self_reload_server": lambda **kwargs: self_reload_server(root, **kwargs),
        "self_list_servers": lambda **kwargs: self_list_servers(root, **kwargs),
        "self_edit_system_prompt": lambda **kwargs: self_edit_system_prompt(root, **kwargs),
        "self_read_system_prompt": lambda **kwargs: self_read_system_prompt(root, **kwargs),
        "self_install_tool": lambda **kwargs: self_install_tool(root, **kwargs),
    }


def self_read_config(root: Path, target: str = "user_settings") -> dict[str, Any]:
    if target == "user_settings":
        path = root / "config" / "user_settings.json"
        data = json.loads(path.read_text(encoding="utf-8"))
    elif target == "mcp":
        path = root / "config" / "mcp.toml"
        if tomllib is None:
            raise RuntimeError("TOML support requires Python 3.11+ tomllib")
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    else:
        raise ValueError(f"Unsupported config target: {target}")
    log_mcp_event(root, "self", "self_read_config", "ok", {"target": target})
    return {"ok": True, "target": target, "data": data}


def self_write_config(root: Path, target: str, data: dict[str, Any], preview: bool = True) -> dict[str, Any]:
    if target not in {"user_settings", "mcp"}:
        raise ValueError(f"Unsupported config target: {target}")
    path = root / "config" / ("user_settings.json" if target == "user_settings" else "mcp.toml")
    backup_path = _backup_file(root, path)
    if preview:
        log_mcp_event(root, "self", "self_write_config", "preview", {"target": target, "backup": str(backup_path)})
        return {"ok": True, "preview": True, "target": target, "backup_path": str(backup_path)}
    if target == "user_settings":
        atomic_write_json(path, data)
    else:
        text = _render_mcp_toml(data)
        _validate_toml_text(text)
        atomic_write_text(path, text)
    log_mcp_event(root, "self", "self_write_config", "ok", {"target": target, "backup": str(backup_path)})
    return {"ok": True, "preview": False, "target": target, "backup_path": str(backup_path)}


def self_register_server(
    root: Path,
    name: str,
    path: str,
    enabled: bool = True,
    preview: bool = True,
) -> dict[str, Any]:
    _validate_name(name)
    _validate_name(path)
    config_path = root / "config" / "mcp.toml"
    if tomllib is None:
        raise RuntimeError("TOML support requires Python 3.11+ tomllib")
    data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    servers = data.setdefault("servers", {})
    servers[name] = {"enabled": enabled, "path": path}
    return self_write_config(root, "mcp", data, preview=preview)


def self_reload_server(root: Path, name: str) -> dict[str, Any]:
    tools = load_server_tools(root, name)
    log_mcp_event(root, "self", "self_reload_server", "ok", {"server": name, "tools": sorted(tools)})
    return {"ok": True, "server": name, "tools": sorted(tools)}


def self_list_servers(root: Path) -> dict[str, Any]:
    servers = [
        {"name": entry.name, "enabled": entry.enabled, "path": str(entry.path.relative_to(root))}
        for entry in load_server_registry(root)
    ]
    log_mcp_event(root, "self", "self_list_servers", "ok", {"count": len(servers)})
    return {"ok": True, "servers": servers}


def self_edit_system_prompt(root: Path, content: str, preview: bool = True) -> dict[str, Any]:
    path = root / "config" / "system_prompt.md"
    backup_path = _backup_file(root, path)
    if preview:
        log_mcp_event(root, "self", "self_edit_system_prompt", "preview", {"backup": str(backup_path)})
        return {"ok": True, "preview": True, "backup_path": str(backup_path)}
    atomic_write_text(path, content)
    log_mcp_event(root, "self", "self_edit_system_prompt", "ok", {"backup": str(backup_path)})
    return {"ok": True, "preview": False, "backup_path": str(backup_path)}


def self_read_system_prompt(root: Path) -> dict[str, Any]:
    path = root / "config" / "system_prompt.md"
    content = path.read_text(encoding="utf-8")
    log_mcp_event(root, "self", "self_read_system_prompt", "ok", {"size": len(content)})
    return {"ok": True, "content": content}


def self_install_tool(root: Path, package_name: str, preview: bool = True) -> dict[str, Any]:
    _validate_name(package_name)
    command = ["python", "-m", "pip", "install", package_name]
    if preview:
        log_mcp_event(root, "self", "self_install_tool", "preview", {"package": package_name})
        return {"ok": True, "preview": True, "command": command}
    result = subprocess.run(command, capture_output=True, text=True, timeout=120, check=False)
    status = "ok" if result.returncode == 0 else "error"
    log_mcp_event(root, "self", "self_install_tool", status, {"package": package_name, "returncode": result.returncode})
    return {
        "ok": result.returncode == 0,
        "preview": False,
        "command": command,
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def _backup_file(root: Path, path: Path) -> Path:
    backup_dir = root / "config" / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_path = backup_dir / f"{timestamp}_{path.name}"
    shutil.copy2(path, backup_path)
    return backup_path


def _validate_name(value: str) -> None:
    if not SAFE_NAME.fullmatch(value):
        raise ValueError(f"Unsafe name: {value}")


def _validate_toml_text(text: str) -> None:
    if tomllib is None:
        raise RuntimeError("TOML support requires Python 3.11+ tomllib")
    tomllib.loads(text)


def _render_mcp_toml(data: dict[str, Any]) -> str:
    lines = ["# InfiniteAI MCP registry", "[servers]", ""]
    servers = data.get("servers", {})
    for name in sorted(servers):
        entry = servers[name]
        lines.append(f"[servers.{name}]")
        lines.append(f"enabled = {'true' if entry.get('enabled', False) else 'false'}")
        lines.append(f'path = "{entry.get("path", "")}"')
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
