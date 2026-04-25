from __future__ import annotations

import inspect
from dataclasses import dataclass
from typing import Awaitable, Callable, Protocol

from .memory import MemoryEntry, MemoryManager


class ResettableSession(Protocol):
    async def reset(self) -> None: ...

    async def stop(self) -> int: ...


StopCallback = Callable[[], None | Awaitable[None]]


@dataclass
class SessionLifecycle:
    memory: MemoryManager
    agent_name: str
    active_project: str
    user_name: str | None = None
    aider_session: ResettableSession | None = None
    stop_llama: StopCallback | None = None

    async def on_launch(self) -> list[MemoryEntry]:
        self.memory.ensure_bootstrap_memory(
            agent_name=self.agent_name,
            active_project=self.active_project,
            user_name=self.user_name,
        )
        return self.memory.wake_up(active_project=self.active_project, agent_name=self.agent_name)

    async def on_task_complete(self, summary: str) -> MemoryEntry:
        return self.memory.diary_write(
            active_project=self.active_project,
            agent_name=self.agent_name,
            entry=summary,
            topic="task",
        )

    async def on_new_session(self, summary: str) -> MemoryEntry:
        entry = self.memory.mine_session(
            active_project=self.active_project,
            agent_name=self.agent_name,
            summary=summary,
            topic="session_reset",
        )
        if self.aider_session is not None:
            await self.aider_session.reset()
        return entry

    async def on_quit(self, summary: str) -> MemoryEntry:
        entry = self.memory.mine_session(
            active_project=self.active_project,
            agent_name=self.agent_name,
            summary=summary,
            topic="session_quit",
        )
        if self.aider_session is not None:
            await self.aider_session.stop()
        if self.stop_llama is not None:
            result = self.stop_llama()
            if inspect.isawaitable(result):
                await result
        return entry
