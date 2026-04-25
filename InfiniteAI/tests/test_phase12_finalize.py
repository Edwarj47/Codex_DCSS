from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.health_check import run_health_check
from tools.updater import apply_updates, check_for_updates


class Phase12FinalizeTests(unittest.TestCase):
    def test_health_check_reports_numbered_plain_english_failures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "logs").mkdir()
            result = run_health_check(root)
            self.assertFalse(result.ok)
            self.assertTrue(result.messages)
            self.assertTrue(result.messages[0].startswith("1. "))

    def test_updater_requires_opt_in_or_manual_request(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir(parents=True)
            (root / "config" / "user_settings.json").write_text('{"auto_update_check": false}\n', encoding="utf-8")
            result = check_for_updates(root, manual=False)
            self.assertFalse(result.allowed)
            manual = check_for_updates(root, manual=True)
            self.assertTrue(manual.allowed)

    def test_updater_applies_allowed_paths_and_blocks_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir(parents=True)
            (root / "config" / "user_settings.json").write_text('{"auto_update_check": true}\n', encoding="utf-8")
            (root / "config" / "mcp.toml").write_text(
                "# InfiniteAI MCP registry\n[servers]\n\n[servers.shell]\nenabled = true\npath = \"mcp_servers/shell/server.py\"\n",
                encoding="utf-8",
            )
            manifest = {
                "files": [
                    {"path": "tools/example.py", "content": "print('ok')\n"},
                    {
                        "path": "config/mcp.toml",
                        "content": "# InfiniteAI MCP registry\n[servers]\n\n[servers.search]\nenabled = true\npath = \"mcp_servers/search/server.py\"\n",
                    },
                ]
            }
            changed = apply_updates(root, manifest=manifest, manual=True)
            self.assertIn("tools/example.py", changed)
            self.assertTrue((root / "tools" / "example.py").exists())
            merged = (root / "config" / "mcp.toml").read_text(encoding="utf-8")
            self.assertIn("[servers.shell]", merged)
            self.assertIn("[servers.search]", merged)
            with self.assertRaises(ValueError):
                apply_updates(
                    root,
                    manifest={"files": [{"path": "workspace/secret.txt", "content": "bad\n"}]},
                    manual=True,
                )


if __name__ == "__main__":
    unittest.main()
