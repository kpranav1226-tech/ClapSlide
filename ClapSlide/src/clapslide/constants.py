"""Application constants and paths for ClapSlide."""
from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "ClapSlide"
APP_VERSION = "2.0.0"
APP_AUTHOR = "ClapSlide Studio"
APP_ID = "com.clapslide.desktop.2"

SUPPORTED_EXTENSIONS = (".pptx", ".ppt", ".pptm", ".ppsx", ".ppsm")
SUPPORTED_FILTER = (
    "PowerPoint Presentations (*.pptx *.ppt *.pptm *.ppsx *.ppsm);;"
    "All Files (*.*)"
)

SAMPLE_RATE = 44100
BLOCK_SIZE = 512

DEFAULT_THRESHOLD = 0.06
DEFAULT_CREST_MIN = 2.4
DEFAULT_REFRACTORY_SEC = 0.24
DEFAULT_CLAP_GAP_SEC = 0.58
DEFAULT_MAX_CLAPS = 3
DEFAULT_TRANSIENT_MIN = 0.55
DEFAULT_HF_RATIO_MIN = 0.65
DEFAULT_CENTROID_MIN_HZ = 2800.0
TRAIN_SNAP_SAMPLES = 3

def get_app_data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    if base:
        path = Path(base) / APP_NAME
    else:
        path = Path.home() / f".{APP_NAME.lower()}"
    path.mkdir(parents=True, exist_ok=True)
    return path

def get_log_dir() -> Path:
    path = get_app_data_dir() / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path

def get_log_file() -> Path:
    return get_log_dir() / "clapslide.log"

def get_config_file() -> Path:
    return get_app_data_dir() / "config.json"

def get_assets_dir() -> Path:
    """Resolve assets directory in both source and PyInstaller frozen builds."""
    import sys
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidate = Path(sys._MEIPASS) / "clapslide" / "assets"
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parent / "assets"
