from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def log_mcp_event(root: str | Path, server: str, tool: str, status: str, payload: dict[str, Any]) -> None:
    root_path = Path(root)
    log_path = root_path / "logs" / "mcp-servers.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "ts": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "server": server,
        "tool": tool,
        "status": status,
        **payload,
    }
    with open(log_path, "a", encoding="utf-8") as handle:
        handle.write("INFINITEAI_MCP " + json.dumps(record, sort_keys=True) + "\n")
