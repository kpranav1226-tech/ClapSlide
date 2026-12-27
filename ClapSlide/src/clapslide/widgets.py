"""Custom Braun-inspired tactile QPainter widgets for ClapSlide."""
from __future__ import annotations

import math
import time
from collections import deque
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QDragEnterEvent,
    QDropEvent,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .constants import SUPPORTED_EXTENSIONS
from .theme import (
    ACCENT,
    BG_ELEVATED,
    BG_INPUT,
    BORDER_STRONG,
    BORDER_SUBTLE,
    OCHRE,
    SAGE,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
)


class StatusPill(QFrame):
    """Architectural status indicator with a solid hardware LED dot."""

    def __init__(self, text: str = "READY", parent: QWidget | None = None):
        super().__init__(parent)
        self._color = QColor(SAGE)
        self.setFixedHeight(26)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 11, 0)
        layout.setSpacing(7)

        self._dot = QWidget(self)
        self._dot.setFixedSize(9, 9)
        self._label = QLabel(text, self)
        self._label.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        layout.addWidget(self._dot)
        layout.addWidget(self._label)
        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(45)
        self._pulse_timer.timeout.connect(self.update)
        self._pulse_timer.start()
        self.set_state(text, SAGE)

    def set_state(self, text: str, hex_color: str) -> None:
        self._color = QColor(hex_color)
        self._label.setText(text.upper())
        self.setStyleSheet(
            f"StatusPill {{ background-color: #1F1F1F; border: 1px solid {BORDER_STRONG}; border-radius: 6px; }}"
        )
        self._label.setStyleSheet(
            f"color: {TEXT_PRIMARY}; font-size: 10px; font-weight: 700; letter-spacing: 0.9px; border: none; background: transparent;"
        )
        self._dot.update()
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        dot_center = self._dot.geometry().center()
        pulse = 0.5 + 0.5 * math.sin(time.monotonic() * 4.5)
        halo_col = QColor(self._color)
        halo_col.setAlpha(int(45 + 95 * pulse))
        p.setBrush(halo_col)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(dot_center.x() + 0.5, dot_center.y() + 0.5), 4.5 + pulse * 2.5, 4.5 + pulse * 2.5)
        p.setBrush(self._color)
        p.drawEllipse(QPointF(dot_center.x() + 0.5, dot_center.y() + 0.5), 3.4, 3.4)


class LiveWaveformMeter(QWidget):
    """Minimal analog-style VU ribbon with espresso ink bars and vermilion peak flash."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumHeight(76)
        self.setMaximumHeight(76)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._history: deque[float] = deque([0.0] * 56, maxlen=56)
        self._threshold: float = 0.18
        self._effective_threshold: float = 0.18
        self._flash: float = 0.0
        self._active: bool = False
        self._calibrating: bool = False

    def sizeHint(self) -> QSize:
        return QSize(360, 76)

    def minimumSizeHint(self) -> QSize:
        return QSize(220, 76)

    def set_active(self, active: bool) -> None:
        self._active = active
        if not active:
            self._calibrating = False
        self.update()

    def set_calibrating(self, calibrating: bool) -> None:
        self._calibrating = calibrating
        self.update()

    def set_threshold(self, value: float, effective: float | None = None) -> None:
        self._threshold = max(0.04, min(0.95, value))
        self._effective_threshold = (
            max(0.04, min(0.95, effective)) if effective is not None else self._threshold
        )
        self.update()

    def push_sample(self, peak: float, is_clap: bool = False) -> None:
        self._history.append(max(0.0, min(1.0, peak)))
        if is_clap:
            self._flash = 1.0
        else:
            self._flash = max(0.0, self._flash - 0.14)
        self.update()

    def decay(self) -> None:
        last = self._history[-1] if self._history else 0.0
        self._history.append(last * 0.72)
        self._flash = max(0.0, self._flash - 0.10)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setClipRect(self.rect())
        rect = self.rect().adjusted(1, 1, -1, -1)

        bg_path = QPainterPath()
        bg_path.addRoundedRect(QRectF(rect), 7, 7)
        p.fillPath(bg_path, QColor(BG_INPUT))

        border_col = QColor(ACCENT) if self._flash > 0.25 else QColor(BORDER_STRONG)
        p.setPen(QPen(border_col, 1.1))
        p.drawPath(bg_path)

        inner = rect.adjusted(10, 9, -10, -9)
        if inner.width() <= 10 or inner.height() <= 10:
            return

        mid_y = inner.center().y()
        p.setPen(QPen(QColor("#272727"), 1))
        p.drawLine(inner.left(), mid_y, inner.right(), mid_y)

        # Symmetrical analog VU bars
        n = len(self._history)
        slot_w = inner.width() / max(1, n)
        bar_w = max(2.0, slot_w * 0.50)
        max_half_h = inner.height() * 0.44

        for i, val in enumerate(self._history):
            x = inner.left() + i * slot_w + (slot_w - bar_w) / 2.0
            amp = max(0.035, val)
            h = max(2.5, amp * max_half_h * 2.0)
            y = mid_y - h / 2.0

            if val >= self._effective_threshold and self._active:
                color = QColor(ACCENT)
            elif self._active:
                color = QColor(TEXT_PRIMARY)
            else:
                color = QColor("#3A3A3A")

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(color)
            p.drawRoundedRect(QRectF(x, y, bar_w, h), 1.5, 1.5)

        # Minimal label top-right
        tag = "TRIGGERED" if self._flash > 0.3 else ("MIC LIVE" if self._active else "STANDBY")
        p.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        p.setPen(QColor(ACCENT if self._flash > 0.3 else (SAGE if self._active else TEXT_MUTED)))
        p.drawText(
            inner.adjusted(0, -3, 0, 0),
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight,
            tag,
        )


class ClapRingIndicator(QWidget):
    """Braun-inspired matte dial gauge with precision tick marks and vermilion arc."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumSize(244, 244)
        self._pending_count: int = 0
        self._progress: float = 0.0
        self._active: bool = False
        self._pulse: float = 0.0
        self._center_text: str = "READY"
        self._sub_text: str = "Click Start to listen"
        self._sweep_timer = QTimer(self)
        self._sweep_timer.setInterval(33)
        self._sweep_timer.timeout.connect(self._on_tick)
        self._sweep_timer.start()

    def _on_tick(self) -> None:
        if self._active or self._pulse > 0.01:
            self._pulse = max(0.0, self._pulse - 0.03)
            self.update()

    def set_state(
        self,
        *,
        active: bool,
        pending_count: int,
        progress: float,
        center_text: str,
        sub_text: str,
        pulse: float = 0.0,
    ) -> None:
        self._active = active
        self._pending_count = pending_count
        self._progress = max(0.0, min(1.0, progress))
        self._center_text = center_text
        self._sub_text = sub_text
        if pulse > self._pulse:
            self._pulse = pulse
        else:
            self._pulse = max(0.0, self._pulse - 0.08)
        self.update()

    def trigger_pulse(self) -> None:
        self._pulse = 1.0
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        side = min(w, h)
        cx, cy = w / 2.0, h / 2.0
        outer_r = side * 0.43

        # Outer precision dial plate
        dial_rect = QRectF(cx - outer_r, cy - outer_r, outer_r * 2, outer_r * 2)
        p.setBrush(QColor("#181818"))
        p.setPen(QPen(QColor(BORDER_STRONG), 1.5))
        p.drawEllipse(dial_rect)

        # 24 subtle clockwork tick marks around rim
        for i in range(24):
            angle = math.radians(i * 15.0)
            is_major = (i % 6 == 0)
            r1 = outer_r - (12.0 if is_major else 8.0)
            r2 = outer_r - 3.0
            p.setPen(QPen(QColor("#8A8A8A" if is_major else "#333333"), 1.6 if is_major else 1.0))
            p.drawLine(
                QPointF(cx + r1 * math.cos(angle), cy + r1 * math.sin(angle)),
                QPointF(cx + r2 * math.cos(angle), cy + r2 * math.sin(angle)),
            )

        # Active vermilion progress arc or live rotating scanner sweep
        arc_r = outer_r - 16.0
        arc_rect = QRectF(cx - arc_r, cy - arc_r, arc_r * 2, arc_r * 2)
        if self._pending_count > 0 or self._pulse > 0.15:
            arc_pen = QPen(QColor(ACCENT), 6)
            arc_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            p.setPen(arc_pen)
            span = int(-max(0.18, self._progress) * 360 * 16)
            p.drawArc(arc_rect, 90 * 16, span)
        elif self._active:
            p.setPen(QPen(QColor("#272727"), 2.5))
            p.drawEllipse(arc_rect)
            sweep_start = int((-time.monotonic() * 140.0 % 360.0) * 16)
            sweep_pen = QPen(QColor(SAGE), 4.0)
            sweep_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(sweep_pen)
            p.drawArc(arc_rect, sweep_start, 75 * 16)

        # Crisp dark inner face
        inner_r = outer_r * 0.72
        p.setBrush(QColor("#111111"))
        p.setPen(QPen(QColor(BORDER_SUBTLE), 1.2))
        p.drawEllipse(QPointF(cx, cy), inner_r, inner_r)

        # Center bold readout
        font_sz = 22 if len(self._center_text) <= 6 else 15
        p.setFont(QFont("Segoe UI", font_sz, QFont.Weight.Black))
        text_col = QColor(ACCENT if (self._pending_count > 0 or self._pulse > 0.25) else TEXT_PRIMARY)
        p.setPen(text_col)
        p.drawText(
            QRectF(cx - inner_r + 10, cy - 28, (inner_r - 10) * 2, 34),
            Qt.AlignmentFlag.AlignCenter,
            self._center_text,
        )

        # Sub-caption
        p.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
        p.setPen(QColor(TEXT_SECONDARY))
        p.drawText(
            QRectF(cx - inner_r + 14, cy + 8, (inner_r - 14) * 2, 22),
            Qt.AlignmentFlag.AlignCenter,
            self._sub_text,
        )

        # 3 minimalist status pips at bottom of dial face
        dot_y = cy + inner_r * 0.54
        spacing = 17.0
        for i in range(3):
            dx = cx + (i - 1) * spacing
            lit = i < min(self._pending_count, 3)
            p.setBrush(QColor(ACCENT if lit else "#2E2E2E"))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(dx, dot_y), 3.6, 3.6)


class DropZoneCard(QFrame):
    """Minimal warm-paper drag-and-drop presentation deck selector."""

    file_dropped = Signal(str)
    browse_clicked = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self._dragging = False
        self._has_file = False
        self._apply_style()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 15, 16, 15)
        layout.setSpacing(5)

        self.badge = QLabel("DROP DECK HERE  •  PPTX / PPT / PPTM / PPSX / PPSM", self)
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setStyleSheet(
            f"color: {TEXT_MUTED}; font-size: 9px; font-weight: 700; letter-spacing: 0.9px; border: none; background: transparent;"
        )

        self.filename_label = QLabel("Drag a PowerPoint file here", self)
        self.filename_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.filename_label.setWordWrap(True)
        self.filename_label.setStyleSheet(
            f"color: {TEXT_PRIMARY}; font-size: 14px; font-weight: 700; border: none; background: transparent;"
        )

        self.path_label = QLabel("or click Browse to pick from your PC", self)
        self.path_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.path_label.setStyleSheet(
            f"color: {TEXT_SECONDARY}; font-size: 11px; border: none; background: transparent;"
        )

        layout.addWidget(self.badge)
        layout.addWidget(self.filename_label)
        layout.addWidget(self.path_label)

    def set_file(self, path: Path | None) -> None:
        if path is None:
            self._has_file = False
            self.badge.setText("DROP DECK HERE  •  PPTX / PPT / PPTM / PPSX / PPSM")
            self.badge.setStyleSheet(
                f"color: {TEXT_MUTED}; font-size: 9px; font-weight: 700; letter-spacing: 0.9px; border: none; background: transparent;"
            )
            self.filename_label.setText("Drag a PowerPoint file here")
            self.path_label.setText("or click Browse to pick from your PC")
        else:
            self._has_file = True
            ext = path.suffix.upper().lstrip(".") or "DECK"
            self.badge.setText(f"●  {ext} LOADED  •  READ-ONLY SAFE")
            self.badge.setStyleSheet(
                f"color: {SAGE}; font-size: 9px; font-weight: 700; letter-spacing: 0.9px; border: none; background: transparent;"
            )
            self.filename_label.setText(path.name)
            parent_str = str(path.parent)
            if len(parent_str) > 54:
                parent_str = "…" + parent_str[-52:]
            self.path_label.setText(parent_str)
        self._apply_style()

    def _apply_style(self) -> None:
        if self._dragging:
            bg, bd, style = "#291815", ACCENT, "solid"
        elif self._has_file:
            bg, bd, style = "#132219", SAGE, "solid"
        else:
            bg, bd, style = BG_INPUT, BORDER_STRONG, "dashed"
        self.setStyleSheet(
            f"DropZoneCard {{ background-color: {bg}; border: 1.5px {style} {bd}; border-radius: 8px; }}"
        )

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.browse_clicked.emit()
        super().mousePressEvent(event)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls and Path(urls[0].toLocalFile()).suffix.lower() in SUPPORTED_EXTENSIONS:
                self._dragging = True
                self._apply_style()
                event.acceptProposedAction()
                return
        event.ignore()

    def dragLeaveEvent(self, event):
        self._dragging = False
        self._apply_style()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent):
        self._dragging = False
        self._apply_style()
        urls = event.mimeData().urls()
        if urls:
            local = urls[0].toLocalFile()
            if local:
                self.file_dropped.emit(local)
                event.acceptProposedAction()
                return
        event.ignore()
