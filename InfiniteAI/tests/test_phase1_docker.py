from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.llama_launcher import (
    DockerLaunchConfig,
    LlamaLaunchError,
    build_launch_plan,
    docker_mode_enabled,
    resolve_first_gguf,
)


class Phase1DockerTests(unittest.TestCase):
    def test_docker_mode_flag_uses_machine_id(self) -> None:
        with patch.dict(os.environ, {"MACHINE_ID": "docker"}, clear=True):
            self.assertTrue(docker_mode_enabled())

    def test_docker_mode_flag_uses_explicit_mode(self) -> None:
        with patch.dict(os.environ, {"INFINITEAI_MODE": "docker"}, clear=True):
            self.assertTrue(docker_mode_enabled())

    def test_missing_model_error_is_plain_english(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(LlamaLaunchError, "No GGUF model files"):
                resolve_first_gguf(Path(tmp))

    def test_launch_plan_uses_llama_server_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model_dir = root / "models"
            logs_dir = root / "logs"
            model_dir.mkdir()
            model = model_dir / "qwen2.5-coder-7b-q4_k_m.gguf"
            model.write_bytes(b"placeholder")

            config = DockerLaunchConfig(
                root=root,
                model_dir=model_dir,
                logs_dir=logs_dir,
                llama_server_bin="/usr/local/bin/llama-server",
                preferred_port=0,
                ctx_size=8192,
                n_gpu_layers=0,
                health_timeout_seconds=1,
            )

            plan = build_launch_plan(config)

            self.assertEqual(plan.model_path, model)
            self.assertIn("--embedding", plan.command)
            self.assertIn("--jinja", plan.command)
            self.assertIn("--ctx-size", plan.command)
            self.assertIn("--n-gpu-layers", plan.command)
            self.assertEqual(plan.command[0], "/usr/local/bin/llama-server")
            self.assertEqual(plan.log_path, logs_dir / "llama-server.log")


if __name__ == "__main__":
    unittest.main()
