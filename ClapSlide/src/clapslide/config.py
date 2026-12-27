"""Persistent JSON configuration for ClapSlide."""
from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path

from .constants import (
    DEFAULT_CENTROID_MIN_HZ,
    DEFAULT_CLAP_GAP_SEC,
    DEFAULT_CREST_MIN,
    DEFAULT_HF_RATIO_MIN,
    DEFAULT_REFRACTORY_SEC,
    DEFAULT_THRESHOLD,
    DEFAULT_TRANSIENT_MIN,
    get_config_file,
)

logger = logging.getLogger("clapslide.config")


@dataclass
class AppConfig:
    threshold: float = DEFAULT_THRESHOLD
    crest_min: float = DEFAULT_CREST_MIN
    refractory_sec: float = DEFAULT_REFRACTORY_SEC
    clap_gap_sec: float = DEFAULT_CLAP_GAP_SEC
    transient_min: float = DEFAULT_TRANSIENT_MIN
    hf_ratio_min: float = DEFAULT_HF_RATIO_MIN
    centroid_min_hz: float = DEFAULT_CENTROID_MIN_HZ
    noise_floor: float = 0.015
    snap_trained: bool = False
    snap_sample_count: int = 0
    selected_mic_name: str = ""
    last_file_path: str = ""
    simulation_mode: bool = False
    next_words: str = "next, advance"
    prev_words: str = "back, previous, return"
    first_words: str = "first, reset"
    voice_cooldown_sec: float = 0.85
    voice_min_conf: float = 0.78
    voice_trained: bool = False
    voice_train_count: int = 0
    pet_name: str = "Fox"
    pet_accessory: str = "None"
    pointer_style: str = "Spotlight"
    show_pet_hud: bool = True

    def clamp(self) -> "AppConfig":
        self.threshold = max(0.04, min(0.90, float(self.threshold)))
        self.crest_min = max(1.5, min(7.0, float(self.crest_min)))
        self.refractory_sec = max(0.10, min(0.50, float(self.refractory_sec)))
        self.clap_gap_sec = max(0.30, min(1.20, float(self.clap_gap_sec)))
        self.transient_min = max(0.05, min(1.50, float(self.transient_min)))
        self.hf_ratio_min = max(0.0, min(0.90, float(self.hf_ratio_min)))
        self.centroid_min_hz = max(0.0, min(8000.0, float(self.centroid_min_hz)))
        self.noise_floor = max(0.001, min(0.30, float(self.noise_floor)))
        self.voice_cooldown_sec = max(0.40, min(2.50, float(self.voice_cooldown_sec)))
        self.voice_min_conf = max(0.45, min(0.98, float(self.voice_min_conf)))
        return self


def load_config(path: Path | None = None) -> AppConfig:
    target = path or get_config_file()
    if not target.exists():
        return AppConfig()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        known = {k: v for k, v in raw.items() if k in AppConfig.__dataclass_fields__}
        return AppConfig(**known).clamp()
    except Exception as exc:
        logger.warning("Failed to load config (%s); using defaults.", exc)
        return AppConfig()


def save_config(cfg: AppConfig, path: Path | None = None) -> None:
    target = path or get_config_file()
    cfg.clamp()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
    except Exception as exc:
        logger.warning("Failed to save config: %s", exc)
