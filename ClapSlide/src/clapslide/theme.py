"""Obsidian Studio & Precision Hardware design system for ClapSlide."""
from __future__ import annotations

# Obsidian Studio dark palette tokens (matching clapslide.vercel.app)
BG_CANVAS = "#000000"     # Deep obsidian canvas
BG_SURFACE = "#181818"    # Primary surface
BG_CARD = "#181818"       # Elevated card
BG_CARD_ALT = "#1F1F1F"   # Secondary card well
BG_ELEVATED = "#272727"   # Control surface
BG_INPUT = "#111111"      # Recessed input well

BORDER_SUBTLE = "#272727" # Subtle hairline
BORDER_STRONG = "#313131" # Crisp card border
BORDER_ACCENT = "#D14325" # Signal vermilion

TEXT_PRIMARY = "#FFFFFF"   # Crisp white
TEXT_SECONDARY = "#B3B3B3" # Soft silver
TEXT_MUTED = "#7A7A7A"     # Muted steel

ACCENT = "#D14325"         # Signal Vermilion
ACCENT_BRIGHT = "#E55335"
ACCENT_DARK = "#B2351A"
SAGE = "#34A853"           # Live studio green
OCHRE = "#E5B84B"          # Warm amber
CRIMSON = "#E05252"        # Stop / error
SLATE_BLUE = "#5899E2"     # Voice test accent

# Legacy aliases used by widgets
ACCENT_GLOW = ACCENT
AMBER = OCHRE
CORAL = CRIMSON
CYAN = SLATE_BLUE


def build_stylesheet() -> str:
    return f"""
    QMainWindow, QWidget#rootCanvas {{
        background-color: {BG_CANVAS};
        color: {TEXT_PRIMARY};
        font-family: "Segoe UI Variable", "Segoe UI", "Inter", sans-serif;
    }}

    QLabel {{
        color: {TEXT_PRIMARY};
        background: transparent;
    }}

    QLabel#brandTitle {{
        font-size: 25px;
        font-weight: 800;
        letter-spacing: -0.7px;
        color: {TEXT_PRIMARY};
    }}

    QLabel#brandSubtitle {{
        font-size: 12px;
        color: {TEXT_SECONDARY};
    }}

    QLabel#versionBadge {{
        background-color: {BG_ELEVATED};
        color: {TEXT_SECONDARY};
        border: 1px solid {BORDER_SUBTLE};
        border-radius: 5px;
        padding: 2px 7px;
        font-size: 10px;
        font-weight: 700;
    }}

    QFrame#card {{
        background-color: {BG_CARD};
        border: 1px solid {BORDER_SUBTLE};
        border-radius: 10px;
    }}

    QFrame#cardAccent {{
        background-color: {BG_CARD};
        border: 1px solid {BORDER_STRONG};
        border-radius: 10px;
    }}

    QLabel#sectionTag {{
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 1.5px;
        color: {TEXT_MUTED};
    }}

    QLabel#cardTitle {{
        font-size: 14px;
        font-weight: 700;
        color: {TEXT_PRIMARY};
    }}

    QLabel#muted {{
        font-size: 11px;
        color: {TEXT_MUTED};
    }}

    QLabel#secondary {{
        font-size: 12px;
        color: {TEXT_SECONDARY};
    }}

    QLabel#slideCounter {{
        font-size: 12px;
        font-weight: 700;
        color: {TEXT_PRIMARY};
        background-color: {BG_ELEVATED};
        border: 1px solid {BORDER_SUBTLE};
        border-radius: 5px;
        padding: 3px 9px;
    }}

    QLabel#actionReadout {{
        font-size: 18px;
        font-weight: 800;
        color: {TEXT_PRIMARY};
        letter-spacing: -0.3px;
    }}

    QPushButton {{
        background-color: {BG_ELEVATED};
        color: {TEXT_PRIMARY};
        border: 1px solid {BORDER_STRONG};
        border-radius: 7px;
        padding: 8px 14px;
        font-size: 12px;
        font-weight: 600;
    }}

    QPushButton:hover {{
        background-color: #313131;
        border-color: #4A4A4A;
    }}

    QPushButton:pressed {{
        background-color: #1F1F1F;
    }}

    QPushButton:disabled {{
        background-color: {BG_SURFACE};
        color: {TEXT_MUTED};
        border-color: {BORDER_SUBTLE};
    }}

    QPushButton#primaryCta {{
        background-color: #FFFFFF;
        color: #000000;
        border: 1px solid #FFFFFF;
        border-radius: 8px;
        padding: 12px 20px;
        font-size: 13px;
        font-weight: 700;
        letter-spacing: 0.2px;
    }}

    QPushButton#primaryCta:hover {{
        background-color: #E6E6E6;
    }}

    QPushButton#primaryCta:pressed {{
        background-color: #CCCCCC;
    }}

    QPushButton#primaryCta:disabled {{
        background-color: #272727;
        color: #6E6E6E;
        border-color: {BORDER_SUBTLE};
    }}

    QPushButton#stopCta {{
        background-color: #1F1F1F;
        color: {CRIMSON};
        border: 1px solid #4A2828;
        border-radius: 8px;
        padding: 12px 18px;
        font-size: 13px;
        font-weight: 700;
    }}

    QPushButton#stopCta:hover {{
        background-color: #2D1818;
        border-color: {CRIMSON};
    }}

    QPushButton#stopCta:disabled {{
        background-color: {BG_SURFACE};
        color: {TEXT_MUTED};
        border-color: {BORDER_SUBTLE};
    }}

    QPushButton#simButton {{
        background-color: {BG_INPUT};
        color: {TEXT_PRIMARY};
        border: 1px solid {BORDER_SUBTLE};
        border-radius: 7px;
        padding: 8px 10px;
        font-size: 11px;
        font-weight: 600;
    }}

    QPushButton#simButton:hover {{
        background-color: {BG_ELEVATED};
        border-color: {TEXT_PRIMARY};
    }}

    QPushButton#ghostButton {{
        background: transparent;
        color: {TEXT_SECONDARY};
        border: 1px solid transparent;
        border-radius: 6px;
        padding: 5px 9px;
        font-size: 11px;
        font-weight: 600;
    }}

    QPushButton#ghostButton:hover {{
        background-color: {BG_ELEVATED};
        color: {TEXT_PRIMARY};
        border-color: {BORDER_SUBTLE};
    }}

    QComboBox {{
        background-color: {BG_INPUT};
        color: {TEXT_PRIMARY};
        border: 1px solid {BORDER_STRONG};
        border-radius: 7px;
        padding: 7px 11px;
        font-size: 12px;
        font-weight: 500;
    }}

    QComboBox:hover {{
        border-color: {TEXT_PRIMARY};
    }}

    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {BG_CARD};
        color: {TEXT_PRIMARY};
        border: 1px solid {BORDER_STRONG};
        selection-background-color: {BG_ELEVATED};
        selection-color: {TEXT_PRIMARY};
        outline: none;
        padding: 4px;
    }}

    QLineEdit {{
        background-color: {BG_INPUT};
        color: {TEXT_PRIMARY};
        border: 1px solid {BORDER_STRONG};
        border-radius: 7px;
        padding: 4px 10px;
        min-height: 24px;
        font-size: 12px;
        font-weight: 600;
        selection-background-color: {ACCENT};
        selection-color: #FFFDFA;
    }}

    QLineEdit:focus {{
        border-color: #FFFFFF;
        background-color: #181818;
    }}

    QSlider::groove:horizontal {{
        height: 5px;
        background: {BG_ELEVATED};
        border: 1px solid {BORDER_SUBTLE};
        border-radius: 3px;
    }}

    QSlider::sub-page:horizontal {{
        background: {ACCENT};
        border-radius: 3px;
    }}

    QSlider::handle:horizontal {{
        background: {BG_CARD};
        border: 2px solid {TEXT_PRIMARY};
        width: 14px;
        height: 14px;
        margin: -6px 0;
        border-radius: 8px;
    }}

    QSlider::handle:horizontal:hover {{
        border-color: {ACCENT};
    }}

    QCheckBox {{
        color: {TEXT_SECONDARY};
        font-size: 11px;
        font-weight: 600;
        spacing: 7px;
    }}

    QCheckBox::indicator {{
        width: 15px;
        height: 15px;
        border-radius: 4px;
        border: 1px solid {BORDER_STRONG};
        background-color: {BG_CARD};
    }}

    QCheckBox::indicator:checked {{
        background-color: {TEXT_PRIMARY};
        border-color: {TEXT_PRIMARY};
    }}

    QFrame#bannerWarn {{
        background-color: #241E12;
        border: 1px solid #59441D;
        border-radius: 7px;
    }}

    QFrame#bannerError {{
        background-color: #261414;
        border: 1px solid #5C2828;
        border-radius: 7px;
    }}

    QFrame#bannerInfo {{
        background-color: #14241A;
        border: 1px solid #264D34;
        border-radius: 7px;
    }}

    QToolTip {{
        background-color: {TEXT_PRIMARY};
        color: {BG_CARD};
        border: none;
        padding: 5px 8px;
        font-size: 11px;
    }}
    """
