from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11 fallback
    tomllib = None  # type: ignore[assignment]


class RecoveryError(RuntimeError):
    """Raised when a corrupted critical file cannot be recovered."""


@dataclass(frozen=True)
class RecoveryResult:
    path: Path
    recovered: bool
    backup_path: Path | None
    message: str | None
    data: Any


def atomic_write_bytes(path: str | Path, data: bytes) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_name(target.name + ".tmp")

    with open(tmp_path, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())

    os.replace(tmp_path, target)
    _fsync_directory(target.parent)


def atomic_write_text(path: str | Path, text: str, encoding: str = "utf-8") -> None:
    atomic_write_bytes(path, text.encode(encoding))


def atomic_write_json(path: str | Path, data: Any) -> None:
    text = json.dumps(data, indent=2, sort_keys=True) + "\n"
    atomic_write_text(path, text)


def backup_corrupt_file(path: str | Path, backup_dir: str | Path | None = None) -> Path:
    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(source)

    destination_dir = Path(backup_dir) if backup_dir is not None else source.parent
    destination_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    destination = destination_dir / f"corrupt_{timestamp}_{source.name}"
    counter = 1
    while destination.exists():
        destination = destination_dir / f"corrupt_{timestamp}_{counter}_{source.name}"
        counter += 1

    shutil.move(str(source), str(destination))
    return destination


def load_json_or_recover(
    path: str | Path,
    default_factory: Callable[[], Any],
    backup_dir: str | Path | None = None,
) -> RecoveryResult:
    target = Path(path)
    if not target.exists():
        data = default_factory()
        atomic_write_json(target, data)
        return RecoveryResult(target, recovered=False, backup_path=None, message=None, data=data)

    try:
        with open(target, "r", encoding="utf-8") as handle:
            return RecoveryResult(target, recovered=False, backup_path=None, message=None, data=json.load(handle))
    except (OSError, json.JSONDecodeError) as exc:
        backup_path = backup_corrupt_file(target, backup_dir)
        data = default_factory()
        atomic_write_json(target, data)
        message = f"Recovered {target.name}: moved unreadable file to {backup_path.name} and regenerated defaults."
        if isinstance(exc, OSError) and not target.exists():
            raise RecoveryError(f"Unable to recover {target}") from exc
        return RecoveryResult(target, recovered=True, backup_path=backup_path, message=message, data=data)


def load_toml_or_recover(
    path: str | Path,
    default_text_factory: Callable[[], str],
    backup_dir: str | Path | None = None,
) -> RecoveryResult:
    if tomllib is None:
        raise RuntimeError("TOML recovery requires Python 3.11+ tomllib")

    target = Path(path)
    if not target.exists():
        text = default_text_factory()
        atomic_write_text(target, text)
        return RecoveryResult(target, recovered=False, backup_path=None, message=None, data=tomllib.loads(text))

    try:
        with open(target, "rb") as handle:
            return RecoveryResult(target, recovered=False, backup_path=None, message=None, data=tomllib.load(handle))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        backup_path = backup_corrupt_file(target, backup_dir)
        text = default_text_factory()
        atomic_write_text(target, text)
        message = f"Recovered {target.name}: moved unreadable file to {backup_path.name} and regenerated defaults."
        if isinstance(exc, OSError) and not target.exists():
            raise RecoveryError(f"Unable to recover {target}") from exc
        return RecoveryResult(target, recovered=True, backup_path=backup_path, message=message, data=tomllib.loads(text))


def _fsync_directory(path: Path) -> None:
    if not hasattr(os, "O_DIRECTORY"):
        return
    try:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    except OSError:
        return
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
