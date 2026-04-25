from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.onboarding import OnboardingAnswers, complete_onboarding, onboarding_required


class Phase10OnboardingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        try:
            from ui.launcher import InfiniteAILauncher
        except ModuleNotFoundError as exc:  # pragma: no cover
            self.skipTest(f"Textual is not installed: {exc}")
        self.LauncherApp = InfiniteAILauncher

    async def test_complete_onboarding_creates_valid_settings_with_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root, with_settings=False)

            settings = complete_onboarding(
                root,
                OnboardingAnswers(
                    user_name="",
                    agent_name="",
                ),
            )

            self.assertEqual(settings["agent_mode"], "architect")
            self.assertFalse(settings["auto_update_check"])
            self.assertEqual(settings["agent_name"], "InfiniteAI")
            stored = json.loads((root / "config" / "user_settings.json").read_text(encoding="utf-8"))
            self.assertTrue(stored["onboarding_completed"])

    async def test_launcher_shows_onboarding_when_settings_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root, with_settings=False)
            app = self.LauncherApp(root)

            async with app.run_test(size=(100, 30)) as pilot:
                await pilot.pause()
                self.assertTrue(app.onboarding_active)
                self.assertEqual(app.screen.__class__.__name__, "OnboardingScreen")
                await app.complete_onboarding(
                    {
                        "user_name": "Casey",
                        "agent_name": "InfiniteAI",
                        "agent_mode": "agent",
                        "brave_search_api_key": "",
                        "auto_update_check": "true",
                    }
                )
                await pilot.pause()
                self.assertFalse(app.onboarding_active)
                self.assertIn("Mode: AGENT", app.title)

    async def test_onboarding_does_not_rerun_when_settings_exist(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root, with_settings=True)
            self.assertFalse(onboarding_required(root))
            app = self.LauncherApp(root)

            async with app.run_test(size=(100, 30)) as pilot:
                await pilot.pause()
                self.assertFalse(app.onboarding_active)
                self.assertNotEqual(app.screen.__class__.__name__, "OnboardingScreen")

    def _seed_root(self, root: Path, *, with_settings: bool) -> None:
        (root / "config").mkdir(parents=True)
        (root / "config" / "backups").mkdir(parents=True)
        (root / "workspace").mkdir(parents=True)
        (root / "models").mkdir(parents=True)
        (root / "logs").mkdir(parents=True)
        (root / "machines" / "demo-machine").mkdir(parents=True)
        (root / "workspace" / ".active_project").write_text("demo\n", encoding="utf-8")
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
        (root / "models" / "manifest.json").write_text(
            '[{"filename":"qwen2.5-coder-7b-q4_k_m.gguf","name":"qwen2.5-coder-7b","tier":"7B","size_gb":4.36,"layers":28,"recommended_ctx":8192,"sha256":""}]',
            encoding="utf-8",
        )
        (root / "models" / "qwen2.5-coder-7b-q4_k_m.gguf").write_text("fake", encoding="utf-8")
        (root / "machines" / "demo-machine" / "profile.json").write_text(
            '{"machine_id":"demo-machine","model_tier":"7B","llama_port":11434,"drive_speed_mbps":500.0,"gpu":{"mode":"auto"}}',
            encoding="utf-8",
        )
        (root / "config" / "system_prompt.md").write_text("prompt\n", encoding="utf-8")
        if with_settings:
            (root / "config" / "user_settings.json").write_text(
                json.dumps(
                    {
                        "user_name": "Casey",
                        "agent_name": "InfiniteAI",
                        "agent_mode": "architect",
                        "brave_search_api_key": "",
                        "auto_update_check": False,
                        "model_tier_override": None,
                        "gpu_mode": "auto",
                        "onboarding_completed": True,
                    }
                )
                + "\n",
                encoding="utf-8",
            )


if __name__ == "__main__":
    unittest.main()
