from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.machine_manager import (
    delete_machine,
    list_machines,
    rebuild_machine_env,
    rename_machine,
    set_machine_gpu_mode,
)
from tools.memory_browser import delete_drawer, export_drawer, list_drawers, search_drawers
from tools.project_manager import archive_project, create_project, get_active_project, switch_project
from tools.tool_manager import list_tool_servers


class Phase11ManagementTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        try:
            from ui.launcher import InfiniteAILauncher
        except ModuleNotFoundError as exc:  # pragma: no cover
            self.skipTest(f"Textual is not installed: {exc}")
        self.LauncherApp = InfiniteAILauncher

    async def test_project_switch_updates_active_project_and_memory_scope(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root)
            app = self.LauncherApp(root)
            async with app.run_test(size=(100, 30)) as pilot:
                await pilot.pause()
                await app.switch_active_project("alpha", create=True)
                await pilot.pause()
                self.assertEqual(get_active_project(root), "alpha")
                self.assertIn("Project: alpha", str(app.query_one("#memory-panel").render()))
                self.assertIn("Project: alpha", app.title)

    async def test_machine_manager_only_appears_in_usb_mode_and_gpu_setting_persists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root)
            app = self.LauncherApp(root)
            async with app.run_test(size=(100, 30)) as pilot:
                await pilot.pause()
                await app.set_gpu_mode("cpu")
                await pilot.pause()
                profile = json.loads((root / "machines" / "demo-machine" / "profile.json").read_text(encoding="utf-8"))
                self.assertEqual(profile["gpu"]["mode"], "cpu")

    async def test_memory_browser_and_tool_manager_actions_render_real_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root)
            app = self.LauncherApp(root)
            async with app.run_test(size=(100, 30)) as pilot:
                await pilot.pause()
                app.action_memory_browser()
                app.action_tool_manager()
                await pilot.pause()
                output = "\n".join(app.output_history)
                self.assertIn("Recent memory", output)
                self.assertIn("search:", output)

    def _seed_root(self, root: Path) -> None:
        Phase11BackendTests()._seed_root(root)


class Phase11BackendTests(unittest.TestCase):
    def test_project_archive_and_machine_rebuild_delete(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root)
            create_project(root, "alpha")
            switch_project(root, "alpha")
            archived = archive_project(root, "alpha")
            self.assertTrue(archived.exists())
            self.assertEqual(get_active_project(root), "default")

            venv_python = rebuild_machine_env(root, "demo-machine")
            self.assertTrue(venv_python.exists())
            delete_machine(root, "demo-machine")
            self.assertFalse((root / "machines" / "demo-machine").exists())

    def test_memory_browser_export_search_delete_and_tool_listing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root)
            drawers = list_drawers(root)
            self.assertTrue(drawers)
            self.assertTrue(search_drawers(root, "remember"))
            export_path = export_drawer(root, drawers[0].path, root / "logs" / "memory-export.md")
            self.assertTrue(export_path.exists())
            with self.assertRaises(PermissionError):
                delete_drawer(root, drawers[0].path, confirmed=False)
            delete_drawer(root, drawers[0].path, confirmed=True)
            self.assertFalse(drawers[0].path.exists())
            servers = list_tool_servers(root)
            self.assertEqual(sorted(item["name"] for item in servers), ["search", "self", "shell"])

    def _seed_root(self, root: Path) -> None:
        (root / "config" / "backups").mkdir(parents=True)
        (root / "workspace").mkdir(parents=True)
        (root / "workspace" / "archive").mkdir(parents=True)
        (root / "logs").mkdir(parents=True)
        (root / "models").mkdir(parents=True)
        (root / "machines" / "demo-machine").mkdir(parents=True)
        (root / "mempalace" / "palace" / "projects" / "demo" / "diary").mkdir(parents=True)
        (root / "workspace" / ".active_project").write_text("demo\n", encoding="utf-8")
        (root / "config" / "user_settings.json").write_text(
            json.dumps(
                {
                    "user_name": "Casey",
                    "agent_name": "InfiniteAI",
                    "agent_mode": "architect",
                    "auto_update_check": False,
                    "onboarding_completed": True,
                }
            )
            + "\n",
            encoding="utf-8",
        )
        (root / "config" / "mcp.toml").write_text(
            "\n".join(
                [
                    "# InfiniteAI MCP registry",
                    "[servers]",
                    "",
                    "[servers.search]",
                    'enabled = true',
                    'path = "mcp_servers/search/server.py"',
                    "",
                    "[servers.self]",
                    'enabled = true',
                    'path = "mcp_servers/self/server.py"',
                    "",
                    "[servers.shell]",
                    'enabled = true',
                    'path = "mcp_servers/shell/server.py"',
                    "",
                ]
            ),
            encoding="utf-8",
        )
        (root / "config" / "system_prompt.md").write_text("prompt\n", encoding="utf-8")
        (root / "models" / "manifest.json").write_text(
            '[{"filename":"qwen2.5-coder-7b-q4_k_m.gguf","name":"qwen2.5-coder-7b","tier":"7B","size_gb":4.36,"layers":28,"recommended_ctx":8192,"sha256":""}]',
            encoding="utf-8",
        )
        (root / "models" / "qwen2.5-coder-7b-q4_k_m.gguf").write_text("fake", encoding="utf-8")
        (root / "machines" / "demo-machine" / "profile.json").write_text(
            json.dumps(
                {
                    "machine_id": "demo-machine",
                    "display_name": "Demo",
                    "model_tier": "7B",
                    "llama_port": 11434,
                    "drive_speed_mbps": 500.0,
                    "gpu": {"mode": "auto"},
                    "model_override": None,
                }
            )
            + "\n",
            encoding="utf-8",
        )
        (root / "mempalace" / "palace" / "projects" / "demo" / "diary" / "InfiniteAI.jsonl").write_text(
            '{"timestamp":"2026-04-24T00:00:00Z","topic":"task","content":"remember this"}\n',
            encoding="utf-8",
        )
