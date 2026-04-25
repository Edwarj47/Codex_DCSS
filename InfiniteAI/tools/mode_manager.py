from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import ALLOWED_AGENT_MODES, load_user_settings
from .filesafe import atomic_write_json


class ModeError(RuntimeError):
    pass


@dataclass(frozen=True)
class ModeState:
    mode: str


@dataclass(frozen=True)
class AuthorizationResult:
    allowed: bool
    requires_confirmation: bool = False
    reason: str | None = None


MUTATING_TOOL_KINDS = {
    "file_write",
    "shell",
    "git_commit",
    "self_modify",
}


def get_mode(root: str | Path) -> ModeState:
    result = load_user_settings(root)
    return ModeState(mode=str(result.data["agent_mode"]))


def set_mode(root: str | Path, mode: str) -> ModeState:
    normalized = mode.lower()
    if normalized not in ALLOWED_AGENT_MODES:
        raise ModeError(f"Unsupported agent mode: {mode}")

    result = load_user_settings(root)
    data = dict(result.data)
    data["agent_mode"] = normalized
    atomic_write_json(Path(root) / "config" / "user_settings.json", data)
    return ModeState(mode=normalized)


def cycle_mode(current_mode: str) -> str:
    order = ["chat", "architect", "agent"]
    normalized = current_mode.lower()
    if normalized not in order:
        raise ModeError(f"Unsupported agent mode: {current_mode}")
    return order[(order.index(normalized) + 1) % len(order)]


def authorize_tool_call(
    *,
    mode: str,
    tool_kind: str,
    confirmed: bool = False,
) -> AuthorizationResult:
    normalized_mode = mode.lower()
    if normalized_mode not in ALLOWED_AGENT_MODES:
        raise ModeError(f"Unsupported agent mode: {mode}")

    mutating = tool_kind in MUTATING_TOOL_KINDS
    if not mutating:
        return AuthorizationResult(allowed=True)

    if normalized_mode == "chat":
        return AuthorizationResult(
            allowed=False,
            reason="Chat mode blocks mutating tools.",
        )

    if normalized_mode == "architect":
        if confirmed:
            return AuthorizationResult(allowed=True)
        return AuthorizationResult(
            allowed=False,
            requires_confirmation=True,
            reason="Architect mode requires confirmation before mutating tools run.",
        )

    return AuthorizationResult(allowed=True)
