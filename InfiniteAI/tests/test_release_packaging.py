from __future__ import annotations

import json
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

from tools.release_builder import TARGETS, build_release, load_release_metadata


class ReleasePackagingTests(unittest.TestCase):
    def test_release_metadata_has_company_and_windows_launcher(self) -> None:
        root = Path(__file__).resolve().parents[1]
        metadata = load_release_metadata(root)
        self.assertEqual(metadata["company_name"], "Data Centric Software Solutions LLC")
        self.assertEqual(metadata["license_model"], "personal_portable")
        self.assertEqual(metadata["windows"]["launcher_name"], "InfiniteAI.exe")

    def test_windows_release_builder_stages_archive_with_launcher_and_license(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_release_root(root)
            archive = build_release(root, "windows-x64")
            self.assertEqual(archive.name, TARGETS["windows-x64"].archive_name)
            with zipfile.ZipFile(archive) as bundle:
                names = set(bundle.namelist())
            self.assertIn("InfiniteAI.exe", names)
            self.assertIn("LICENSE_AGREEMENT.md", names)
            self.assertIn("release/release_metadata.json", names)
            self.assertIn("python/win-x64/python.exe", names)

    def test_linux_release_builder_writes_tarball(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_release_root(root)
            archive = build_release(root, "linux-x64")
            self.assertEqual(archive.name, TARGETS["linux-x64"].archive_name)
            with tarfile.open(archive, "r:gz") as bundle:
                names = set(bundle.getnames())
            self.assertIn("InfiniteAI/LICENSE_AGREEMENT.md", names)
            self.assertIn("InfiniteAI/python/linux-x64/bin/python3", names)
            self.assertIn("InfiniteAI/bin/llama-server-linux-cpu", names)

    def test_windows_release_builder_requires_built_launcher(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_release_root(root, include_windows_launcher=False)
            with self.assertRaises(FileNotFoundError):
                build_release(root, "windows-x64")

    def _seed_release_root(self, root: Path, *, include_windows_launcher: bool = True) -> None:
        for directory in ["bin", "config", "mcp_servers", "mempalace", "models", "python", "scripts", "tools", "ui", "workspace", "release/windows/dist"]:
            (root / directory).mkdir(parents=True, exist_ok=True)
        (root / "python" / "win-x64").mkdir(parents=True, exist_ok=True)
        (root / "python" / "linux-x64" / "bin").mkdir(parents=True, exist_ok=True)
        (root / "bin" / "llama-b8855-win-x64").mkdir(parents=True, exist_ok=True)

        (root / "python" / "win-x64" / "python.exe").write_text("runtime", encoding="utf-8")
        (root / "python" / "linux-x64" / "bin" / "python3").write_text("runtime", encoding="utf-8")
        (root / "bin" / "llama-b8855-win-x64" / "llama-server.exe").write_text("binary", encoding="utf-8")
        (root / "bin" / "llama-server-linux-cpu").write_text("binary", encoding="utf-8")
        (root / "config" / "system_prompt.md").write_text("prompt\n", encoding="utf-8")
        (root / "config" / "mcp.toml").write_text("[servers]\n", encoding="utf-8")
        (root / "README.txt").write_text("readme\n", encoding="utf-8")
        (root / "README_Instructions.md").write_text("instructions\n", encoding="utf-8")
        (root / "LICENSE_AGREEMENT.md").write_text("license\n", encoding="utf-8")
        (root / "requirements.txt").write_text("textual\n", encoding="utf-8")
        (root / ".dockerignore").write_text("logs/\n", encoding="utf-8")
        (root / ".env.example").write_text("EXAMPLE=1\n", encoding="utf-8")
        (root / "Dockerfile").write_text("FROM scratch\n", encoding="utf-8")
        (root / "Dockerfile.cuda").write_text("FROM scratch\n", encoding="utf-8")
        (root / "docker-compose.yml").write_text("services: {}\n", encoding="utf-8")
        (root / "docker-compose.gpu.yml").write_text("services: {}\n", encoding="utf-8")
        (root / "release" / "release_metadata.json").write_text(
            json.dumps(
                {
                    "company_name": "Data Centric Software Solutions LLC",
                    "license_model": "personal_portable",
                    "windows": {"launcher_name": "InfiniteAI.exe"},
                }
            )
            + "\n",
            encoding="utf-8",
        )

        if include_windows_launcher:
            (root / "release" / "windows" / "dist" / "InfiniteAI.exe").write_text("launcher", encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
