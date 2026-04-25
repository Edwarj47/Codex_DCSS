from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from .filesafe import atomic_write_text


@dataclass(frozen=True)
class DrawerSummary:
    wing: str
    hall: str
    room: str
    drawer: str
    path: Path


def list_drawers(root: str | Path) -> list[DrawerSummary]:
    palace = Path(root) / "mempalace" / "palace"
    results: list[DrawerSummary] = []
    for path in palace.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(palace)
        parts = relative.parts
        if len(parts) < 4:
            continue
        results.append(
            DrawerSummary(
                wing=parts[0],
                hall=parts[1],
                room=parts[2],
                drawer=parts[-1],
                path=path,
            )
        )
    return sorted(results, key=lambda item: (item.wing, item.hall, item.room, item.drawer))


def search_drawers(root: str | Path, query: str) -> list[DrawerSummary]:
    needle = query.strip().lower()
    if not needle:
        return list_drawers(root)
    matches: list[DrawerSummary] = []
    for drawer in list_drawers(root):
        text = drawer.path.read_text(encoding="utf-8", errors="replace").lower()
        if needle in drawer.drawer.lower() or needle in text:
            matches.append(drawer)
    return matches


def export_drawer(root: str | Path, drawer_path: str | Path, destination: str | Path) -> Path:
    _ = Path(root)
    source = Path(drawer_path)
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(target, source.read_text(encoding="utf-8", errors="replace"))
    return target


def delete_drawer(root: str | Path, drawer_path: str | Path, *, confirmed: bool = False) -> None:
    _ = Path(root)
    source = Path(drawer_path)
    if not confirmed:
        raise PermissionError("Drawer delete requires confirmation.")
    source.unlink()
