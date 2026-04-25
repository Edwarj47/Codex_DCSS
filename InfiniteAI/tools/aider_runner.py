from __future__ import annotations

import asyncio
import os
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path


StreamCallback = Callable[[str, str], Awaitable[None] | None]


class AiderProcessError(RuntimeError):
    pass


@dataclass(frozen=True)
class AiderSessionInfo:
    command: list[str]
    cwd: Path


class AsyncAiderSession:
    def __init__(
        self,
        command: list[str],
        *,
        cwd: str | Path,
        on_output: StreamCallback | None = None,
        env: dict[str, str] | None = None,
    ) -> None:
        self.command = command
        self.cwd = Path(cwd)
        self.on_output = on_output
        self.env = env
        self.process: asyncio.subprocess.Process | None = None
        self._tasks: list[asyncio.Task[None]] = []

    @property
    def is_running(self) -> bool:
        return self.process is not None and self.process.returncode is None

    async def start(self) -> None:
        if self.is_running:
            raise AiderProcessError("Aider session is already running.")
        self.cwd.mkdir(parents=True, exist_ok=True)
        self.process = await asyncio.create_subprocess_exec(
            *self.command,
            cwd=str(self.cwd),
            env=self._subprocess_env(),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        assert self.process.stdout is not None
        assert self.process.stderr is not None
        self._tasks = [
            asyncio.create_task(self._stream_reader("stdout", self.process.stdout)),
            asyncio.create_task(self._stream_reader("stderr", self.process.stderr)),
        ]

    async def send(self, text: str) -> None:
        if not self.process or not self.process.stdin or self.process.returncode is not None:
            raise AiderProcessError("Aider session is not running.")
        self.process.stdin.write(text.encode("utf-8"))
        if not text.endswith("\n"):
            self.process.stdin.write(b"\n")
        await self.process.stdin.drain()

    async def stop(self, timeout: float = 5.0) -> int:
        if not self.process:
            return 0
        process = self.process
        if process.returncode is None:
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), timeout=timeout)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
        await self._finish_stream_tasks()
        return int(process.returncode or 0)

    async def reset(self) -> None:
        await self.stop()
        await self.start()

    async def wait(self) -> int:
        if not self.process:
            raise AiderProcessError("Aider session has not been started.")
        return_code = await self.process.wait()
        await self._finish_stream_tasks()
        return int(return_code)

    async def _stream_reader(self, stream_name: str, reader: asyncio.StreamReader) -> None:
        while True:
            chunk = await reader.readline()
            if not chunk:
                break
            text = chunk.decode("utf-8", "replace")
            if self.on_output:
                result = self.on_output(stream_name, text)
                if result is not None:
                    await result

    async def _finish_stream_tasks(self) -> None:
        if not self._tasks:
            return
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks = []

    def _subprocess_env(self) -> dict[str, str]:
        env = os.environ.copy()
        env["AIDER_ANALYTICS_DISABLE"] = "true"
        if self.env:
            env.update(self.env)
            env["AIDER_ANALYTICS_DISABLE"] = "true"
        return env
