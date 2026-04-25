from __future__ import annotations

import json
import socket
import tempfile
import unittest
from pathlib import Path

from tools.config import load_mcp_config, load_user_settings
from tools.filesafe import atomic_write_json, atomic_write_text, load_json_or_recover
from tools.ports import find_available_port, is_port_available
from tools.runtime import (
    PlatformInfo,
    UnsupportedPlatformError,
    get_runtime_spec,
    map_platform,
    resolve_bundled_python,
    resolve_venv_python,
)


class Phase0FileSafeTests(unittest.TestCase):
    def test_atomic_write_json_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested" / "settings.json"
            atomic_write_json(path, {"agent_mode": "architect"})

            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["agent_mode"], "architect")
            self.assertFalse(path.with_name("settings.json.tmp").exists())

    def test_corrupt_json_is_backed_up_and_recovered(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "config" / "user_settings.json"
            path.parent.mkdir(parents=True)
            path.write_text("{not valid json", encoding="utf-8")

            result = load_user_settings(root)

            self.assertTrue(result.recovered)
            self.assertEqual(result.data["agent_mode"], "architect")
            self.assertTrue(any((root / "config" / "backups").glob("corrupt_*_user_settings.json")))
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["agent_mode"], "architect")

    def test_corrupt_toml_is_backed_up_and_recovered(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "config" / "mcp.toml"
            path.parent.mkdir(parents=True)
            path.write_text("[servers\nbroken = true", encoding="utf-8")

            result = load_mcp_config(root)

            self.assertTrue(result.recovered)
            self.assertIn("search", result.data["servers"])
            self.assertTrue(any((root / "config" / "backups").glob("corrupt_*_mcp.toml")))

    def test_invalid_mode_is_normalized(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "config" / "user_settings.json"
            path.parent.mkdir(parents=True)
            atomic_write_text(path, '{"agent_mode":"godmode","auto_update_check":true}')

            result = load_user_settings(root)

            self.assertTrue(result.recovered)
            self.assertEqual(result.data, {"agent_mode": "architect", "auto_update_check": True})

    def test_generic_json_recovery_uses_default_factory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "profile.json"
            path.write_text("", encoding="utf-8")

            result = load_json_or_recover(path, lambda: {"ok": True}, root / "backups")

            self.assertTrue(result.recovered)
            self.assertEqual(result.data, {"ok": True})


class Phase0RuntimeTests(unittest.TestCase):
    def test_platform_mapping(self) -> None:
        self.assertEqual(map_platform("Linux", "x86_64").os_key, "linux-x64")
        self.assertEqual(map_platform("Darwin", "arm64").os_key, "mac-arm")
        self.assertEqual(map_platform("Darwin", "x86_64").os_key, "mac-x86")
        self.assertEqual(map_platform("Windows", "AMD64").os_key, "win-x64")

    def test_unsupported_platform_raises_clear_error(self) -> None:
        with self.assertRaises(UnsupportedPlatformError):
            map_platform("Solaris", "sparc")

    def test_bundled_python_path_resolution(self) -> None:
        root = Path("/usb")
        self.assertEqual(
            resolve_bundled_python(root, PlatformInfo("linux", "x86_64", "linux-x64")),
            Path("/usb/python/linux-x64/bin/python3"),
        )
        self.assertEqual(
            resolve_bundled_python(root, PlatformInfo("darwin", "arm64", "mac-arm")),
            Path("/usb/python/mac-arm/bin/python3"),
        )
        self.assertEqual(
            resolve_bundled_python(root, PlatformInfo("windows", "x86_64", "win-x64")),
            Path("/usb/python/win-x64/python.exe"),
        )

    def test_runtime_spec_and_venv_path_resolution(self) -> None:
        self.assertEqual(get_runtime_spec("mac-x86").python_asset, "cpython-3.12.13+20260414-x86_64-apple-darwin-install_only_stripped.tar.gz")
        self.assertEqual(
            resolve_venv_python("/usb/machines/demo/venv", PlatformInfo("windows", "x86_64", "win-x64")),
            Path("/usb/machines/demo/venv/Scripts/python.exe"),
        )
        self.assertEqual(
            resolve_venv_python("/usb/machines/demo/venv", PlatformInfo("darwin", "arm64", "mac-arm")),
            Path("/usb/machines/demo/venv/bin/python"),
        )


class Phase0PortTests(unittest.TestCase):
    def test_find_available_port_skips_busy_preferred_port(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            sock.listen(1)
            busy_port = sock.getsockname()[1]

            self.assertFalse(is_port_available(busy_port))
            self.assertNotEqual(find_available_port(busy_port, attempts=3), busy_port)


if __name__ == "__main__":
    unittest.main()
