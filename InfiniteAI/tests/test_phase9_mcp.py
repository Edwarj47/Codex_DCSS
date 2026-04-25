from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.mcp_registry import call_server_tool, load_server_registry


class Phase9MCPTests(unittest.TestCase):
    def test_search_returns_structured_timeout_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root)
            with patch("mcp_servers.search.server._perform_web_search", side_effect=TimeoutError("timed out")):
                result = call_server_tool(root, "search", "web_search", query="test", num_results=3)
            self.assertFalse(result["ok"])
            self.assertEqual(result["error_type"], "timeout")

    def test_self_server_writes_backup_before_prompt_edit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root)
            result = call_server_tool(
                root,
                "self",
                "self_edit_system_prompt",
                content="new prompt\n",
                preview=False,
            )
            self.assertTrue(result["ok"])
            backups = sorted((root / "config" / "backups").glob("*_system_prompt.md"))
            self.assertTrue(backups)
            self.assertEqual((root / "config" / "system_prompt.md").read_text(encoding="utf-8"), "new prompt\n")

    def test_shell_server_rejects_outside_workspace_and_times_out(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root)
            with self.assertRaises(ValueError):
                call_server_tool(root, "shell", "shell_run", command=["pwd"], cwd="../..")
            result = call_server_tool(
                root,
                "shell",
                "shell_run_python",
                command=["-c", "import time; time.sleep(2)"],
                timeout=1,
            )
            self.assertFalse(result["ok"])
            self.assertEqual(result["error_type"], "timeout")

    def test_registry_loads_and_tools_are_callable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_root(root)
            registry = load_server_registry(root)
            self.assertEqual(sorted(entry.name for entry in registry), ["search", "self", "shell"])
            result = call_server_tool(root, "self", "self_list_servers")
            self.assertTrue(result["ok"])
            self.assertEqual(len(result["servers"]), 3)

    def _seed_root(self, root: Path) -> None:
        (root / "config" / "backups").mkdir(parents=True)
        (root / "workspace").mkdir(parents=True)
        (root / "logs").mkdir(parents=True)
        (root / "workspace" / ".active_project").write_text("demo\n", encoding="utf-8")
        (root / "config" / "system_prompt.md").write_text("prompt\n", encoding="utf-8")
        (root / "config" / "user_settings.json").write_text('{"agent_mode":"architect"}\n', encoding="utf-8")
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


if __name__ == "__main__":
    unittest.main()
