from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.binaries import get_llama_binary_spec, resolve_llama_binary
from tools.detect import GpuInfo, choose_model_tier, fallback_tiers
from tools.model_manifest import (
    available_fallback_chain,
    calc_layers,
    load_manifest,
    resolve_gpu_layers,
    resolve_model_for_tier,
)
from tools.runtime import PlatformInfo


class Phase2DetectionTests(unittest.TestCase):
    def test_model_tier_selection_heuristic_and_override(self) -> None:
        self.assertEqual(choose_model_tier(32.0), "32B")
        self.assertEqual(choose_model_tier(16.0), "14B")
        self.assertEqual(choose_model_tier(7.5), "7B")
        self.assertEqual(choose_model_tier(7.5, override="14b"), "14B")
        with self.assertRaises(ValueError):
            choose_model_tier(7.5, override="70B")

    def test_fallback_order_is_deterministic(self) -> None:
        self.assertEqual(fallback_tiers("32B"), ["32B", "14B", "7B"])
        self.assertEqual(fallback_tiers("14B"), ["14B", "7B"])
        self.assertEqual(fallback_tiers("7B"), ["7B"])

    def test_gpu_layer_calculation_uses_manifest_metadata(self) -> None:
        self.assertEqual(calc_layers(vram_mb=0, model_layers=28, model_size_gb=4.36), 0)
        self.assertEqual(calc_layers(vram_mb=3072, model_layers=28, model_size_gb=4.0), 14)
        self.assertEqual(calc_layers(vram_mb=12288, model_layers=28, model_size_gb=4.0), 28)

    def test_gpu_layer_mode_resolution(self) -> None:
        self.assertEqual(resolve_gpu_layers("disabled", auto_layers=12), 0)
        self.assertEqual(resolve_gpu_layers("full", auto_layers=12), 999)
        self.assertEqual(resolve_gpu_layers("auto", auto_layers=12), 12)
        self.assertEqual(resolve_gpu_layers("manual", auto_layers=12, override=7), 7)
        with self.assertRaises(ValueError):
            resolve_gpu_layers("manual", auto_layers=12)


class Phase2ManifestTests(unittest.TestCase):
    def test_manifest_loads_and_resolves_available_fallback(self) -> None:
        root = Path(__file__).resolve().parents[1]
        manifest = load_manifest(root / "models" / "manifest.json")

        selected = resolve_model_for_tier(root, "32B", manifest)
        chain = available_fallback_chain(root, "32B", manifest)

        self.assertIsNotNone(selected)
        self.assertEqual(selected.tier, "7B")
        self.assertEqual([entry.tier for entry in chain], ["7B"])


class Phase2BinaryTests(unittest.TestCase):
    def test_linux_binary_prefers_gpu_then_cpu_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            cpu = bin_dir / "llama-server-linux-cpu"
            cpu.write_text("#!/bin/sh\n", encoding="utf-8")

            resolved = resolve_llama_binary(
                root,
                PlatformInfo("linux", "x86_64", "linux-x64"),
                GpuInfo("nvidia", 8192, "-cuda", 0),
            )
            self.assertEqual(resolved, cpu)

            cuda = bin_dir / "llama-server-linux-cuda"
            cuda.write_text("#!/bin/sh\n", encoding="utf-8")
            resolved = resolve_llama_binary(
                root,
                PlatformInfo("linux", "x86_64", "linux-x64"),
                GpuInfo("nvidia", 8192, "-cuda", 0),
            )
            self.assertEqual(resolved, cuda)

    def test_disabled_gpu_uses_cpu_binary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            cpu = bin_dir / "llama-server-linux-cpu"
            cuda = bin_dir / "llama-server-linux-cuda"
            cpu.write_text("#!/bin/sh\n", encoding="utf-8")
            cuda.write_text("#!/bin/sh\n", encoding="utf-8")

            resolved = resolve_llama_binary(
                root,
                PlatformInfo("linux", "x86_64", "linux-x64"),
                GpuInfo("nvidia", 8192, "-cuda", 0),
                gpu_mode="disabled",
            )
            self.assertEqual(resolved, cpu)

    def test_macos_and_windows_binary_resolution_uses_platform_specific_targets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "bin" / "llama-b8855-mac-arm").mkdir(parents=True)
            (root / "bin" / "llama-b8855-mac-arm" / "llama-server").write_text("#!/bin/sh\n", encoding="utf-8")
            (root / "bin" / "llama-b8855-win-x64").mkdir(parents=True)
            (root / "bin" / "llama-b8855-win-x64" / "llama-server.exe").write_text("binary", encoding="utf-8")

            self.assertEqual(
                resolve_llama_binary(root, PlatformInfo("darwin", "arm64", "mac-arm"), GpuInfo("none", 0, "", 0)),
                root / "bin" / "llama-b8855-mac-arm" / "llama-server",
            )
            self.assertEqual(
                resolve_llama_binary(root, PlatformInfo("windows", "x86_64", "win-x64"), GpuInfo("none", 0, "", 0)),
                root / "bin" / "llama-b8855-win-x64" / "llama-server.exe",
            )

    def test_llama_specs_reference_real_release_assets(self) -> None:
        self.assertEqual(get_llama_binary_spec("mac-arm").asset_name, "llama-b8855-bin-macos-arm64.tar.gz")
        self.assertEqual(get_llama_binary_spec("mac-x86").asset_name, "llama-b8855-bin-macos-x64.tar.gz")
        self.assertEqual(get_llama_binary_spec("win-x64").asset_name, "llama-b8855-bin-win-cpu-x64.zip")


if __name__ == "__main__":
    unittest.main()
