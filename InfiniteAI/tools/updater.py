from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None  # type: ignore[assignment]

from .config import read_user_settings_if_exists
from .filesafe import atomic_write_text


UPDATE_TIMEOUT_SECONDS = 5
ALLOWED_UPDATE_PREFIXES = (
    "ui/",
    "tools/",
    "mcp_servers/",
    "config/system_prompt.md",
    "config/mcp.toml",
)


@dataclass(frozen=True)
class UpdateCheckResult:
    allowed: bool
    available: bool
    message: str
    manifest: dict[str, Any] | None = None


def check_for_updates(
    root: str | Path,
    *,
    manual: bool = False,
    manifest_url: str | None = None,
) -> UpdateCheckResult:
    root_path = Path(root)
    settings = read_user_settings_if_exists(root_path) or {}
    if not manual and not bool(settings.get("auto_update_check", False)):
        return UpdateCheckResult(False, False, "Update checks are disabled unless requested or enabled in settings.")

    url = manifest_url or settings.get("update_manifest_url") or ""
    if not url:
        return UpdateCheckResult(True, False, "No update manifest URL is configured.")

    try:
        with urllib.request.urlopen(url, timeout=UPDATE_TIMEOUT_SECONDS) as response:
            manifest = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        return UpdateCheckResult(True, False, f"Update check failed: {exc}")

    files = manifest.get("files", [])
    if not isinstance(files, list) or not files:
        return UpdateCheckResult(True, False, "Update manifest is valid but contains no file updates.", manifest)
    return UpdateCheckResult(True, True, "Update manifest is available.", manifest)


def apply_updates(
    root: str | Path,
    *,
    manifest: dict[str, Any],
    manual: bool = False,
) -> list[str]:
    root_path = Path(root)
    settings = read_user_settings_if_exists(root_path) or {}
    if not manual and not bool(settings.get("auto_update_check", False)):
        raise RuntimeError("Updates are disabled unless requested or enabled in settings.")

    changed: list[str] = []
    for item in manifest.get("files", []):
        path = str(item.get("path", ""))
        content = str(item.get("content", ""))
        _validate_update_path(path)
        target = root_path / path
        if path == "config/mcp.toml":
            content = _merge_mcp_config(target, content)
        atomic_write_text(target, content)
        changed.append(path)
    return changed


def _validate_update_path(path: str) -> None:
    if not any(path == prefix.rstrip("/") or path.startswith(prefix) for prefix in ALLOWED_UPDATE_PREFIXES):
        raise ValueError(f"Update path is outside the allowed scope: {path}")
    if path.startswith("workspace/") or path.startswith("models/") or path.startswith("machines/") or path.startswith("mempalace/"):
        raise ValueError(f"Update path is not allowed: {path}")


def _merge_mcp_config(existing_path: Path, incoming_text: str) -> str:
    if tomllib is None:
        raise RuntimeError("TOML merge requires Python 3.11+ tomllib")
    incoming = tomllib.loads(incoming_text)
    current = tomllib.loads(existing_path.read_text(encoding="utf-8")) if existing_path.exists() else {"servers": {}}
    servers = dict(current.get("servers", {}))
    servers.update(incoming.get("servers", {}))
    lines = ["# InfiniteAI MCP registry", "[servers]", ""]
    for name in sorted(servers):
        entry = servers[name]
        lines.append(f"[servers.{name}]")
        lines.append(f"enabled = {'true' if entry.get('enabled', False) else 'false'}")
        lines.append(f'path = "{entry.get("path", "")}"')
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
