from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from .filesafe import atomic_write_text


@dataclass(frozen=True)
class ProjectSummary:
    name: str
    archived: bool = False


def list_projects(root: str | Path) -> list[ProjectSummary]:
    root_path = Path(root)
    workspace = root_path / "workspace"
    archive = workspace / "archive"
    projects: list[ProjectSummary] = []
    for path in sorted(workspace.iterdir() if workspace.exists() else []):
        if not path.is_dir() or path.name == "archive":
            continue
        projects.append(ProjectSummary(name=path.name, archived=False))
    for path in sorted(archive.iterdir() if archive.exists() else []):
        if path.is_dir():
            projects.append(ProjectSummary(name=path.name, archived=True))
    return projects


def get_active_project(root: str | Path) -> str:
    path = Path(root) / "workspace" / ".active_project"
    if path.exists():
        value = path.read_text(encoding="utf-8").strip()
        if value:
            return value
    return "default"


def create_project(root: str | Path, name: str) -> Path:
    project_name = _sanitize_project_name(name)
    project_dir = Path(root) / "workspace" / project_name
    project_dir.mkdir(parents=True, exist_ok=True)
    return project_dir


def switch_project(root: str | Path, name: str) -> str:
    project_name = _sanitize_project_name(name)
    create_project(root, project_name)
    atomic_write_text(Path(root) / "workspace" / ".active_project", project_name + "\n")
    return project_name


def archive_project(root: str | Path, name: str) -> Path:
    root_path = Path(root)
    project_name = _sanitize_project_name(name)
    source = root_path / "workspace" / project_name
    if not source.exists():
        raise FileNotFoundError(source)
    destination = root_path / "workspace" / "archive" / project_name
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        shutil.rmtree(destination)
    shutil.move(str(source), str(destination))
    if get_active_project(root_path) == project_name:
        switch_project(root_path, "default")
    return destination


def _sanitize_project_name(name: str) -> str:
    value = name.strip()
    if not value or "/" in value or ".." in value:
        raise ValueError(f"Unsafe project name: {name}")
    return value
