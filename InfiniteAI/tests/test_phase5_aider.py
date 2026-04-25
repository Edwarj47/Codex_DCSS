from __future__ import annotations

import asyncio
import os
import tempfile
import textwrap
import unittest
from pathlib import Path

from tools.aider_config import build_aider_command, write_aider_config
from tools.aider_runner import AsyncAiderSession


class Phase5AiderConfigTests(unittest.TestCase):
    def test_write_aider_config_points_at_local_endpoint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config = write_aider_config(tmp, port=11435, model_name="qwen2.5-coder-7b", mode="architect")
            text = config.path.read_text(encoding="utf-8")

            self.assertEqual(config.api_base, "http://127.0.0.1:11435/v1")
            self.assertIn('model: "openai/qwen2.5-coder-7b"', text)
            self.assertIn('openai-api-base: "http://127.0.0.1:11435/v1"', text)
            self.assertIn("openai-api-key: local-not-used", text)
            self.assertIn("architect: true", text)
            self.assertIn("auto-commits: false", text)
            self.assertIn("analytics-disable: true", text)

    def test_modes_map_to_non_mutating_and_agent_settings(self) -> None:
        self.assertIn("dry-run: true", write_aider_config_text(mode="chat"))
        self.assertIn("auto-commits: true", write_aider_config_text(mode="agent"))

    def test_command_uses_config_and_workspace(self) -> None:
        command = build_aider_command(
            aider_executable="aider",
            config_path="/tmp/.aider.conf.yml",
            workspace="/tmp/workspace",
            extra_args=["--watch-files"],
        )
        self.assertEqual(command[:4], ["aider", "--config", "/tmp/.aider.conf.yml", "--no-gitignore"])
        self.assertIn("--no-check-update", command)
        self.assertIn("--watch-files", command)
        self.assertEqual(command[-1], "/tmp/workspace")


class Phase5AiderRunnerTests(unittest.IsolatedAsyncioTestCase):
    async def test_async_runner_streams_stdout_and_stderr(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = _write_fake_aider(Path(tmp))
            events: list[tuple[str, str]] = []

            async def on_output(stream: str, text: str) -> None:
                events.append((stream, text.strip()))

            session = AsyncAiderSession([str(fake)], cwd=tmp, on_output=on_output)
            await session.start()
            await session.send("hello")
            await asyncio.wait_for(_wait_for_event(events, "stdout", "OUT:hello"), timeout=3)
            await asyncio.wait_for(_wait_for_event(events, "stderr", "ERR:hello"), timeout=3)
            code = await session.stop()

            self.assertIn(code, {-15, 0})
            self.assertFalse(session.is_running)

    async def test_reset_restarts_aider_process(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = _write_fake_aider(Path(tmp))
            events: list[tuple[str, str]] = []

            session = AsyncAiderSession([str(fake)], cwd=tmp, on_output=lambda stream, text: events.append((stream, text.strip())))
            await session.start()
            first_pid = session.process.pid if session.process else None
            await session.reset()
            second_pid = session.process.pid if session.process else None
            await session.send("after-reset")
            await asyncio.wait_for(_wait_for_event(events, "stdout", "OUT:after-reset"), timeout=3)
            await session.stop()

            self.assertIsNotNone(first_pid)
            self.assertIsNotNone(second_pid)
            self.assertNotEqual(first_pid, second_pid)


def write_aider_config_text(mode: str) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        return write_aider_config(tmp, port=11434, model_name="qwen", mode=mode).path.read_text(encoding="utf-8")


def _write_fake_aider(root: Path) -> Path:
    script = root / "fake-aider.py"
    script.write_text(
        textwrap.dedent(
            """\
            #!/usr/bin/env python3
            import sys

            print("READY", flush=True)
            for line in sys.stdin:
                text = line.strip()
                print(f"OUT:{text}", flush=True)
                print(f"ERR:{text}", file=sys.stderr, flush=True)
            """
        ),
        encoding="utf-8",
    )
    os.chmod(script, 0o755)
    return script


async def _wait_for_event(events: list[tuple[str, str]], stream: str, text: str) -> None:
    while True:
        if (stream, text) in events:
            return
        await asyncio.sleep(0.01)


if __name__ == "__main__":
    unittest.main()
