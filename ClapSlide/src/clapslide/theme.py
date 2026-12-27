"""Stockholm Editorial & Braun Hardware design system for ClapSlide (zero AI colors)."""
from __future__ import annotations

# Warm paper & hardware palette tokens (WCAG AA+ contrast)
BG_CANVAS = "#F5F1E8"     # Warm alabaster paper
BG_SURFACE = "#EFEAE0"    # Soft linen
BG_CARD = "#FFFDFA"       # Crisp matte ivory
BG_CARD_ALT = "#F8F4EC"   # Recessed ivory
BG_ELEVATED = "#ECE6D9"   # Warm stone control surface
BG_INPUT = "#F7F3EB"      # Tactile input well

BORDER_SUBTLE = "#DED7C8" # Sand hairline
BORDER_STRONG = "#C5BBA8" # Stone rule
BORDER_ACCENT = "#D14325" # Signal vermilion

TEXT_PRIMARY = "#181715"   # Espresso ink
TEXT_SECONDARY = "#59544C" # Warm slate
TEXT_MUTED = "#837C70"     # Stone gray

ACCENT = "#D14325"         # Signal Vermilion (Braun / Teenage Engineering button)
ACCENT_BRIGHT = "#E05232"
ACCENT_DARK = "#B2351A"
SAGE = "#2C6E49"           # Grounded Forest Sage (live / ready indicator)
OCHRE = "#B7791F"          # Warm Ochre (warning / launching)
CRIMSON = "#A82424"        # Deep Crimson (stop / error)
SLATE_BLUE = "#335C67"     # Muted Petrol (voice test)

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
        background-color: #E4DDD0;
        border-color: #A89E8B;
    }}

    QPushButton:pressed {{
        background-color: #DBD2C3;
    }}

    QPushButton:disabled {{
        background-color: {BG_SURFACE};
        color: {TEXT_MUTED};
        border-color: {BORDER_SUBTLE};
    }}

    QPushButton#primaryCta {{
        background-color: {ACCENT};
        color: #FFFDFA;
        border: 1px solid {ACCENT_DARK};
        border-radius: 8px;
        padding: 12px 20px;
        font-size: 13px;
        font-weight: 700;
        letter-spacing: 0.2px;
    }}

    QPushButton#primaryCta:hover {{
        background-color: {ACCENT_BRIGHT};
    }}

    QPushButton#primaryCta:pressed {{
        background-color: {ACCENT_DARK};
    }}

    QPushButton#primaryCta:disabled {{
        background-color: #E5DED2;
        color: #9A9285;
        border-color: {BORDER_SUBTLE};
    }}

    QPushButton#stopCta {{
        background-color: {BG_CARD};
        color: {CRIMSON};
        border: 1px solid #D5B5B5;
        border-radius: 8px;
        padding: 12px 18px;
        font-size: 13px;
        font-weight: 700;
    }}

    QPushButton#stopCta:hover {{
        background-color: #FBF1F1;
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
        border-color: {ACCENT};
        background-color: #FFFFFF;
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
        background-color: #FDF6E7;
        border: 1px solid #DFC48E;
        border-radius: 7px;
    }}

    QFrame#bannerError {{
        background-color: #FBEFEF;
        border: 1px solid #DEB7B7;
        border-radius: 7px;
    }}

    QFrame#bannerInfo {{
        background-color: #EEF5F0;
        border: 1px solid #BDD2C4;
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
