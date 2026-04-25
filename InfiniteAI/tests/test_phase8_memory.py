from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.aider_config import write_aider_config
from tools.memory import MemoryManager
from tools.session_lifecycle import SessionLifecycle


class RecordingMemoryManager(MemoryManager):
    def __init__(self, root: str | Path, events: list[str]) -> None:
        super().__init__(root)
        self.events = events

    def mine_session(
        self,
        *,
        active_project: str,
        agent_name: str,
        summary: str,
        topic: str = "session",
    ):
        self.events.append(f"mine:{topic}")
        return super().mine_session(
            active_project=active_project,
            agent_name=agent_name,
            summary=summary,
            topic=topic,
        )


class FakeAiderSession:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    async def reset(self) -> None:
        self.events.append("reset")

    async def stop(self) -> int:
        self.events.append("stop")
        return 0


class Phase8MemoryLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_launch_creates_bootstrap_memory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = MemoryManager(root)
            lifecycle = SessionLifecycle(memory=memory, agent_name="InfiniteAI", active_project="demo")

            entries = await lifecycle.on_launch()

            self.assertEqual(entries, [])
            bootstrap = root / "mempalace" / "palace" / "bootstrap" / "bootstrap_memory.json"
            self.assertTrue(bootstrap.exists())
            self.assertIn('"agent_name": "InfiniteAI"', bootstrap.read_text(encoding="utf-8"))

    async def test_new_session_mines_before_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            events: list[str] = []
            memory = RecordingMemoryManager(root, events)
            lifecycle = SessionLifecycle(
                memory=memory,
                agent_name="InfiniteAI",
                active_project="demo",
                aider_session=FakeAiderSession(events),
            )

            await lifecycle.on_new_session("reset summary")

            self.assertEqual(events, ["mine:session_reset", "reset"])
            entries = memory.read_recent_entries(active_project="demo", agent_name="InfiniteAI")
            self.assertEqual(entries[-1].topic, "session_reset")

    async def test_quit_mines_before_aider_stop_and_llama_teardown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            events: list[str] = []
            memory = RecordingMemoryManager(root, events)

            def stop_llama() -> None:
                events.append("llama")

            lifecycle = SessionLifecycle(
                memory=memory,
                agent_name="InfiniteAI",
                active_project="demo",
                aider_session=FakeAiderSession(events),
                stop_llama=stop_llama,
            )

            await lifecycle.on_quit("quit summary")

            self.assertEqual(events, ["mine:session_quit", "stop", "llama"])
            entries = memory.read_recent_entries(active_project="demo", agent_name="InfiniteAI")
            self.assertEqual(entries[-1].topic, "session_quit")


class Phase8MemoryTUITests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        try:
            from ui.launcher import InfiniteAILauncher
        except ModuleNotFoundError as exc:  # pragma: no cover - dependency gate
            self.skipTest(f"Textual is not installed: {exc}")
        self.LauncherApp = InfiniteAILauncher

    async def test_launcher_bootstrap_runs_on_mount(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root)
            app = self.LauncherApp(root)

            async with app.run_test(size=(100, 30)) as pilot:
                await pilot.pause()
                bootstrap = root / "mempalace" / "palace" / "bootstrap" / "bootstrap_memory.json"
                self.assertTrue(bootstrap.exists())
                memory_panel = app.query_one("#memory-panel")
                self.assertIn("No stored memory yet.", str(memory_panel.render()))

    async def test_ctrl_s_saves_memory_entry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root)
            app = self.LauncherApp(root)

            async with app.run_test(size=(100, 30)) as pilot:
                await pilot.pause()
                input_box = app.query_one("#input-box")
                input_box.value = "remember this change"
                await pilot.press("ctrl+s")
                await pilot.pause()
                memory_panel = app.query_one("#memory-panel")
                self.assertIn("remember this change", str(memory_panel.render()))

    async def test_ctrl_n_mines_before_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root)
            events: list[str] = []
            app = self.LauncherApp(root)

            async with app.run_test(size=(100, 30)) as pilot:
                await pilot.pause()
                app.lifecycle = SessionLifecycle(
                    memory=RecordingMemoryManager(root, events),
                    agent_name="InfiniteAI",
                    active_project="demo",
                    aider_session=FakeAiderSession(events),
                )
                await pilot.press("ctrl+n")
                await pilot.pause()
                self.assertEqual(events, ["mine:session_reset", "reset"])

    def _seed_root(self, root: Path) -> None:
        (root / "config").mkdir(parents=True)
        (root / "workspace").mkdir(parents=True)
        (root / "models").mkdir(parents=True)
        (root / "logs").mkdir(parents=True)
        (root / "machines" / "demo-machine").mkdir(parents=True)
        (root / "workspace" / ".active_project").write_text("demo\n", encoding="utf-8")
        (root / "config" / "user_settings.json").write_text(
            '{"agent_mode":"architect","auto_update_check":false}\n',
            encoding="utf-8",
        )
        (root / "models" / "manifest.json").write_text(
            '[{"filename":"qwen2.5-coder-7b-q4_k_m.gguf","name":"qwen2.5-coder-7b","tier":"7B","size_gb":4.36,"layers":28,"recommended_ctx":8192,"sha256":""}]',
            encoding="utf-8",
        )
        (root / "models" / "qwen2.5-coder-7b-q4_k_m.gguf").write_text("fake", encoding="utf-8")
        (root / "machines" / "demo-machine" / "profile.json").write_text(
            '{"machine_id":"demo-machine","model_tier":"7B","llama_port":11434,"drive_speed_mbps":500.0}',
            encoding="utf-8",
        )
        write_aider_config(root, port=11434, model_name="qwen2.5-coder-7b", mode="architect")


if __name__ == "__main__":
    unittest.main()
