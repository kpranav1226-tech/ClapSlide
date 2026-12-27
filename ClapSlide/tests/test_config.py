"""Tests for configuration persistence and clamping."""
from __future__ import annotations

from pathlib import Path

from clapslide.config import AppConfig, load_config, save_config


def test_config_roundtrip(tmp_path: Path):
    cfg_file = tmp_path / "config.json"
    cfg = AppConfig(threshold=0.42, clap_gap_sec=0.65, selected_mic_name="Studio Mic", simulation_mode=True)
    save_config(cfg, cfg_file)

    loaded = load_config(cfg_file)
    assert loaded.threshold == 0.42
    assert loaded.clap_gap_sec == 0.65
    assert loaded.selected_mic_name == "Studio Mic"
    assert loaded.simulation_mode is True


def test_config_clamps_invalid_values():
    cfg = AppConfig(threshold=9.0, clap_gap_sec=0.01, refractory_sec=5.0).clamp()
    assert cfg.threshold == 0.90
    assert cfg.clap_gap_sec == 0.30
    assert cfg.refractory_sec == 0.50


def test_config_corrupt_file_falls_back(tmp_path: Path):
    cfg_file = tmp_path / "broken.json"
    cfg_file.write_text("{not valid json", encoding="utf-8")
    loaded = load_config(cfg_file)
    assert isinstance(loaded, AppConfig)
