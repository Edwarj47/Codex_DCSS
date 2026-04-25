from __future__ import annotations

import importlib
import importlib.util
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None  # type: ignore[assignment]


ToolCallable = Callable[..., dict[str, Any]]


@dataclass(frozen=True)
class ServerDefinition:
    name: str
    enabled: bool
    path: Path


def load_server_registry(root: str | Path) -> list[ServerDefinition]:
    config_path = Path(root) / "config" / "mcp.toml"
    if tomllib is None:
        raise RuntimeError("MCP registry loading requires Python 3.11+ tomllib")
    data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    servers = data.get("servers", {})
    definitions: list[ServerDefinition] = []
    for name, entry in servers.items():
        if not isinstance(entry, dict):
            continue
        definitions.append(
            ServerDefinition(
                name=name,
                enabled=bool(entry.get("enabled", False)),
                path=Path(root) / str(entry.get("path", "")),
            )
        )
    return definitions


def load_server_tools(root: str | Path, server_name: str) -> dict[str, ToolCallable]:
    registry = {entry.name: entry for entry in load_server_registry(root)}
    if server_name not in registry:
        raise KeyError(f"Unknown MCP server: {server_name}")
    entry = registry[server_name]
    if not entry.enabled:
        raise RuntimeError(f"MCP server is disabled: {server_name}")

    relative_path = entry.path.relative_to(Path(root))
    module_name = ".".join(relative_path.with_suffix("").parts)
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError:
        spec = importlib.util.spec_from_file_location(f"infiniteai_mcp_{server_name}", entry.path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Unable to load MCP server module: {entry.path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    if not hasattr(module, "get_server_tools"):
        raise RuntimeError(f"MCP server module missing get_server_tools(): {entry.path}")
    tools = module.get_server_tools(Path(root))
    if not isinstance(tools, dict):
        raise RuntimeError(f"MCP server tools must be a dict: {entry.path}")
    return tools


def call_server_tool(root: str | Path, server_name: str, tool_name: str, **kwargs: Any) -> dict[str, Any]:
    tools = load_server_tools(root, server_name)
    if tool_name not in tools:
        raise KeyError(f"Unknown tool {tool_name} on MCP server {server_name}")
    return tools[tool_name](**kwargs)
