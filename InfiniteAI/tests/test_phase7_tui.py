from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.aider_config import write_aider_config
from tools.mode_manager import get_mode


class Phase7TUITests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        try:
            from ui.launcher import InfiniteAILauncher
        except ModuleNotFoundError as exc:  # pragma: no cover - dependency gate
            self.skipTest(f"Textual is not installed: {exc}")
        self.LauncherApp = InfiniteAILauncher

    async def test_launcher_renders_core_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root)
            app = self.LauncherApp(root)
            async with app.run_test(size=(100, 30)) as pilot:
                await pilot.pause()
                self.assertIn("Mode: ARCHITECT", app.title)
                self.assertIn("Project: demo", app.title)
                status = app.query_one("#status-bar")
                self.assertIn("Model 7B", str(status.render()))
                self.assertIn("Port 11434", str(status.render()))

    async def test_resize_prompt_appears_below_minimum(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root)
            app = self.LauncherApp(root)
            async with app.run_test(size=(70, 20)) as pilot:
                await pilot.pause()
                warning = app.query_one("#resize-warning")
                self.assertTrue(warning.display)
                self.assertIn("80x24", str(warning.render()))

    async def test_ctrl_l_cycles_mode_and_persists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root)
            app = self.LauncherApp(root)
            async with app.run_test(size=(100, 30)) as pilot:
                await pilot.pause()
                await pilot.press("ctrl+l")
                await pilot.pause()
                self.assertEqual(get_mode(root).mode, "agent")
                self.assertIn("Mode: AGENT", app.title)

    async def test_machine_manager_blocked_in_docker_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root)
            with patch.dict("os.environ", {"INFINITEAI_MODE": "docker"}, clear=False):
                app = self.LauncherApp(root)
                async with app.run_test(size=(100, 30)) as pilot:
                    await pilot.pause()
                    output = app.query_one("#output-panel")
                    before = len(output.lines)
                    await pilot.press("ctrl+h")
                    await pilot.pause()
                    self.assertEqual(len(output.lines), before)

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
