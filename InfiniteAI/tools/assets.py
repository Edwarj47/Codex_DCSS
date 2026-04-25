from __future__ import annotations

import argparse
import hashlib
import shutil
import tarfile
import urllib.request
import zipfile
from pathlib import Path

from .binaries import get_llama_binary_spec
from .runtime import RUNTIME_SPECS, PlatformInfo, detect_platform, get_runtime_spec


PYTHON_RELEASE_TAG = "20260414"
LLAMA_RELEASE_TAG = "b8855"
PYTHON_RELEASE_BASE = f"https://github.com/astral-sh/python-build-standalone/releases/download/{PYTHON_RELEASE_TAG}"
LLAMA_RELEASE_BASE = f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_RELEASE_TAG}"


def ensure_platform_assets(root: str | Path, platform_info: PlatformInfo | str) -> dict[str, Path]:
    root_path = Path(root)
    info = platform_info if isinstance(platform_info, PlatformInfo) else get_runtime_spec(platform_info).platform
    runtime_path = ensure_python_runtime(root_path, info)
    llama_path = ensure_llama_binary(root_path, info)
    return {"python": runtime_path, "llama": llama_path}


def ensure_python_runtime(root: str | Path, platform_info: PlatformInfo | str) -> Path:
    root_path = Path(root)
    spec = get_runtime_spec(platform_info)
    target = root_path / spec.python_executable
    if target.exists():
        return target
    archive = root_path / "downloads" / spec.python_asset
    _download(f"{PYTHON_RELEASE_BASE}/{_url_escape(spec.python_asset)}", archive)
    _reset_dir(root_path / spec.python_dir)
    _extract_archive(archive, root_path / spec.python_dir, spec.python_archive_kind, strip_components=1)
    _write_sha256_log(root_path / "logs" / f"{spec.python_asset}.sha256", archive)
    return target


def ensure_llama_binary(root: str | Path, platform_info: PlatformInfo | str) -> Path:
    root_path = Path(root)
    spec = get_llama_binary_spec(platform_info)
    if spec.wrapper and (root_path / spec.wrapper).exists():
        return root_path / spec.wrapper
    if (root_path / spec.executable).exists():
        _ensure_unix_wrapper(root_path, platform_info)
        return root_path / (spec.wrapper or spec.executable)

    archive = root_path / "downloads" / spec.asset_name
    _download(f"{LLAMA_RELEASE_BASE}/{spec.asset_name}", archive)
    _reset_dir(root_path / spec.extracted_dir)
    strip = 1 if spec.archive_kind == "tar.gz" else 0
    _extract_archive(archive, root_path / spec.extracted_dir, spec.archive_kind, strip_components=strip)
    _write_sha256_log(root_path / "logs" / f"{spec.asset_name}.sha256", archive)
    _ensure_unix_wrapper(root_path, platform_info)
    return root_path / (spec.wrapper or spec.executable)


def _download(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=120) as response, destination.open("wb") as handle:
        shutil.copyfileobj(response, handle)


def _extract_archive(archive: Path, target_dir: Path, archive_kind: str, *, strip_components: int) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    if archive_kind == "tar.gz":
        target_root = target_dir.resolve()
        with tarfile.open(archive, "r:gz") as tar:
            for member in tar.getmembers():
                stripped_name = _strip_member_name(member.name, strip_components)
                if stripped_name is None:
                    continue
                destination = (target_dir / stripped_name).resolve()
                if not _is_within_root(destination, target_root):
                    raise ValueError(f"Refusing to extract path outside target directory: {member.name}")
                member.name = stripped_name
                tar.extract(member, target_dir)
        return
    if archive_kind == "zip":
        with zipfile.ZipFile(archive) as archive_file:
            target_root = target_dir.resolve()
            for member in archive_file.infolist():
                destination = (target_dir / member.filename).resolve()
                if not _is_within_root(destination, target_root):
                    raise ValueError(f"Refusing to extract path outside target directory: {member.filename}")
            archive_file.extractall(target_dir)
        return
    raise ValueError(f"Unsupported archive kind: {archive_kind}")


def _strip_member_name(name: str, count: int) -> str | None:
    normalized = name.lstrip("./")
    if not normalized:
        return None
    parts = [part for part in normalized.split("/") if part and part != "."]
    if len(parts) <= count:
        return None
    return "/".join(parts[count:])


def _reset_dir(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)
    path.mkdir(parents=True, exist_ok=True)


def _write_sha256_log(path: Path, source: Path) -> None:
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{digest}  {source.name}\n", encoding="utf-8")


def _is_within_root(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _ensure_unix_wrapper(root: Path, platform_info: PlatformInfo | str) -> None:
    info = platform_info if isinstance(platform_info, PlatformInfo) else get_runtime_spec(platform_info).platform
    spec = get_llama_binary_spec(info)
    if spec.wrapper is None or info.os_key == "win-x64":
        return
    wrapper_path = root / spec.wrapper
    executable_path = root / spec.executable
    if not executable_path.exists():
        return
    lib_var = "DYLD_LIBRARY_PATH" if info.os.startswith("darwin") else "LD_LIBRARY_PATH"
    wrapper_path.write_text(
        "\n".join(
            [
                "#!/usr/bin/env sh",
                "set -eu",
                "",
                'SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)',
                f'LLAMA_DIR="$SCRIPT_DIR/{spec.extracted_dir.name}"',
                "",
                f'export {lib_var}="$LLAMA_DIR${{{lib_var}:+:${lib_var}}}"',
                'exec "$LLAMA_DIR/llama-server" "$@"',
                "",
            ]
        ),
        encoding="utf-8",
    )
    wrapper_path.chmod(0o755)


def _url_escape(value: str) -> str:
    return value.replace("+", "%2B")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download bundled Python and llama.cpp assets for InfiniteAI.")
    parser.add_argument("--root", default=Path(__file__).resolve().parents[1])
    parser.add_argument("--platform", action="append", dest="platforms")
    parser.add_argument("--all-platforms", action="store_true")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    platforms = sorted(RUNTIME_SPECS) if args.all_platforms else (args.platforms or [detect_platform().os_key])
    for platform_key in platforms:
        assets = ensure_platform_assets(root, platform_key)
        print(f"{platform_key}: python={assets['python']} llama={assets['llama']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
