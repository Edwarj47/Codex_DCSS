from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .detect import fallback_tiers


@dataclass(frozen=True)
class ModelEntry:
    filename: str
    name: str
    tier: str
    size_gb: float
    layers: int
    recommended_ctx: int
    sha256: str

    @property
    def path_key(self) -> str:
        return self.filename


def load_manifest(path: str | Path) -> list[ModelEntry]:
    manifest_path = Path(path)
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("Model manifest must be a JSON list.")
    return [_entry_from_dict(item) for item in raw]


def resolve_model_for_tier(root: str | Path, preferred_tier: str, manifest: list[ModelEntry]) -> ModelEntry | None:
    root_path = Path(root)
    by_tier = {entry.tier.upper(): entry for entry in manifest}
    for tier in fallback_tiers(preferred_tier):
        entry = by_tier.get(tier)
        if entry and (root_path / "models" / entry.filename).is_file():
            return entry
    return None


def available_fallback_chain(root: str | Path, preferred_tier: str, manifest: list[ModelEntry]) -> list[ModelEntry]:
    root_path = Path(root)
    by_tier = {entry.tier.upper(): entry for entry in manifest}
    result: list[ModelEntry] = []
    for tier in fallback_tiers(preferred_tier):
        entry = by_tier.get(tier)
        if entry and (root_path / "models" / entry.filename).is_file():
            result.append(entry)
    return result


def calc_layers(vram_mb: int, model_layers: int, model_size_gb: float) -> int:
    usable_gb = max(0.0, (vram_mb / 1024.0) - 1.0)
    ratio = min(1.0, usable_gb / model_size_gb)
    return int(model_layers * ratio)


def resolve_gpu_layers(mode: str, auto_layers: int, override: int | None = None) -> int:
    normalized = mode.lower()
    if normalized == "disabled":
        return 0
    if normalized == "full":
        return 999
    if normalized == "manual":
        if override is None or override < 0:
            raise ValueError("manual GPU layer mode requires a non-negative override")
        return override
    if normalized == "auto":
        return auto_layers
    raise ValueError(f"Unsupported GPU mode: {mode}")


def _entry_from_dict(item: Any) -> ModelEntry:
    if not isinstance(item, dict):
        raise ValueError("Model manifest entries must be objects.")
    return ModelEntry(
        filename=str(item["filename"]),
        name=str(item["name"]),
        tier=str(item["tier"]).upper(),
        size_gb=float(item["size_gb"]),
        layers=int(item["layers"]),
        recommended_ctx=int(item["recommended_ctx"]),
        sha256=str(item["sha256"]),
    )
