from __future__ import annotations

import argparse
import json
import shutil
import tarfile
import zipfile
from dataclasses import dataclass
from pathlib import Path


PORTABLE_DIRS = [
    "bin",
    "config",
    "mcp_servers",
    "mempalace",
    "models",
    "python",
    "scripts",
    "tools",
    "ui",
    "workspace",
]
PORTABLE_FILES = [
    ".dockerignore",
    ".env.example",
    "Dockerfile",
    "Dockerfile.cuda",
    "README.txt",
    "README_Instructions.md",
    "LICENSE_AGREEMENT.md",
    "docker-compose.yml",
    "docker-compose.gpu.yml",
    "requirements.txt",
]


@dataclass(frozen=True)
class ReleaseTarget:
    key: str
    archive_name: str
    archive_kind: str
    launcher_source: Path | None = None
    launcher_destination: Path | None = None
    required_runtime: Path | None = None
    required_binary: Path | None = None


TARGETS = {
    "windows-x64": ReleaseTarget(
        key="windows-x64",
        archive_name="InfiniteAI-Windows-x64.zip",
        archive_kind="zip",
        launcher_source=Path("release/windows/dist/InfiniteAI.exe"),
        launcher_destination=Path("InfiniteAI.exe"),
        required_runtime=Path("python/win-x64/python.exe"),
        required_binary=Path("bin/llama-b8855-win-x64/llama-server.exe"),
    ),
    "linux-x64": ReleaseTarget(
        key="linux-x64",
        archive_name="InfiniteAI-linux-x64.tar.gz",
        archive_kind="tar.gz",
        required_runtime=Path("python/linux-x64/bin/python3"),
        required_binary=Path("bin/llama-server-linux-cpu"),
    ),
}


def build_release(root: str | Path, target_key: str) -> Path:
    root_path = Path(root).resolve()
    target = TARGETS[target_key]
    _validate_target_assets(root_path, target)

    build_root = root_path / "release" / "build" / target.key
    dist_root = root_path / "release" / "dist"
    shutil.rmtree(build_root, ignore_errors=True)
    build_root.mkdir(parents=True, exist_ok=True)
    dist_root.mkdir(parents=True, exist_ok=True)

    for item in PORTABLE_DIRS:
        source = root_path / item
        if source.exists():
            shutil.copytree(source, build_root / item, dirs_exist_ok=True)
    for item in PORTABLE_FILES:
        source = root_path / item
        if source.exists():
            destination = build_root / item
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)

    metadata = load_release_metadata(root_path)
    (build_root / "release" / "release_metadata.json").parent.mkdir(parents=True, exist_ok=True)
    (build_root / "release" / "release_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    if target.launcher_source and target.launcher_destination:
        destination = build_root / target.launcher_destination
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root_path / target.launcher_source, destination)

    archive_path = dist_root / target.archive_name
    _write_archive(build_root, archive_path, target.archive_kind)
    return archive_path


def load_release_metadata(root: str | Path) -> dict:
    path = Path(root) / "release" / "release_metadata.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _validate_target_assets(root: Path, target: ReleaseTarget) -> None:
    if target.required_runtime and not (root / target.required_runtime).exists():
        raise FileNotFoundError(f"Required runtime is missing for {target.key}: {root / target.required_runtime}")
    if target.required_binary and not (root / target.required_binary).exists():
        raise FileNotFoundError(f"Required llama binary is missing for {target.key}: {root / target.required_binary}")
    if target.launcher_source and not (root / target.launcher_source).exists():
        raise FileNotFoundError(
            f"Required launcher artifact is missing for {target.key}: {root / target.launcher_source}. "
            "Build the Windows launcher first."
        )


def _write_archive(build_root: Path, archive_path: Path, kind: str) -> None:
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    if kind == "zip":
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for item in sorted(build_root.rglob("*")):
                if item.is_file():
                    bundle.write(item, item.relative_to(build_root))
        return
    if kind == "tar.gz":
        with tarfile.open(archive_path, "w:gz") as bundle:
            bundle.add(build_root, arcname="InfiniteAI")
        return
    raise ValueError(f"Unsupported archive type: {kind}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build release archives for InfiniteAI.")
    parser.add_argument("--root", default=Path(__file__).resolve().parents[1])
    parser.add_argument("--target", choices=sorted(TARGETS), required=True)
    args = parser.parse_args(argv)

    archive_path = build_release(args.root, args.target)
    print(archive_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
