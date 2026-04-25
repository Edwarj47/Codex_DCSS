from __future__ import annotations

from pathlib import Path

from .mcp_registry import load_server_registry, load_server_tools


SERVER_DESCRIPTIONS = {
    "search": "Web, code, and documentation search tools.",
    "self": "Self-edit, config, and registry management tools.",
    "shell": "Workspace-bounded shell execution tools.",
}


def list_tool_servers(root: str | Path) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    for entry in load_server_registry(root):
        tools = load_server_tools(root, entry.name) if entry.enabled else {}
        results.append(
            {
                "name": entry.name,
                "enabled": entry.enabled,
                "tool_count": len(tools),
                "description": SERVER_DESCRIPTIONS.get(entry.name, ""),
                "path": str(entry.path.relative_to(Path(root))),
            }
        )
    return results


def get_tool_logs(root: str | Path) -> str:
    log_path = Path(root) / "logs" / "mcp-servers.log"
    if not log_path.exists():
        return ""
    return "\n".join(log_path.read_text(encoding="utf-8").splitlines()[-20:])
