from __future__ import annotations

import json
import os
import socket
import tempfile
import textwrap
import unittest
from pathlib import Path

from tools.llama_launcher import LlamaLaunchConfig, launch_llama_with_fallback, stop_llama_server


class Phase4LauncherTests(unittest.TestCase):
    def test_busy_default_port_uses_next_port_and_logs_ready(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            server = _write_fake_server(root, fail_on=[])
            model_dir = _write_models(root, ["qwen2.5-coder-7b-q4_k_m.gguf"])
            _write_manifest(root)
            logs_dir = root / "logs"

            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.bind(("127.0.0.1", 0))
                sock.listen(1)
                busy_port = sock.getsockname()[1]

                result = launch_llama_with_fallback(
                    LlamaLaunchConfig(
                        root=root,
                        model_dir=model_dir,
                        logs_dir=logs_dir,
                        llama_server_bin=str(server),
                        preferred_port=busy_port,
                        ctx_size=8192,
                        n_gpu_layers=0,
                        health_timeout_seconds=5,
                        preferred_tier="7B",
                        model_manifest_path=root / "models" / "manifest.json",
                        port_attempts=3,
                    )
                )

            try:
                self.assertEqual(result.plan.port, busy_port + 1)
                log_text = (logs_dir / "llama-server.log").read_text(encoding="utf-8")
                self.assertIn('"event": "attempt"', log_text)
                self.assertIn('"event": "ready"', log_text)
                self.assertIn('"n_gpu_layers": 0', log_text)
            finally:
                stop_llama_server(result.process, timeout_seconds=5)

    def test_failed_model_load_falls_back_to_smaller_tier(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            server = _write_fake_server(root, fail_on=["qwen2.5-coder-14b-q4_k_m.gguf"])
            model_dir = _write_models(
                root,
                [
                    "qwen2.5-coder-14b-q4_k_m.gguf",
                    "qwen2.5-coder-7b-q4_k_m.gguf",
                ],
            )
            _write_manifest(root)
            logs_dir = root / "logs"

            result = launch_llama_with_fallback(
                LlamaLaunchConfig(
                    root=root,
                    model_dir=model_dir,
                    logs_dir=logs_dir,
                    llama_server_bin=str(server),
                    preferred_port=_free_port(),
                    ctx_size=8192,
                    n_gpu_layers=0,
                    health_timeout_seconds=5,
                    preferred_tier="14B",
                    model_manifest_path=root / "models" / "manifest.json",
                )
            )

            try:
                self.assertEqual(result.plan.tier, "7B")
                self.assertEqual(result.attempts, ["14B:qwen2.5-coder-14b-q4_k_m.gguf", "7B:qwen2.5-coder-7b-q4_k_m.gguf"])
                log_text = (logs_dir / "llama-server.log").read_text(encoding="utf-8")
                self.assertIn('"event": "failed"', log_text)
                self.assertIn("qwen2.5-coder-14b-q4_k_m.gguf", log_text)
                self.assertIn("qwen2.5-coder-7b-q4_k_m.gguf", log_text)
            finally:
                stop_llama_server(result.process, timeout_seconds=5)

    def test_usb_profile_port_is_persisted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            server = _write_fake_server(root, fail_on=[])
            model_dir = _write_models(root, ["qwen2.5-coder-7b-q4_k_m.gguf"])
            _write_manifest(root)
            profile_path = root / "machines" / "m1" / "profile.json"
            profile_path.parent.mkdir(parents=True)
            profile_path.write_text('{"machine_id":"m1","llama_port":11434}', encoding="utf-8")

            port = _free_port()
            result = launch_llama_with_fallback(
                LlamaLaunchConfig(
                    root=root,
                    model_dir=model_dir,
                    logs_dir=root / "logs",
                    llama_server_bin=str(server),
                    preferred_port=port,
                    ctx_size=8192,
                    n_gpu_layers=0,
                    health_timeout_seconds=5,
                    preferred_tier="7B",
                    model_manifest_path=root / "models" / "manifest.json",
                    profile_path=profile_path,
                )
            )

            try:
                profile = json.loads(profile_path.read_text(encoding="utf-8"))
                self.assertEqual(profile["llama_port"], result.plan.port)
            finally:
                stop_llama_server(result.process, timeout_seconds=5)


def _write_models(root: Path, filenames: list[str]) -> Path:
    model_dir = root / "models"
    model_dir.mkdir(parents=True, exist_ok=True)
    for filename in filenames:
        (model_dir / filename).write_text("fake model", encoding="utf-8")
    return model_dir


def _write_manifest(root: Path) -> None:
    manifest = [
        {
            "filename": "qwen2.5-coder-32b-q4_k_m.gguf",
            "name": "qwen2.5-coder-32b",
            "tier": "32B",
            "size_gb": 20.0,
            "layers": 64,
            "recommended_ctx": 8192,
            "sha256": "",
        },
        {
            "filename": "qwen2.5-coder-14b-q4_k_m.gguf",
            "name": "qwen2.5-coder-14b",
            "tier": "14B",
            "size_gb": 9.0,
            "layers": 40,
            "recommended_ctx": 8192,
            "sha256": "",
        },
        {
            "filename": "qwen2.5-coder-7b-q4_k_m.gguf",
            "name": "qwen2.5-coder-7b",
            "tier": "7B",
            "size_gb": 4.36,
            "layers": 28,
            "recommended_ctx": 8192,
            "sha256": "",
        },
    ]
    manifest_path = root / "models" / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")


def _write_fake_server(root: Path, fail_on: list[str]) -> Path:
    script = root / "fake-llama-server.py"
    script.write_text(
        textwrap.dedent(
            f"""\
            #!/usr/bin/env python3
            import argparse
            import json
            import sys
            from http.server import BaseHTTPRequestHandler, HTTPServer
            from pathlib import Path

            parser = argparse.ArgumentParser()
            parser.add_argument("-m", dest="model")
            parser.add_argument("--host", default="127.0.0.1")
            parser.add_argument("--port", type=int, required=True)
            parser.add_argument("--ctx-size")
            parser.add_argument("--n-gpu-layers")
            parser.add_argument("--embedding", action="store_true")
            parser.add_argument("--jinja", action="store_true")
            args = parser.parse_args()

            if Path(args.model).name in {fail_on!r}:
                print("fake model load failure", file=sys.stderr)
                sys.exit(42)

            class Handler(BaseHTTPRequestHandler):
                def do_GET(self):
                    if self.path == "/health":
                        body = b'{{"status":"ok"}}'
                    else:
                        body = json.dumps({{"models": [{{"name": Path(args.model).name}}]}}).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

                def log_message(self, _format, *args):
                    return

            HTTPServer((args.host, args.port), Handler).serve_forever()
            """
        ),
        encoding="utf-8",
    )
    os.chmod(script, 0o755)
    return script


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


if __name__ == "__main__":
    unittest.main()
