"""Main desktop window for ClapSlide — Offline Voice Trigger Word Edition."""
from __future__ import annotations

import logging
import os
import queue
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from .audio import AudioDeviceInfo, list_input_devices
from .config import AppConfig, load_config, save_config
from .constants import (
    APP_NAME,
    APP_VERSION,
    SUPPORTED_EXTENSIONS,
    SUPPORTED_FILTER,
    get_assets_dir,
    get_log_file,
)
from .bt_server import BluetoothRemoteServer, make_qr_pixmap
from .laser_overlay import POINTER_STYLES, LaserPointerOverlay
from .pet_hud import ACCESSORY_CHOICES, PET_CHOICES, PresenterPetHUD
from .powerpoint import PowerPointController, SlideStatus, detect_powerpoint_path
from .theme import (
    ACCENT,
    ACCENT_BRIGHT,
    AMBER,
    CORAL,
    CYAN,
    SAGE,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    build_stylesheet,
)
from .voice import (
    DEFAULT_FIRST_WORDS,
    DEFAULT_MIN_CONF,
    DEFAULT_NEXT_WORDS,
    DEFAULT_PREV_WORDS,
    TRAIN_VOICE_SAMPLES,
    VoiceCommandEngine,
    VoiceCommandEvent,
    is_vosk_available,
)
from .widgets import ClapRingIndicator, DropZoneCard, LiveWaveformMeter, StatusPill

logger = logging.getLogger("clapslide.ui")


class ClapSlideMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} — Offline Voice Slide Controller")
        self.resize(1060, 800)
        self.setMinimumSize(980, 760)
        self.setStyleSheet(build_stylesheet())

        self._load_window_icon()

        # Core state
        self.config: AppConfig = load_config()
        self.voice = VoiceCommandEngine(
            cooldown_sec=self.config.voice_cooldown_sec,
            min_confidence=self.config.voice_min_conf,
        )
        self._train_done = 0
        self._train_target = TRAIN_VOICE_SAMPLES
        self.voice.set_words(
            self.config.next_words or DEFAULT_NEXT_WORDS,
            self.config.prev_words or DEFAULT_PREV_WORDS,
            self.config.first_words or DEFAULT_FIRST_WORDS,
        )
        self.ppt = PowerPointController(on_status=self._on_ppt_status_bg)
        self._ppt_status_queue: queue.Queue[SlideStatus] = queue.Queue()
        self._remote_cmd_queue: queue.Queue[str] = queue.Queue()
        self._laser_queue: queue.Queue[tuple[float, float, bool]] = queue.Queue(maxsize=24)
        self.remote_server = BluetoothRemoteServer(
            on_action=lambda act: self._remote_cmd_queue.put(act),
            get_status=self._remote_status_payload,
            on_laser=self._on_laser_bg,
        )
        # Auto-start Bluetooth RFCOMM listener so phones can discover ClapSlide immediately
        self.remote_server.start()
        self._current_slide = 0
        self._total_slides = 0
        self._blackout_active = False
        self.pet_hud = PresenterPetHUD(pet_name=self.config.pet_name or "Fox")
        self.pet_hud.set_accessory(self.config.pet_accessory or "None")
        self.laser_overlay = LaserPointerOverlay(style=self.config.pointer_style or "Spotlight")

        self.devices: list[AudioDeviceInfo] = []
        self.selected_file: Path | None = None
        self.session_active = False
        self.mic_monitor_active = False
        self._last_slide_poll = 0.0
        self._last_word_text = ""
        self._last_word_time = 0.0
        self._sim_slide_num = 1
        self._sim_slide_total = 10

        self._build_ui()
        self._apply_config_to_ui()
        self._refresh_devices()
        self._check_environment_banners()

        # 60 FPS UI tick for laser pointer, waveform, voice commands, and thread-safe queues
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def _load_window_icon(self) -> None:
        assets = get_assets_dir()
        for name in ("clapslide.ico", "clapslide.png"):
            p = assets / name
            if p.exists():
                self.setWindowIcon(QIcon(str(p)))
                return

    def _build_ui(self) -> None:
        root = QWidget(self)
        root.setObjectName("rootCanvas")
        self.setCentralWidget(root)

        outer = QVBoxLayout(root)
        outer.setContentsMargins(28, 22, 28, 20)
        outer.setSpacing(14)

        # ── Top Header ──────────────────────────────────────────────
        header = QHBoxLayout()
        header.setSpacing(12)

        logo_label = QLabel(self)
        logo_path = get_assets_dir() / "clapslide.png"
        if logo_path.exists():
            pm = QPixmap(str(logo_path)).scaled(
                42, 42, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            logo_label.setPixmap(pm)
        logo_label.setFixedSize(44, 44)
        header.addWidget(logo_label)

        brand_col = QVBoxLayout()
        brand_col.setSpacing(1)
        title_row = QHBoxLayout()
        title_row.setSpacing(9)
        brand = QLabel("ClapSlide", self)
        brand.setObjectName("brandTitle")
        ver = QLabel(f"v{APP_VERSION}", self)
        ver.setObjectName("versionBadge")
        offline_badge = QLabel("OFFLINE VOICE", self)
        offline_badge.setStyleSheet(
            f"background-color: #14241A; color: {SAGE}; border: 1px solid #264D34;"
            " border-radius: 5px; padding: 2px 7px; font-size: 9px; font-weight: 700; letter-spacing: 0.6px;"
        )
        title_row.addWidget(brand)
        title_row.addWidget(ver, alignment=Qt.AlignmentFlag.AlignVCenter)
        title_row.addWidget(offline_badge, alignment=Qt.AlignmentFlag.AlignVCenter)
        title_row.addStretch()

        sub = QLabel("Hands-free PowerPoint controller powered by custom offline voice words", self)
        sub.setObjectName("brandSubtitle")
        brand_col.addLayout(title_row)
        brand_col.addWidget(sub)
        header.addLayout(brand_col)
        header.addStretch()

        self.pet_combo = QComboBox(self)
        self.pet_combo.addItems(PET_CHOICES)
        self.pet_combo.setToolTip("Choose your floating 3D-style presenter pet")
        self.pet_combo.setFixedWidth(98)
        self.pet_combo.currentTextChanged.connect(self._on_pet_changed)
        header.addWidget(self.pet_combo, alignment=Qt.AlignmentFlag.AlignVCenter)

        self.acc_combo = QComboBox(self)
        self.acc_combo.addItems(ACCESSORY_CHOICES)
        self.acc_combo.setToolTip("Choose a wearable accessory for your pet")
        self.acc_combo.setFixedWidth(88)
        self.acc_combo.currentTextChanged.connect(self._on_accessory_changed)
        header.addWidget(self.acc_combo, alignment=Qt.AlignmentFlag.AlignVCenter)

        self.ptr_combo = QComboBox(self)
        self.ptr_combo.addItems(POINTER_STYLES)
        self.ptr_combo.setToolTip("Choose Bluetooth pointer style (Spotlight, Comet, Target)")
        self.ptr_combo.setFixedWidth(94)
        self.ptr_combo.currentTextChanged.connect(self._on_pointer_style_changed)
        header.addWidget(self.ptr_combo, alignment=Qt.AlignmentFlag.AlignVCenter)

        self.pet_toggle = QCheckBox("Pet HUD", self)
        self.pet_toggle.setToolTip("Show floating animated pet companion during presentations")
        self.pet_toggle.toggled.connect(self._on_pet_toggled)
        header.addWidget(self.pet_toggle, alignment=Qt.AlignmentFlag.AlignVCenter)

        self.sim_toggle = QCheckBox("Sim (no mic)", self)
        self.sim_toggle.toggled.connect(self._on_sim_mode_toggled)
        header.addWidget(self.sim_toggle, alignment=Qt.AlignmentFlag.AlignVCenter)

        self.status_pill = StatusPill("READY", self)
        header.addWidget(self.status_pill, alignment=Qt.AlignmentFlag.AlignVCenter)
        outer.addLayout(header)

        # ── Inline alert banner ─────────────────────────────────────
        self.banner = QFrame(self)
        self.banner.setObjectName("bannerWarn")
        banner_layout = QHBoxLayout(self.banner)
        banner_layout.setContentsMargins(14, 9, 14, 9)
        self.banner_label = QLabel("", self.banner)
        self.banner_label.setWordWrap(True)
        self.banner_label.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 12px; border: none; background: transparent;")
        banner_layout.addWidget(self.banner_label, 1)
        self.banner_close = QPushButton("Dismiss", self.banner)
        self.banner_close.setObjectName("ghostButton")
        self.banner_close.clicked.connect(self.banner.hide)
        banner_layout.addWidget(self.banner_close)
        self.banner.hide()
        outer.addWidget(self.banner)

        # ── Two-Column Main Workspace ───────────────────────────────
        body = QHBoxLayout()
        body.setSpacing(18)
        outer.addLayout(body, 1)

        left_col = QVBoxLayout()
        left_col.setSpacing(16)
        right_col = QVBoxLayout()
        right_col.setSpacing(16)
        body.addLayout(left_col, 11)
        body.addLayout(right_col, 10)

        # Card 1: Presentation Deck
        deck_card = self._make_card()
        dl = QVBoxLayout(deck_card)
        dl.setContentsMargins(20, 16, 20, 16)
        dl.setSpacing(11)

        deck_hdr = QHBoxLayout()
        deck_tag = QLabel("01  •  PRESENTATION DECK", deck_card)
        deck_tag.setObjectName("sectionTag")
        deck_hdr.addWidget(deck_tag)
        deck_hdr.addStretch()
        self.open_loc_btn = QPushButton("Open Folder", deck_card)
        self.open_loc_btn.setObjectName("ghostButton")
        self.open_loc_btn.clicked.connect(self._open_file_location)
        deck_hdr.addWidget(self.open_loc_btn)
        dl.addLayout(deck_hdr)

        self.drop_zone = DropZoneCard(deck_card)
        self.drop_zone.file_dropped.connect(self._import_file_path)
        self.drop_zone.browse_clicked.connect(self._choose_file)
        dl.addWidget(self.drop_zone)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.browse_btn = QPushButton("Browse PowerPoint…", deck_card)
        self.browse_btn.clicked.connect(self._choose_file)
        self.clear_file_btn = QPushButton("Clear", deck_card)
        self.clear_file_btn.clicked.connect(self._clear_file)
        btn_row.addWidget(self.browse_btn, 1)
        btn_row.addWidget(self.clear_file_btn)
        dl.addLayout(btn_row)
        left_col.addWidget(deck_card)

        # Card 2: Offline Voice Engine & Trigger Words
        voice_card = self._make_card()
        vl = QVBoxLayout(voice_card)
        vl.setContentsMargins(20, 16, 20, 16)
        vl.setSpacing(10)

        voice_hdr = QHBoxLayout()
        voice_tag = QLabel("02  •  TRIGGER WORDS & MICROPHONE", voice_card)
        voice_tag.setObjectName("sectionTag")
        voice_hdr.addWidget(voice_tag)
        voice_hdr.addStretch()
        self.refresh_mic_btn = QPushButton("Refresh Mics", voice_card)
        self.refresh_mic_btn.setObjectName("ghostButton")
        self.refresh_mic_btn.clicked.connect(self._refresh_devices)
        voice_hdr.addWidget(self.refresh_mic_btn)
        vl.addLayout(voice_hdr)

        self.mic_combo = QComboBox(voice_card)
        self.mic_combo.currentIndexChanged.connect(self._on_mic_changed)
        vl.addWidget(self.mic_combo)

        self.waveform = LiveWaveformMeter(voice_card)
        self.waveform.set_threshold(0.18, 0.18)
        vl.addWidget(self.waveform)

        # Trigger word grid
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)

        def make_lbl(text: str) -> QLabel:
            lbl = QLabel(text, voice_card)
            lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px; font-weight: 600; border: none; background: transparent;")
            return lbl

        self.next_input = QLineEdit(voice_card)
        self.next_input.setPlaceholderText("e.g. next, advance")
        self.next_input.textChanged.connect(self._on_words_changed)

        self.prev_input = QLineEdit(voice_card)
        self.prev_input.setPlaceholderText("e.g. back, previous, return")
        self.prev_input.textChanged.connect(self._on_words_changed)

        self.first_input = QLineEdit(voice_card)
        self.first_input.setPlaceholderText("e.g. first, reset")
        self.first_input.textChanged.connect(self._on_words_changed)

        grid.addWidget(make_lbl("Next slide words"), 0, 0)
        grid.addWidget(self.next_input, 0, 1)
        grid.addWidget(make_lbl("Previous slide words"), 1, 0)
        grid.addWidget(self.prev_input, 1, 1)
        grid.addWidget(make_lbl("First slide words"), 2, 0)
        grid.addWidget(self.first_input, 2, 1)
        grid.setColumnStretch(1, 1)
        vl.addLayout(grid)

        # Match strictness (Vosk word-level confidence gate)
        conf_hdr = QHBoxLayout()
        conf_lbl = QLabel("Word match strictness", voice_card)
        conf_lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px; font-weight: 600; border: none; background: transparent;")
        self.trained_badge = QLabel("", voice_card)
        self.trained_badge.setStyleSheet(f"color: {SAGE}; font-size: 10px; font-weight: 700; border: none; background: transparent;")
        self.conf_val_lbl = QLabel(f"{int(round(DEFAULT_MIN_CONF * 100))}%", voice_card)
        self.conf_val_lbl.setStyleSheet(f"color: {ACCENT}; font-size: 11px; font-weight: 800; border: none; background: transparent;")
        conf_hdr.addWidget(conf_lbl)
        conf_hdr.addStretch()
        conf_hdr.addWidget(self.trained_badge)
        conf_hdr.addSpacing(8)
        conf_hdr.addWidget(self.conf_val_lbl)
        vl.addLayout(conf_hdr)

        self.conf_slider = QSlider(Qt.Orientation.Horizontal, voice_card)
        self.conf_slider.setRange(55, 95)
        self.conf_slider.setValue(int(round(self.config.voice_min_conf * 100)))
        self.conf_slider.valueChanged.connect(self._on_conf_changed)
        vl.addWidget(self.conf_slider)

        # Preset, Train, and Mic test buttons
        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        self.preset_rare_btn = QPushButton("Rare Words", voice_card)
        self.preset_rare_btn.clicked.connect(lambda: self._apply_preset("advance", "return", "reset"))
        self.train_btn = QPushButton("Train Voice", voice_card)
        self.train_btn.setStyleSheet(
            f"QPushButton {{ background-color: #291815; color: {ACCENT}; border: 1px solid {ACCENT}; border-radius: 7px; padding: 8px 12px; font-size: 12px; font-weight: 700; }}"
            f"QPushButton:hover {{ background-color: #381F1A; }}"
            f"QPushButton:disabled {{ background-color: #1F1F1F; color: #6E6E6E; border-color: #272727; }}"
        )
        self.train_btn.clicked.connect(self._start_voice_training)
        self.monitor_btn = QPushButton("Test Voice", voice_card)
        self.monitor_btn.setStyleSheet(
            "QPushButton { background-color: #FFFFFF; color: #000000; border: 1px solid #FFFFFF; border-radius: 7px; padding: 8px 12px; font-size: 12px; font-weight: 700; }"
            "QPushButton:hover { background-color: #E6E6E6; }"
            "QPushButton:disabled { background-color: #1F1F1F; color: #6E6E6E; border-color: #272727; }"
        )
        self.monitor_btn.clicked.connect(self._toggle_mic_monitor)
        action_row.addWidget(self.preset_rare_btn, 1)
        action_row.addWidget(self.train_btn, 1)
        action_row.addWidget(self.monitor_btn, 1)
        vl.addLayout(action_row)

        left_col.addWidget(voice_card, 1)

        # Card 3 (Right): Live Voice Stage
        stage_card = self._make_card(accent=True)
        sl = QVBoxLayout(stage_card)
        sl.setContentsMargins(22, 20, 22, 20)
        sl.setSpacing(12)

        stage_hdr = QHBoxLayout()
        stage_tag = QLabel("LIVE VOICE STAGE", stage_card)
        stage_tag.setObjectName("sectionTag")
        self.slide_counter_lbl = QLabel("No slideshow active", stage_card)
        self.slide_counter_lbl.setObjectName("slideCounter")
        stage_hdr.addWidget(stage_tag)
        stage_hdr.addStretch()
        stage_hdr.addWidget(self.slide_counter_lbl)
        sl.addLayout(stage_hdr)

        self.ring = ClapRingIndicator(stage_card)
        sl.addWidget(self.ring, 1, alignment=Qt.AlignmentFlag.AlignCenter)

        self.action_lbl = QLabel("Say your trigger word", stage_card)
        self.action_lbl.setObjectName("actionReadout")
        self.action_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sl.addWidget(self.action_lbl)

        self.heard_lbl = QLabel("100% offline • No internet required", stage_card)
        self.heard_lbl.setObjectName("secondary")
        self.heard_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.heard_lbl.setWordWrap(True)
        sl.addWidget(self.heard_lbl)

        cta_row = QHBoxLayout()
        cta_row.setSpacing(10)
        self.start_btn = QPushButton("Start Slideshow", stage_card)
        self.start_btn.setObjectName("primaryCta")
        self.start_btn.clicked.connect(self._start_session)
        self.stop_btn = QPushButton("Stop", stage_card)
        self.stop_btn.setObjectName("stopCta")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._stop_session)
        cta_row.addWidget(self.start_btn, 3)
        cta_row.addWidget(self.stop_btn, 1)
        sl.addLayout(cta_row)

        right_col.addWidget(stage_card, 1)

        # Card 4 (Right): Quick Test / Simulate Words
        guide_card = self._make_card()
        gl = QVBoxLayout(guide_card)
        gl.setContentsMargins(18, 14, 18, 14)
        gl.setSpacing(10)

        guide_tag = QLabel("QUICK TEST  •  SIMULATE COMMANDS", guide_card)
        guide_tag.setObjectName("sectionTag")
        gl.addWidget(guide_tag)

        sim_row = QHBoxLayout()
        sim_row.setSpacing(8)
        self.sim1_btn = QPushButton("Next Slide\n(\"next\")", guide_card)
        self.sim1_btn.setObjectName("simButton")
        self.sim1_btn.clicked.connect(lambda: self._execute_action("next", "simulated", simulated=True))
        self.sim2_btn = QPushButton("Previous Slide\n(\"back\")", guide_card)
        self.sim2_btn.setObjectName("simButton")
        self.sim2_btn.clicked.connect(lambda: self._execute_action("previous", "simulated", simulated=True))
        self.sim3_btn = QPushButton("First Slide\n(\"first\")", guide_card)
        self.sim3_btn.setObjectName("simButton")
        self.sim3_btn.clicked.connect(lambda: self._execute_action("first", "simulated", simulated=True))
        sim_row.addWidget(self.sim1_btn)
        sim_row.addWidget(self.sim2_btn)
        sim_row.addWidget(self.sim3_btn)
        gl.addLayout(sim_row)

        right_col.addWidget(guide_card)

        # ── Footer ──────────────────────────────────────────────────
        footer = QHBoxLayout()
        hint = QLabel("Tip: Say \"slide five\" to jump to any slide. Presentations open read-only.", self)
        hint.setObjectName("muted")
        self.qr_btn = QPushButton("Bluetooth Remote (QR)", self)
        self.qr_btn.setStyleSheet(
            f"QPushButton {{ background-color: #1F1F1F; color: {TEXT_PRIMARY}; border: 1px solid #313131;"
            f" border-radius: 6px; padding: 5px 11px; font-size: 11px; font-weight: 700; }}"
            f"QPushButton:hover {{ background-color: #272727; border-color: #FFFFFF; }}"
        )
        self.qr_btn.clicked.connect(self._open_qr_dialog)
        self.log_btn = QPushButton("Open Log File", self)
        self.log_btn.setObjectName("ghostButton")
        self.log_btn.clicked.connect(self._open_log_file)
        footer.addWidget(hint)
        footer.addStretch()
        footer.addWidget(self.qr_btn)
        footer.addSpacing(6)
        footer.addWidget(self.log_btn)
        outer.addLayout(footer)

    def _make_card(self, accent: bool = False) -> QFrame:
        card = QFrame(self)
        card.setObjectName("cardAccent" if accent else "card")
        return card

    def _show_banner(self, message: str, kind: str = "warn") -> None:
        name = {"warn": "bannerWarn", "error": "bannerError", "info": "bannerInfo"}.get(kind, "bannerWarn")
        self.banner.setObjectName(name)
        self.banner.style().unpolish(self.banner)
        self.banner.style().polish(self.banner)
        self.banner_label.setText(message)
        self.banner.show()

    def _apply_config_to_ui(self) -> None:
        self.next_input.blockSignals(True)
        self.prev_input.blockSignals(True)
        self.first_input.blockSignals(True)
        self.next_input.setText(self.config.next_words or DEFAULT_NEXT_WORDS)
        self.prev_input.setText(self.config.prev_words or DEFAULT_PREV_WORDS)
        self.first_input.setText(self.config.first_words or DEFAULT_FIRST_WORDS)
        self.next_input.blockSignals(False)
        self.prev_input.blockSignals(False)
        self.first_input.blockSignals(False)

        self._update_sim_button_labels()
        self._update_trained_badge()
        self.conf_slider.setValue(int(round(self.config.voice_min_conf * 100)))
        self.conf_val_lbl.setText(f"{int(round(self.config.voice_min_conf * 100))}%")
        self.pet_combo.setCurrentText(self.config.pet_name if self.config.pet_name in PET_CHOICES else "Fox")
        self.acc_combo.setCurrentText(self.config.pet_accessory if self.config.pet_accessory in ACCESSORY_CHOICES else "None")
        self.ptr_combo.setCurrentText(self.config.pointer_style if self.config.pointer_style in POINTER_STYLES else "Spotlight")
        self.pet_toggle.setChecked(bool(self.config.show_pet_hud))
        self.sim_toggle.setChecked(bool(self.config.simulation_mode))

        if self.config.last_file_path:
            p = Path(self.config.last_file_path)
            if p.exists() and p.suffix.lower() in SUPPORTED_EXTENSIONS:
                self.selected_file = p
                self.drop_zone.set_file(p)
                self.heard_lbl.setText(f"Loaded {p.name}. Ready to present!")

    def _update_sim_button_labels(self) -> None:
        n1 = (self.voice.next_words[0] if self.voice.next_words else "next")
        p1 = (self.voice.prev_words[0] if self.voice.prev_words else "back")
        f1 = (self.voice.first_words[0] if self.voice.first_words else "first")
        self.sim1_btn.setText(f"Next Slide\n(\"{n1}\")")
        self.sim2_btn.setText(f"Previous Slide\n(\"{p1}\")")
        self.sim3_btn.setText(f"First Slide\n(\"{f1}\")")

    def _on_pet_changed(self, name: str) -> None:
        self.config.pet_name = name
        self.pet_hud.set_pet(name)
        save_config(self.config)

    def _on_accessory_changed(self, acc: str) -> None:
        self.config.pet_accessory = acc
        self.pet_hud.set_accessory(acc)
        save_config(self.config)

    def _on_pointer_style_changed(self, style: str) -> None:
        self.config.pointer_style = style
        self.laser_overlay.set_style(style)
        save_config(self.config)

    def _on_laser_bg(self, x: float, y: float, active: bool) -> None:
        try:
            self._laser_queue.put_nowait((x, y, active))
        except queue.Full:
            try:
                self._laser_queue.get_nowait()
                self._laser_queue.put_nowait((x, y, active))
            except Exception:
                pass

    def _on_pet_toggled(self, checked: bool) -> None:
        self.config.show_pet_hud = checked
        save_config(self.config)
        if checked:
            self._position_pet_hud()
            self.pet_hud.show()
            self.pet_hud.trigger_react()
        else:
            self.pet_hud.hide()

    def _position_pet_hud(self) -> None:
        screen = self.screen()
        if screen is not None:
            geo = screen.availableGeometry()
            if self._blackout_active:
                self.pet_hud.move(
                    geo.center().x() - self.pet_hud.width() // 2,
                    geo.center().y() - self.pet_hud.height() // 2,
                )
            else:
                self.pet_hud.move(
                    geo.right() - self.pet_hud.width() - 24,
                    geo.bottom() - self.pet_hud.height() - 24,
                )

    def _glide_pet_center_or_corner(self) -> None:
        screen = self.screen()
        if screen is None or not self.pet_hud.isVisible():
            return
        geo = screen.availableGeometry()
        if self._blackout_active:
            target = geo.center()
            self.pet_hud.glide_to(
                target - self.pet_hud.rect().center()
            )
        else:
            from PySide6.QtCore import QPoint
            corner = QPoint(
                geo.right() - self.pet_hud.width() - 24,
                geo.bottom() - self.pet_hud.height() - 24,
            )
            self.pet_hud.glide_to(corner)

    def _remote_status_payload(self) -> dict:
        return {
            "current": self._current_slide,
            "total": self._total_slides,
            "deck": self.selected_file.name if self.selected_file else "",
        }

    def _open_qr_dialog(self) -> None:
        ok, url_or_err = self.remote_server.start()
        if not ok:
            QMessageBox.warning(self, APP_NAME, url_or_err or "Could not start Bluetooth server.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Bluetooth Remote — Direct Connect")
        dlg.setFixedSize(360, 440)
        dlg.setStyleSheet(build_stylesheet())
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(24, 18, 24, 18)
        lay.setSpacing(10)

        title = QLabel("Bluetooth & QR Remote", dlg)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(f"font-size: 17px; font-weight: 800; color: {TEXT_PRIMARY};")

        status_lbl = QLabel("", dlg)
        status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        qr_lbl = QLabel(dlg)
        qr_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        addr_lbl = QLabel("", dlg)
        addr_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        addr_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        addr_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {ACCENT};")

        tip_lbl = QLabel(
            "Connect directly via Bluetooth OR Scan QR Code (no password required).",
            dlg,
        )
        tip_lbl.setWordWrap(True)
        tip_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tip_lbl.setStyleSheet(f"font-size: 10px; color: {TEXT_MUTED};")

        def refresh_ui():
            if self.remote_server.is_connected:
                status_lbl.setText(f"● CONNECTED: {self.remote_server.connected_device}")
                status_lbl.setStyleSheet(f"font-size: 11px; font-weight: 800; color: {SAGE};")
            else:
                status_lbl.setText("● Waiting for Bluetooth or QR connection")
                status_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {AMBER};")
            qr_lbl.setPixmap(make_qr_pixmap(self.remote_server.qr_payload, size=205))
            addr_lbl.setText(f"BT {self.remote_server.mac}  •  Ch {self.remote_server.channel}")

        def revoke_and_rotate():
            self.remote_server.rotate_credentials()
            refresh_ui()

        refresh_ui()
        poll_timer = QTimer(dlg)
        poll_timer.setInterval(700)
        poll_timer.timeout.connect(refresh_ui)
        poll_timer.start()

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        revoke_btn = QPushButton("Disconnect / New QR", dlg)
        revoke_btn.setStyleSheet(
            f"QPushButton {{ background-color: #291815; color: {ACCENT}; border: 1px solid {ACCENT};"
            " border-radius: 7px; padding: 8px 12px; font-size: 12px; font-weight: 700; }}"
            "QPushButton:hover { background-color: #381F1A; }"
        )
        revoke_btn.clicked.connect(revoke_and_rotate)
        close_btn = QPushButton("Done", dlg)
        close_btn.clicked.connect(dlg.accept)
        btn_row.addWidget(revoke_btn, 1)
        btn_row.addWidget(close_btn, 1)

        lay.addWidget(title)
        lay.addWidget(status_lbl)
        lay.addWidget(qr_lbl, 1)
        lay.addWidget(addr_lbl)
        lay.addWidget(tip_lbl)
        lay.addLayout(btn_row)
        dlg.exec()
        poll_timer.stop()

    def _update_trained_badge(self) -> None:
        if self.config.voice_trained and self.config.voice_train_count > 0:
            self.trained_badge.setText(f"● TRAINED ({self.config.voice_train_count}x)")
        else:
            self.trained_badge.setText("")

    def _on_conf_changed(self, raw: int) -> None:
        val = raw / 100.0
        self.config.voice_min_conf = val
        self.voice.set_min_confidence(val)
        self.conf_val_lbl.setText(f"{raw}%")
        save_config(self.config)

    def _start_voice_training(self) -> None:
        if self.config.simulation_mode:
            QMessageBox.information(self, APP_NAME, "Disable Simulation mode to train your voice.")
            return
        if self.voice.is_training:
            self.voice.cancel_training()
            self.train_btn.setText("Train Voice")
            self.status_pill.set_state("LISTENING" if self.session_active else "READY", SAGE)
            self.heard_lbl.setText("Voice training cancelled.")
            return
        if not self.voice.is_running:
            dev_idx = self._current_device_index()
            self.voice.set_words(self.next_input.text(), self.prev_input.text(), self.first_input.text())
            ok, err = self.voice.start(dev_idx)
            if not ok:
                self._show_banner(err or "Could not start voice engine for training.", kind="error")
                return
            self.mic_monitor_active = True
            self.monitor_btn.setText("Stop Test")
            self.waveform.set_active(True)
        self._train_done = 0
        self._train_target = TRAIN_VOICE_SAMPLES
        self.train_btn.setText("Cancel Train")
        self.status_pill.set_state("TRAINING", AMBER)
        sample_word = self.voice.next_words[0] if self.voice.next_words else "next"
        self._show_banner(
            f"Say \"{sample_word}\" clearly {TRAIN_VOICE_SAMPLES} times (pause 1 second between each).",
            kind="info",
        )
        self.heard_lbl.setText(f"Say \"{sample_word}\" — 0 of {TRAIN_VOICE_SAMPLES} captured…")
        self.voice.start_training(TRAIN_VOICE_SAMPLES)

    def _apply_preset(self, nxt: str, prv: str, fst: str) -> None:
        self.next_input.setText(nxt)
        self.prev_input.setText(prv)
        self.first_input.setText(fst)
        self._show_banner(f"Preset applied: Next=\"{nxt}\"  •  Back=\"{prv}\"  •  First=\"{fst}\"", kind="info")

    def _on_words_changed(self) -> None:
        nxt = self.next_input.text().strip()
        prv = self.prev_input.text().strip()
        fst = self.first_input.text().strip()
        self.config.next_words = nxt
        self.config.prev_words = prv
        self.config.first_words = fst
        self.voice.set_words(nxt, prv, fst)
        self._update_sim_button_labels()
        save_config(self.config)

    def _check_environment_banners(self) -> None:
        ok, verr = is_vosk_available()
        if not ok and not self.config.simulation_mode:
            self._show_banner(verr or "Offline voice model missing.", kind="error")
        elif os.name == "nt" and detect_powerpoint_path() is None:
            self._show_banner(
                "Microsoft PowerPoint desktop was not detected. You can still test voice words "
                "and Simulation mode, or install PowerPoint desktop to control real slideshows.",
                kind="warn",
            )
        elif not self.devices and not self.config.simulation_mode:
            self._show_banner(
                "No microphone input device detected. Connect a microphone or enable Simulation mode.",
                kind="warn",
            )

    # ── File Import ─────────────────────────────────────────────────
    def _choose_file(self) -> None:
        start_dir = str(self.selected_file.parent) if self.selected_file else str(Path.home())
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import PowerPoint Presentation",
            start_dir,
            SUPPORTED_FILTER,
        )
        if path:
            self._import_file_path(path)

    def _import_file_path(self, raw_path: str) -> None:
        p = Path(raw_path)
        if not p.exists():
            self._show_banner(f"File not found: {p.name}", kind="error")
            return
        if p.suffix.lower() not in SUPPORTED_EXTENSIONS:
            self._show_banner(
                f"Unsupported file type '{p.suffix}'. Choose .pptx, .ppt, .pptm, .ppsx, or .ppsm.",
                kind="error",
            )
            return
        self.selected_file = p
        self.config.last_file_path = str(p)
        save_config(self.config)
        self.drop_zone.set_file(p)
        self.heard_lbl.setText(f"Imported '{p.name}'. Click Start Slideshow when ready.")
        self.action_lbl.setText("Deck Ready")

    def _clear_file(self) -> None:
        if self.session_active:
            self._stop_session()
        self.selected_file = None
        self.config.last_file_path = ""
        save_config(self.config)
        self.drop_zone.set_file(None)
        self.slide_counter_lbl.setText("No slideshow active")
        self.heard_lbl.setText("Import a PowerPoint file to begin.")

    def _open_file_location(self) -> None:
        if not self.selected_file or not self.selected_file.exists():
            QMessageBox.information(self, APP_NAME, "Import a PowerPoint presentation first.")
            return
        try:
            os.startfile(str(self.selected_file.parent))
        except Exception as exc:
            QMessageBox.warning(self, APP_NAME, f"Could not open folder: {exc}")

    def _open_log_file(self) -> None:
        log_path = get_log_file()
        try:
            if log_path.exists():
                os.startfile(str(log_path))
            else:
                QMessageBox.information(self, APP_NAME, f"Log file location:\n{log_path}")
        except Exception as exc:
            QMessageBox.warning(self, APP_NAME, f"Could not open log file: {exc}")

    # ── Audio & Devices ─────────────────────────────────────────────
    def _refresh_devices(self) -> None:
        devices, err = list_input_devices()
        self.devices = devices
        self.mic_combo.blockSignals(True)
        self.mic_combo.clear()
        if devices:
            selected_idx = 0
            for i, dev in enumerate(devices):
                self.mic_combo.addItem(dev.label, dev.index)
                if self.config.selected_mic_name and dev.name == self.config.selected_mic_name:
                    selected_idx = i
            self.mic_combo.setCurrentIndex(selected_idx)
            self.mic_combo.setEnabled(True)
        else:
            self.mic_combo.addItem("No microphone available", -1)
            self.mic_combo.setEnabled(False)
            if err:
                self._show_banner(err, kind="warn")
        self.mic_combo.blockSignals(False)

    def _current_device_index(self) -> int | None:
        data = self.mic_combo.currentData()
        if data is None or int(data) < 0:
            return None
        return int(data)

    def _on_mic_changed(self, idx: int) -> None:
        if 0 <= idx < len(self.devices):
            self.config.selected_mic_name = self.devices[idx].name
            save_config(self.config)

    def _on_sim_mode_toggled(self, checked: bool) -> None:
        self.config.simulation_mode = checked
        save_config(self.config)
        if checked and self.mic_monitor_active:
            self._stop_mic_monitor()
        self.start_btn.setText("Start (Sim — No Mic)" if checked else "Start Slideshow")
        self.heard_lbl.setText(
            "Simulation mode ON (mic disabled). Use the test buttons below."
            if checked else
            "Offline voice mode enabled. Say your trigger word to navigate!"
        )

    def _toggle_mic_monitor(self) -> None:
        if self.session_active:
            return
        if self.mic_monitor_active:
            self._stop_mic_monitor()
        else:
            dev_idx = self._current_device_index()
            if dev_idx is None and not self.devices:
                self._show_banner("No microphone found. Connect one or enable Simulation mode.", kind="error")
                return
            self.voice.set_words(self.next_input.text(), self.prev_input.text(), self.first_input.text())
            ok, err = self.voice.start(dev_idx)
            if not ok:
                self._show_banner(err or "Could not start offline voice engine.", kind="error")
                return
            self.mic_monitor_active = True
            self.monitor_btn.setText("Stop Test")
            self.waveform.set_active(True)
            self.status_pill.set_state("TESTING VOICE", CYAN)
            self.heard_lbl.setText("Say one of your trigger words to test detection!")

    def _stop_mic_monitor(self) -> None:
        self.mic_monitor_active = False
        self.monitor_btn.setText("Test Voice")
        if not self.session_active:
            self.voice.stop()
            self.waveform.set_active(False)
            self.status_pill.set_state("READY", SAGE)

    # ── Slideshow Session Lifecycle ─────────────────────────────────
    def _start_session(self) -> None:
        if self.session_active:
            return
        if not self.selected_file and not self.config.simulation_mode:
            QMessageBox.warning(self, APP_NAME, "Import a PowerPoint presentation first.")
            return

        if self.mic_monitor_active:
            self._stop_mic_monitor()

        if self.selected_file and self.selected_file.exists():
            self.status_pill.set_state("LAUNCHING", AMBER)
            self.heard_lbl.setText(f"Opening {self.selected_file.name} in PowerPoint…")
            self.start_btn.setEnabled(False)
            status, err = self.ppt.open_and_start(self.selected_file)
            if err:
                self.start_btn.setEnabled(True)
                self.status_pill.set_state("ERROR", CORAL)
                self._show_banner(err, kind="error")
                self.heard_lbl.setText("Could not launch PowerPoint slideshow.")
                return
            if status:
                self._update_slide_ui(status)
        elif self.config.simulation_mode:
            self._sim_slide_num = 1
            self.slide_counter_lbl.setText(f"Simulated Slide {self._sim_slide_num} of {self._sim_slide_total}")

        if not self.config.simulation_mode:
            self.voice.set_words(self.next_input.text(), self.prev_input.text(), self.first_input.text())
            ok, err = self.voice.start(self._current_device_index())
            if not ok:
                self.ppt.stop()
                self.start_btn.setEnabled(True)
                self.status_pill.set_state("ERROR", CORAL)
                self._show_banner(err or "Could not start voice engine.", kind="error")
                self.heard_lbl.setText("Voice engine failed to start.")
                return
            self.waveform.set_active(True)

        self.session_active = True
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.monitor_btn.setEnabled(False)
        if self.config.show_pet_hud:
            self._position_pet_hud()
            self.pet_hud.show()
            self.pet_hud.trigger_react()
        self.status_pill.set_state("SIMULATING" if self.config.simulation_mode else "LISTENING", SAGE)
        self.action_lbl.setText("Listening" if not self.config.simulation_mode else "Simulation Active")
        if self.config.simulation_mode:
            self.heard_lbl.setText("Click the simulate buttons below to control slides.")
        else:
            nxt_txt = ", ".join(self.voice.next_words[:2]) or "next"
            prv_txt = ", ".join(self.voice.prev_words[:2]) or "back"
            self.heard_lbl.setText(f"Say \"{nxt_txt}\" (next) or \"{prv_txt}\" (back)")

    def _stop_session(self) -> None:
        self.session_active = False
        self.voice.stop()
        self.ppt.stop()
        self.waveform.set_active(False)
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.monitor_btn.setEnabled(True)
        self.status_pill.set_state("READY", SAGE)
        self.action_lbl.setText("Paused")
        self.slide_counter_lbl.setText("No slideshow active")
        self.heard_lbl.setText("Slideshow stopped safely. Ready to start again.")

    # ── Command Execution ───────────────────────────────────────────
    def _execute_action(self, action: str, word: str, simulated: bool = False, slide_number: int | None = None) -> None:
        if action == "blackout":
            self._blackout_active = not self._blackout_active
            if self.config.show_pet_hud and not self.pet_hud.isVisible():
                self._position_pet_hud()
                self.pet_hud.show()
            self._glide_pet_center_or_corner()
        elif self._blackout_active:
            self._blackout_active = False
            self._glide_pet_center_or_corner()

        self.ring.trigger_pulse()
        self.pet_hud.trigger_react(action)
        self.waveform.push_sample(0.84, is_clap=True)
        label = {
            "next": "Next slide",
            "previous": "Previous slide",
            "first": "First slide",
            "goto": f"Slide {slide_number}",
            "blackout": "Black screen",
        }.get(action, action)
        self._last_word_text = word.upper()
        self._last_word_time = time.monotonic()
        self.action_lbl.setText(f"\"{word}\" → {label}")

        prefix = "[Simulated] " if simulated else ""
        if self.ppt.is_active:
            logger.info("Executing PowerPoint command: word='%s' action=%s slide=%s (simulated=%s)", word, action, slide_number, simulated)
            status, err = self.ppt.navigate(action, slide_number=slide_number)
            if err:
                logger.warning("PowerPoint navigate error: %s", err)
                self._show_banner(err, kind="warn")
                self.heard_lbl.setText(err)
            elif status:
                logger.info("PowerPoint moved to Slide %d of %d", status.current_slide, status.total_slides)
                self._update_slide_ui(status)
                self.heard_lbl.setText(f"{prefix}Heard \"{word}\" — moved to Slide {status.current_slide} of {status.total_slides}.")
        elif self.session_active or simulated:
            if action == "next":
                self._sim_slide_num = min(self._sim_slide_total, self._sim_slide_num + 1)
            elif action == "previous":
                self._sim_slide_num = max(1, self._sim_slide_num - 1)
            elif action == "first":
                self._sim_slide_num = 1
            elif action == "goto" and slide_number:
                self._sim_slide_num = max(1, min(self._sim_slide_total, slide_number))
            self._current_slide = self._sim_slide_num
            self._total_slides = self._sim_slide_total
            self.slide_counter_lbl.setText(f"Preview Slide {self._sim_slide_num} of {self._sim_slide_total}")
            self.heard_lbl.setText(f"{prefix}Matched \"{word}\" → {label}")

    def _on_ppt_status_bg(self, status: SlideStatus) -> None:
        self._ppt_status_queue.put(status)

    def _update_slide_ui(self, status: SlideStatus) -> None:
        if status.active and status.total_slides > 0:
            self._current_slide = status.current_slide
            self._total_slides = status.total_slides
            self.slide_counter_lbl.setText(f"Slide {status.current_slide} of {status.total_slides}")
        elif not status.active:
            self._current_slide = 0
            self._total_slides = 0
            self.slide_counter_lbl.setText("No slideshow active")

    # ── 30 FPS Main Thread Event Loop ───────────────────────────────
    def _tick(self) -> None:
        now = time.monotonic()

        # Drain audio waveform level
        latest_peak = None
        while True:
            try:
                latest_peak = self.voice.level_queue.get_nowait()
            except queue.Empty:
                break
        if latest_peak is not None:
            self.waveform.push_sample(latest_peak, is_clap=False)
        else:
            self.waveform.decay()

        # Drain voice training progress
        while True:
            try:
                done_n, total_n, w, c = self.voice.train_progress_queue.get_nowait()
                self._train_done = done_n
                self._train_target = total_n
                if done_n > 0:
                    self.ring.trigger_pulse()
                    self.waveform.push_sample(0.85, is_clap=True)
                    self.heard_lbl.setText(
                        f"Captured {done_n}/{total_n} (\"{w}\", {int(c * 100)}% confidence)"
                    )
            except queue.Empty:
                break

        # Drain voice training completion
        try:
            gate, count = self.voice.train_done_queue.get_nowait()
            self.config.voice_min_conf = gate
            self.config.voice_trained = True
            self.config.voice_train_count = count
            save_config(self.config)
            self.conf_slider.blockSignals(True)
            self.conf_slider.setValue(int(round(gate * 100)))
            self.conf_slider.blockSignals(False)
            self.conf_val_lbl.setText(f"{int(round(gate * 100))}%")
            self._update_trained_badge()
            self.train_btn.setText("Retrain Voice")
            self._show_banner(
                f"Voice trained! Strictness auto-tuned to {int(round(gate * 100))}% from {count} real samples.",
                kind="info",
            )
            self.heard_lbl.setText(f"Trained! Other words below {int(round(gate * 100))}% will be ignored.")
            self.action_lbl.setText("Voice Trained")
            self.status_pill.set_state("LISTENING" if self.session_active else "READY", SAGE)
        except queue.Empty:
            pass

        # Drain matched voice commands
        while True:
            try:
                ev: VoiceCommandEvent = self.voice.command_queue.get_nowait()
                if self.session_active or self.mic_monitor_active:
                    self._execute_action(ev.action, ev.word, simulated=False, slide_number=ev.slide_number)
            except queue.Empty:
                break

        # Drain phone Bluetooth remote commands
        while True:
            try:
                ract = self._remote_cmd_queue.get_nowait()
                if ract.startswith("ptr:"):
                    style_name = ract.split(":", 1)[1]
                    if style_name in POINTER_STYLES:
                        self.ptr_combo.setCurrentText(style_name)
                else:
                    self._execute_action(ract, "phone", simulated=False)
            except queue.Empty:
                break

        # Drain phone touchpad laser pointer coordinates
        latest_laser = None
        while True:
            try:
                latest_laser = self._laser_queue.get_nowait()
            except queue.Empty:
                break
        if latest_laser is not None:
            lx, ly, lactive = latest_laser
            self.laser_overlay.set_position(lx, ly, lactive)

        # Drain live transcript hints (non-command or rejected low-conf)
        latest_txt = None
        while True:
            try:
                latest_txt = self.voice.transcript_queue.get_nowait()
            except queue.Empty:
                break
        if latest_txt and not self.voice.is_training and (now - self._last_word_time) > 1.2 and (self.session_active or self.mic_monitor_active):
            self.heard_lbl.setText(latest_txt)

        # Drain background PowerPoint status updates
        while True:
            try:
                st = self._ppt_status_queue.get_nowait()
                self._update_slide_ui(st)
            except queue.Empty:
                break

        if self.session_active and self.ppt.is_active and (now - self._last_slide_poll) >= 1.2:
            self._last_slide_poll = now
            st = self.ppt.query_status()
            if st.active:
                self._update_slide_ui(st)

        # Update hero dial gauge
        recent_hit = (now - self._last_word_time) < 1.1 and bool(self._last_word_text)
        if self.voice.is_training:
            center = f"{self._train_done}/{self._train_target}"
            sub = "Say your trigger word"
            pending = self._train_done
            progress = self._train_done / max(1, self._train_target)
        elif recent_hit:
            center = self._last_word_text[:10]
            sub = "Command triggered!"
            pending = 3
            progress = max(0.0, 1.0 - (now - self._last_word_time) / 1.1)
        elif self.session_active:
            center = "SIM" if self.config.simulation_mode else "LIVE"
            sub = "Use buttons below" if self.config.simulation_mode else "Listening for words…"
            pending = 0
            progress = 0.0
        elif self.mic_monitor_active:
            center = "VOICE"
            sub = "Speak a trigger word"
            pending = 0
            progress = 0.0
        else:
            center = "READY"
            sub = "Click Start to listen"
            pending = 0
            progress = 0.0

        self.ring.set_state(
            active=self.session_active or self.mic_monitor_active,
            pending_count=pending,
            progress=progress,
            center_text=center,
            sub_text=sub,
        )

        # Keep floating presenter pet HUD updated
        if self.pet_hud.isVisible():
            s_txt = f"{self._current_slide:02d} / {self._total_slides:02d}" if self._total_slides > 0 else "READY"
            sub_txt = f"\"{self._last_word_text.lower()}\"" if recent_hit else ("Listening" if self.session_active else "Standby")
            self.pet_hud.set_status(s_txt, sub_txt, listening=self.session_active or self.mic_monitor_active)

    def closeEvent(self, event):
        try:
            self._timer.stop()
            self.pet_hud.close()
            self.laser_overlay.close()
            self.remote_server.stop()
            self.voice.stop()
            self.ppt.shutdown()
            save_config(self.config)
        finally:
            super().closeEvent(event)
