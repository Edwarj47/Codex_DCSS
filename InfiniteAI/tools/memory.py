from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .filesafe import atomic_write_text


@dataclass(frozen=True)
class MemoryEntry:
    timestamp: str
    topic: str
    content: str


class MemoryManager:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.palace_root = self.root / "mempalace" / "palace"
        self.bootstrap_dir = self.palace_root / "bootstrap"
        self.projects_dir = self.palace_root / "projects"

    def ensure_bootstrap_memory(
        self,
        *,
        agent_name: str,
        active_project: str,
        user_name: str | None = None,
    ) -> None:
        self.bootstrap_dir.mkdir(parents=True, exist_ok=True)
        bootstrap_path = self.bootstrap_dir / "bootstrap_memory.json"
        if bootstrap_path.exists():
            return
        payload = {
            "created_at": _now(),
            "agent_name": agent_name,
            "user_name": user_name or "",
            "initial_project": active_project,
        }
        atomic_write_text(bootstrap_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")

    def wake_up(self, *, active_project: str, agent_name: str) -> list[MemoryEntry]:
        self.ensure_bootstrap_memory(agent_name=agent_name, active_project=active_project)
        return self.read_recent_entries(active_project=active_project, agent_name=agent_name, last_n=5)

    def diary_write(
        self,
        *,
        active_project: str,
        agent_name: str,
        entry: str,
        topic: str = "general",
    ) -> MemoryEntry:
        project_dir = self._project_dir(active_project)
        project_dir.mkdir(parents=True, exist_ok=True)
        diary_path = project_dir / f"{agent_name}.jsonl"
        record = {
            "timestamp": _now(),
            "topic": topic,
            "content": entry,
        }
        with open(diary_path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
        return MemoryEntry(timestamp=record["timestamp"], topic=topic, content=entry)

    def mine_session(
        self,
        *,
        active_project: str,
        agent_name: str,
        summary: str,
        topic: str = "session",
    ) -> MemoryEntry:
        return self.diary_write(active_project=active_project, agent_name=agent_name, entry=summary, topic=topic)

    def read_recent_entries(
        self,
        *,
        active_project: str,
        agent_name: str,
        last_n: int = 5,
    ) -> list[MemoryEntry]:
        diary_path = self._project_dir(active_project) / f"{agent_name}.jsonl"
        if not diary_path.exists():
            return []
        lines = [line for line in diary_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        entries = [json.loads(line) for line in lines[-last_n:]]
        return [
            MemoryEntry(
                timestamp=str(item.get("timestamp", "")),
                topic=str(item.get("topic", "general")),
                content=str(item.get("content", "")),
            )
            for item in entries
        ]

    def _project_dir(self, active_project: str) -> Path:
        return self.projects_dir / active_project / "diary"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
