from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.bootstrap import bootstrap_machine, get_machine_fingerprint


class Phase3BootstrapTests(unittest.TestCase):
    def test_machine_fingerprint_uses_namespaced_secret(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("platform.node", return_value="Host One"):
                with patch("platform.machine", return_value="x86_64"):
                    with patch("platform.system", return_value="Linux"):
                        first = get_machine_fingerprint(root)
                        second = get_machine_fingerprint(root)

            self.assertEqual(first, second)
            secrets = list((root / "machines" / ".machine-secrets").glob("*.secret"))
            self.assertEqual(len(secrets), 1)
            self.assertTrue(first.startswith("host-one-"))

    def test_docker_mode_skips_usb_profile_logic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = bootstrap_machine(tmp, docker_mode=True)

            self.assertTrue(result.skipped)
            self.assertEqual(result.machine_id, "docker")
            self.assertFalse((Path(tmp) / "machines").exists())

    def test_first_and_repeat_bootstrap_with_embedded_python(self) -> None:
        project_root = Path(__file__).resolve().parents[1]
        embedded_python = project_root / "python" / "linux-x64" / "bin" / "python3"
        if not embedded_python.exists():
            self.skipTest("Linux embedded Python runtime is not installed")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "python").mkdir()
            os.symlink(project_root / "python" / "linux-x64", root / "python" / "linux-x64")
            (root / "logs").mkdir()
            (root / "requirements.txt").write_text("# no deps\n", encoding="utf-8")

            created = bootstrap_machine(root, docker_mode=False, benchmark_size_mb=1, install_requirements=True)
            repeated = bootstrap_machine(root, docker_mode=False, benchmark_size_mb=1, install_requirements=True)

            self.assertTrue(created.created)
            self.assertFalse(repeated.created)
            self.assertEqual(created.machine_id, repeated.machine_id)
            self.assertTrue(created.profile_path.exists())
            self.assertTrue(created.venv_python and created.venv_python.exists())

            profile = json.loads(created.profile_path.read_text(encoding="utf-8"))
            self.assertEqual(profile["launch_count"], 2)
            self.assertEqual(profile["os_key"], "linux-x64")
            self.assertIn(profile["model_tier"], {"32B", "14B", "7B"})
            self.assertGreater(profile["drive_speed_mbps"], 0)


if __name__ == "__main__":
    unittest.main()
