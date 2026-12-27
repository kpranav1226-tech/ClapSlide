"""Unique multi-style 60fps presenter pointer overlay (Spotlight, Comet, Target)."""
from __future__ import annotations

import math
import time
from collections import deque

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QApplication, QWidget

POINTER_STYLES = ["Spotlight", "Comet", "Target", "Ring", "Arrow"]


class LaserPointerOverlay(QWidget):
    """
    Transparent, mouse-click-through overlay supporting 3 signature presenter pointers:
      - Spotlight: dims the slide around a crisp illuminated beam circle
      - Comet: glowing vermilion & gold fading particle ribbon
      - Target: Braun precision technical crosshair reticle
    """

    def __init__(self, style: str = "Spotlight", parent: QWidget | None = None):
        super().__init__(
            parent,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        self._style = style if style in POINTER_STYLES else "Spotlight"
        self._tx = 0.5
        self._ty = 0.5
        self._cx = 0.5
        self._cy = 0.5
        self._visible = False
        self._last_update = 0.0
        self._trail: deque[tuple[float, float, float]] = deque(maxlen=18)

        self._render_timer = QTimer(self)
        self._render_timer.setInterval(16)  # 60 FPS
        self._render_timer.timeout.connect(self._tick)
        self._render_timer.start()

    def set_style(self, style: str) -> None:
        if style in POINTER_STYLES:
            self._style = style
            self._trail.clear()
            self.update()

    def set_position(self, nx: float, ny: float, active: bool) -> None:
        nx = max(0.0, min(1.0, float(nx)))
        ny = max(0.0, min(1.0, float(ny)))
        now = time.monotonic()
        self._last_update = now
        if active:
            screen = QApplication.primaryScreen()
            if screen is not None:
                geo = screen.geometry()
                if self.geometry() != geo:
                    self.setGeometry(geo)
            if not self._visible:
                self._cx = nx
                self._cy = ny
                self._trail.clear()
            self._tx = nx
            self._ty = ny
            self._visible = True
            if not self.isVisible():
                self.show()
            self.update()
        else:
            self._visible = False
            self._trail.clear()
            self.hide()

    def _tick(self) -> None:
        if not self._visible:
            return
        now = time.monotonic()
        if (now - self._last_update) > 0.70:
            self._visible = False
            self._trail.clear()
            self.hide()
            return
        dx = self._tx - self._cx
        dy = self._ty - self._cy
        if abs(dx) > 0.0003 or abs(dy) > 0.0003:
            self._cx += dx * 0.62
            self._cy += dy * 0.62
            self._trail.append((self._cx, self._cy, now))
            self.update()
        elif self._style in ("Target", "Comet"):
            self.update()

    def paintEvent(self, event):
        if not self._visible:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        x = self._cx * w
        y = self._cy * h
        now = time.monotonic()

        if self._style == "Spotlight":
            # Dim surrounding slide with a soft vignette and punch a clear beam hole
            outer = QPainterPath()
            outer.addRect(QRectF(0, 0, w, h))
            hole = QPainterPath()
            r_spot = 92.0
            hole.addEllipse(QPointF(x, y), r_spot, r_spot)
            mask = outer.subtracted(hole)
            p.fillPath(mask, QColor(12, 12, 10, 125))
            # Crisp warm-ivory & vermilion rim around spotlight
            p.setPen(QPen(QColor(255, 253, 250, 220), 2.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(x, y), r_spot, r_spot)
            p.setPen(QPen(QColor(209, 67, 37, 210), 1.5))
            p.drawEllipse(QPointF(x, y), r_spot + 4.0, r_spot + 4.0)

        elif self._style == "Comet":
            # Fading vermilion -> gold comet ribbon
            pts = [(tx * w, ty * h, ts) for (tx, ty, ts) in self._trail if (now - ts) < 0.35]
            for i in range(1, len(pts)):
                x0, y0, t0 = pts[i - 1]
                x1, y1, t1 = pts[i]
                frac = i / max(1, len(pts))
                col = QColor(209, 67, 37, int(220 * frac)) if frac > 0.45 else QColor(232, 184, 75, int(190 * frac))
                pen = QPen(col, 3.0 + 13.0 * frac, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
                p.setPen(pen)
                p.drawLine(QPointF(x0, y0), QPointF(x1, y1))
            # Glowing comet head
            halo = QRadialGradient(x, y, 22)
            halo.setColorAt(0.0, QColor(255, 250, 240, 255))
            halo.setColorAt(0.4, QColor(209, 67, 37, 210))
            halo.setColorAt(1.0, QColor(209, 67, 37, 0))
            p.setBrush(halo)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(x, y), 22, 22)

        elif self._style == "Ring":
            # Pulsing concentric vermilion + ivory radar ring
            pulse = 0.5 + 0.5 * math.sin(now * 6.0)
            p.setPen(QPen(QColor(209, 67, 37, int(110 + 100 * pulse)), 2.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(x, y), 18.0 + 10.0 * pulse, 18.0 + 10.0 * pulse)
            p.setBrush(QColor(209, 67, 37, 240))
            p.setPen(QPen(QColor(255, 253, 250, 245), 2.0))
            p.drawEllipse(QPointF(x, y), 7.5, 7.5)

        elif self._style == "Arrow":
            # 3D-shaded floating directional presenter arrow
            arrow = QPainterPath()
            arrow.moveTo(x, y)
            arrow.lineTo(x + 26, y + 18)
            arrow.lineTo(x + 13, y + 20)
            arrow.lineTo(x + 18, y + 32)
            arrow.lineTo(x + 11, y + 35)
            arrow.lineTo(x + 6, y + 22)
            arrow.lineTo(x - 2, y + 29)
            arrow.closeSubpath()
            # Soft shadow
            p.save()
            p.translate(2.5, 3.5)
            p.fillPath(arrow, QColor(24, 23, 21, 90))
            p.restore()
            p.setBrush(QColor(209, 67, 37, 255))
            p.setPen(QPen(QColor(255, 253, 250, 255), 2.2))
            p.drawPath(arrow)

        else:  # Target (Braun precision crosshair)
            ang = now * 90.0
            p.save()
            p.translate(x, y)
            p.rotate(ang % 360.0)
            p.setPen(QPen(QColor(209, 67, 37, 235), 2.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(-26, -26, 52, 52), 15 * 16, 60 * 16)
            p.drawArc(QRectF(-26, -26, 52, 52), 105 * 16, 60 * 16)
            p.drawArc(QRectF(-26, -26, 52, 52), 195 * 16, 60 * 16)
            p.drawArc(QRectF(-26, -26, 52, 52), 285 * 16, 60 * 16)
            p.restore()
            # Static crosshair ticks & center dot
            p.setPen(QPen(QColor(24, 23, 21, 220), 2.0))
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                p.drawLine(QPointF(x + dx * 9, y + dy * 9), QPointF(x + dx * 18, y + dy * 18))
            p.setBrush(QColor(209, 67, 37, 255))
            p.setPen(QPen(QColor(255, 253, 250, 240), 1.5))
            p.drawEllipse(QPointF(x, y), 5.0, 5.0)
