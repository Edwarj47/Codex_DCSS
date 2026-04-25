from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.aider_config import write_aider_config
from tools.mode_manager import authorize_tool_call, cycle_mode, get_mode, set_mode


class Phase6ModePersistenceTests(unittest.TestCase):
    def test_mode_persists_across_reload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()

            self.assertEqual(get_mode(root).mode, "architect")
            set_mode(root, "agent")
            self.assertEqual(get_mode(root).mode, "agent")
            set_mode(root, "chat")
            self.assertEqual(get_mode(root).mode, "chat")

    def test_cycle_mode_order(self) -> None:
        self.assertEqual(cycle_mode("chat"), "architect")
        self.assertEqual(cycle_mode("architect"), "agent")
        self.assertEqual(cycle_mode("agent"), "chat")


class Phase6AuthorizationTests(unittest.TestCase):
    def test_chat_blocks_mutating_tools(self) -> None:
        result = authorize_tool_call(mode="chat", tool_kind="shell")
        self.assertFalse(result.allowed)
        self.assertFalse(result.requires_confirmation)

    def test_architect_requires_confirmation_for_mutation(self) -> None:
        result = authorize_tool_call(mode="architect", tool_kind="file_write")
        self.assertFalse(result.allowed)
        self.assertTrue(result.requires_confirmation)

        approved = authorize_tool_call(mode="architect", tool_kind="file_write", confirmed=True)
        self.assertTrue(approved.allowed)

    def test_agent_allows_mutating_tools(self) -> None:
        result = authorize_tool_call(mode="agent", tool_kind="git_commit")
        self.assertTrue(result.allowed)

    def test_read_only_tools_always_allowed(self) -> None:
        for mode in ("chat", "architect", "agent"):
            result = authorize_tool_call(mode=mode, tool_kind="read")
            self.assertTrue(result.allowed)


class Phase6AiderModeTests(unittest.TestCase):
    def test_mode_switch_updates_generated_aider_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()

            set_mode(root, "chat")
            write_aider_config(root, port=11434, model_name="qwen", mode=get_mode(root).mode)
            chat_text = (root / "config" / ".aider.conf.yml").read_text(encoding="utf-8")
            self.assertIn("dry-run: true", chat_text)
            self.assertIn("auto-commits: false", chat_text)
            self.assertIn("suggest-shell-commands: false", chat_text)

            set_mode(root, "agent")
            write_aider_config(root, port=11434, model_name="qwen", mode=get_mode(root).mode)
            agent_text = (root / "config" / ".aider.conf.yml").read_text(encoding="utf-8")
            self.assertIn("dry-run: false", agent_text)
            self.assertIn("auto-commits: true", agent_text)
            self.assertIn("suggest-shell-commands: true", agent_text)


if __name__ == "__main__":
    unittest.main()
