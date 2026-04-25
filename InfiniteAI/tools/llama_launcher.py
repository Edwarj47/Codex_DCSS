from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .filesafe import atomic_write_json
from .model_manifest import ModelEntry, load_manifest, resolve_gpu_layers
from .ports import find_available_port


class LlamaLaunchError(RuntimeError):
    pass


@dataclass(frozen=True)
class LlamaLaunchConfig:
    root: Path
    model_dir: Path
    logs_dir: Path
    llama_server_bin: str
    preferred_port: int
    ctx_size: int
    n_gpu_layers: int
    health_timeout_seconds: int
    preferred_tier: str = "7B"
    gpu_mode: str = "auto"
    n_gpu_layers_override: int | None = None
    model_manifest_path: Path | None = None
    profile_path: Path | None = None
    port_attempts: int = 100


@dataclass(frozen=True)
class LlamaLaunchPlan:
    command: list[str]
    model_path: Path
    port: int
    log_path: Path
    tier: str | None = None
    n_gpu_layers: int = 0
    gpu_mode: str = "auto"


@dataclass(frozen=True)
class LlamaLaunchResult:
    process: subprocess.Popen[bytes]
    plan: LlamaLaunchPlan
    attempts: list[str]


DockerLaunchConfig = LlamaLaunchConfig


def docker_mode_enabled() -> bool:
    return os.environ.get("MACHINE_ID") == "docker" or os.environ.get("INFINITEAI_MODE") == "docker"


def config_from_env(root: str | Path) -> DockerLaunchConfig:
    root_path = Path(root).resolve()
    return DockerLaunchConfig(
        root=root_path,
        model_dir=Path(os.environ.get("MODEL_DIR", root_path / "models")),
        logs_dir=Path(os.environ.get("LOGS_DIR", root_path / "logs")),
        llama_server_bin=os.environ.get("LLAMA_SERVER_BIN", "llama-server"),
        preferred_port=int(os.environ.get("LLAMA_PORT", "11434")),
        ctx_size=int(os.environ.get("LLAMA_CTX_SIZE", "8192")),
        n_gpu_layers=int(os.environ.get("N_GPU_LAYERS", "0")),
        health_timeout_seconds=int(os.environ.get("LLAMA_HEALTH_TIMEOUT", "120")),
        preferred_tier=os.environ.get("MODEL_TIER", "7B"),
        gpu_mode=os.environ.get("GPU_MODE", "auto"),
        model_manifest_path=Path(os.environ.get("MODEL_MANIFEST", root_path / "models" / "manifest.json")),
    )


def resolve_first_gguf(model_dir: str | Path) -> Path:
    directory = Path(model_dir)
    models = sorted(directory.glob("*.gguf"))
    if not models:
        raise LlamaLaunchError(
            f"No GGUF model files were found in {directory}. Add a model before starting Docker mode."
        )
    return models[0]


def build_launch_plan(
    config: LlamaLaunchConfig,
    model_path: str | Path | None = None,
    port: int | None = None,
    tier: str | None = None,
) -> LlamaLaunchPlan:
    resolved_model_path = Path(model_path) if model_path is not None else resolve_first_gguf(config.model_dir)
    resolved_port = port if port is not None else find_available_port(config.preferred_port, attempts=config.port_attempts)
    config.logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = config.logs_dir / "llama-server.log"
    n_gpu_layers = resolve_gpu_layers(
        config.gpu_mode,
        auto_layers=config.n_gpu_layers,
        override=config.n_gpu_layers_override,
    )
    command = [
        config.llama_server_bin,
        "-m",
        str(resolved_model_path),
        "--host",
        "127.0.0.1",
        "--port",
        str(resolved_port),
        "--ctx-size",
        str(config.ctx_size),
        "--n-gpu-layers",
        str(n_gpu_layers),
        "--embedding",
        "--jinja",
    ]
    return LlamaLaunchPlan(
        command=command,
        model_path=resolved_model_path,
        port=resolved_port,
        log_path=log_path,
        tier=tier,
        n_gpu_layers=n_gpu_layers,
        gpu_mode=config.gpu_mode,
    )


def launch_llama_with_fallback(config: LlamaLaunchConfig) -> LlamaLaunchResult:
    attempts: list[str] = []
    selected_port = find_available_port(config.preferred_port, attempts=config.port_attempts)
    _persist_profile_port(config.profile_path, selected_port)
    candidates = resolve_model_candidates(config)
    if not candidates:
        raise LlamaLaunchError(f"No loadable GGUF model candidates were found in {config.model_dir}.")

    last_error: LlamaLaunchError | None = None
    for candidate in candidates:
        tier, model_path = candidate
        plan = build_launch_plan(config, model_path=model_path, port=selected_port, tier=tier)
        attempts.append(f"{tier or 'unknown'}:{model_path.name}")
        _log_launch_event(
            plan.log_path,
            "attempt",
            {
                "binary": plan.command[0],
                "model": str(plan.model_path),
                "tier": plan.tier,
                "port": plan.port,
                "gpu_mode": plan.gpu_mode,
                "n_gpu_layers": plan.n_gpu_layers,
                "attempts": attempts,
            },
        )
        process: subprocess.Popen[bytes] | None = None
        try:
            process = start_llama_server(plan)
            wait_for_health(plan.port, process, config.health_timeout_seconds)
            _log_launch_event(plan.log_path, "ready", {"port": plan.port, "model": str(plan.model_path)})
            return LlamaLaunchResult(process=process, plan=plan, attempts=attempts)
        except LlamaLaunchError as exc:
            last_error = exc
            _log_launch_event(plan.log_path, "failed", {"model": str(plan.model_path), "error": str(exc)})
            if process and process.poll() is None:
                stop_llama_server(process, timeout_seconds=5)
            elif process:
                _close_process_log(process)
            continue

    raise LlamaLaunchError(
        "All model launch attempts failed. Try a lower tier, CPU mode, or disabling GPU."
        + (f" Last error: {last_error}" if last_error else "")
    )


def resolve_model_candidates(config: LlamaLaunchConfig) -> list[tuple[str | None, Path]]:
    manifest_path = config.model_manifest_path or (config.root / "models" / "manifest.json")
    if manifest_path.exists():
        manifest = load_manifest(manifest_path)
        by_tier = {entry.tier.upper(): entry for entry in manifest}
        tiers = _fallback_tiers(config.preferred_tier)
        candidates: list[tuple[str | None, Path]] = []
        for tier in tiers:
            entry = by_tier.get(tier)
            if entry is None:
                continue
            model_path = config.model_dir / entry.filename
            if model_path.exists():
                candidates.append((entry.tier, model_path))
        return candidates

    return [(None, path) for path in sorted(config.model_dir.glob("*.gguf"))]


def start_llama_server(plan: LlamaLaunchPlan) -> subprocess.Popen[bytes]:
    plan.log_path.parent.mkdir(parents=True, exist_ok=True)
    log_handle = open(plan.log_path, "ab", buffering=0)
    try:
        process = subprocess.Popen(
            plan.command,
            stdout=log_handle,
            stderr=subprocess.STDOUT,
            cwd=str(plan.model_path.parent),
        )
    except FileNotFoundError as exc:
        log_handle.close()
        raise LlamaLaunchError(
            f"llama-server binary was not found: {plan.command[0]}. Set LLAMA_SERVER_BIN or use an image that includes it."
        ) from exc
    process._infiniteai_log_handle = log_handle  # type: ignore[attr-defined]
    return process


def stop_llama_server(process: subprocess.Popen[bytes], timeout_seconds: int = 10) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=timeout_seconds)
    _close_process_log(process)


def wait_for_health(port: int, process: subprocess.Popen[bytes], timeout_seconds: int) -> None:
    url = f"http://127.0.0.1:{port}/health"
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if process.poll() is not None:
            _close_process_log(process)
            raise LlamaLaunchError("llama-server exited before health became ready. Check logs/llama-server.log.")
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if 200 <= response.status < 300:
                    return
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(1)
    raise LlamaLaunchError(f"llama-server did not become healthy at {url} within {timeout_seconds} seconds.")


def _close_process_log(process: subprocess.Popen[bytes]) -> None:
    log_handle = getattr(process, "_infiniteai_log_handle", None)
    if log_handle is not None:
        log_handle.close()


def _fallback_tiers(preferred_tier: str) -> list[str]:
    tiers = ["32B", "14B", "7B"]
    preferred = preferred_tier.upper()
    if preferred not in tiers:
        raise LlamaLaunchError(f"Unsupported preferred model tier: {preferred_tier}")
    return tiers[tiers.index(preferred) :]


def _persist_profile_port(profile_path: Path | None, port: int) -> None:
    if profile_path is None or not profile_path.exists():
        return
    data = json.loads(profile_path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data["llama_port"] = port
        atomic_write_json(profile_path, data)


def _log_launch_event(log_path: Path, event: str, payload: dict[str, object]) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "ts": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "event": event,
        **payload,
    }
    with open(log_path, "a", encoding="utf-8") as handle:
        handle.write("INFINITEAI_LAUNCH " + json.dumps(record, sort_keys=True) + "\n")
