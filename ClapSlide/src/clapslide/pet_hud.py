"""Floating, draggable, always-on-top FULL-BODY 3D-style animated Presenter Pets."""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QWidget

from .theme import ACCENT, BORDER_STRONG, SAGE, TEXT_PRIMARY, TEXT_SECONDARY

PET_CHOICES = ["Fox", "Luffy", "Cat", "Owl", "Robot", "Panda", "Dog", "Dragon", "Penguin", "Astronaut"]
FLYING_PETS = {"Owl", "Robot", "Dragon", "Astronaut"}
ACCESSORY_CHOICES = ["None", "Crown", "Glasses", "Hat", "Headset", "Scarf"]


class PresenterPetHUD(QWidget):
    """
    Compact frameless corner companion featuring a sculpted full-body 3D-shaded
    pet that physically runs, glides, leaps, and flies in response to slide commands.
    """

    def __init__(self, pet_name: str = "Fox", parent: QWidget | None = None):
        super().__init__(
            parent,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(244, 224)

        self._pet = pet_name if pet_name in PET_CHOICES else "Fox"
        self._accessory = "None"
        self._slide_text = "READY"
        self._sub_text = "Listening"
        self._listening = False
        self._blackout = False
        self._move_anim: QPropertyAnimation | None = None

        # Action animation state machine
        self._action = "idle"  # idle | next | previous | first | goto | blackout
        self._facing = 1.0     # +1.0 = facing right, -1.0 = facing left
        self._action_start = -10.0
        self._action_dur = 0.85

        self._drag_offset: QPoint | None = None
        self._start_time = time.monotonic()
        self._last_blink = time.monotonic()

        self._anim = QTimer(self)
        self._anim.setInterval(25)  # smooth 40 FPS
        self._anim.timeout.connect(self.update)
        self._anim.start()

    def set_pet(self, pet_name: str) -> None:
        if pet_name in PET_CHOICES:
            self._pet = pet_name
            self.trigger_react("goto")
            self.update()

    def set_accessory(self, accessory: str) -> None:
        if accessory in ACCESSORY_CHOICES:
            self._accessory = accessory
            self.trigger_react("next")
            self.update()

    def set_status(self, slide_text: str, sub_text: str, listening: bool) -> None:
        if self._blackout:
            self._slide_text = "Q&A BREAK"
            self._sub_text = "Black screen active"
        else:
            self._slide_text = slide_text
            self._sub_text = sub_text[:22]
        self._listening = listening
        self.update()

    def glide_to(self, target: QPoint) -> None:
        if self._move_anim is not None:
            self._move_anim.stop()
        anim = QPropertyAnimation(self, b"pos", self)
        anim.setDuration(520)
        anim.setStartValue(self.pos())
        anim.setEndValue(target)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.start()
        self._move_anim = anim

    def trigger_react(self, action: str = "next") -> None:
        now = time.monotonic()
        if action == "blackout":
            self._blackout = not self._blackout
            self._action = "blackout" if self._blackout else "first"
        else:
            self._blackout = False
            if action == "next":
                self._facing = 1.0
            elif action in ("previous", "first"):
                self._facing = -1.0
            self._action = action if action in ("next", "previous", "first", "goto") else "next"
        self._action_start = now
        self._action_dur = 0.95 if self._action in ("first", "goto") else 0.72
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.trigger_react("next")
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def _compute_motion(self, t: float, now: float) -> tuple[float, float, float, float, bool]:
        """
        Returns (dx, dy, tilt_deg, wing_or_limb_phase, jet_on).
        - FLYING_PETS (Owl, Robot, Dragon, Astronaut): hover & soar in midair.
        - Ground pets (Fox, Cat, Panda, Dog, Penguin): ALWAYS stay on the ground
          and run/waddle horizontally in the slide direction (never fly!).
        """
        is_flyer = self._pet in FLYING_PETS
        elapsed = now - self._action_start
        u = max(0.0, min(1.0, elapsed / self._action_dur)) if elapsed < self._action_dur else 1.0
        active = elapsed < self._action_dur

        if active:
            arc = math.sin(u * math.pi)
            if is_flyer:
                if self._action == "next":
                    dx = arc * 30.0
                    dy = -arc * 16.0 - 6.0
                    tilt = arc * 12.0
                    return dx, dy, tilt, math.sin(u * math.pi * 8.0), True
                if self._action == "previous":
                    dx = -arc * 30.0
                    dy = -arc * 16.0 - 6.0
                    tilt = -arc * 12.0
                    return dx, dy, tilt, -math.sin(u * math.pi * 8.0), True
                if self._action == "first":
                    dx = math.sin(u * math.pi * 2.0) * 6.0
                    dy = -arc * 42.0
                    tilt = math.sin(u * math.pi * 2.0) * 8.0
                    return dx, dy, tilt, math.sin(u * math.pi * 10.0), True
                if self._action == "goto":
                    dx = math.sin(u * math.pi * 2.0) * 26.0
                    dy = -arc * 34.0
                    tilt = math.cos(u * math.pi * 2.0) * 12.0
                    return dx, dy, tilt, math.sin(u * math.pi * 8.0), True
            else:
                # Ground pets: stay planted on ground_y, sprint strictly left/right!
                if self._action == "next":
                    dx = arc * 38.0
                    # Tiny 4px footstep bounce (never airborne flight!)
                    dy = -abs(math.sin(u * math.pi * 6.0)) * 4.5
                    tilt = arc * 6.0
                    return dx, dy, tilt, math.sin(u * math.pi * 8.0), False
                if self._action == "previous":
                    dx = -arc * 38.0
                    dy = -abs(math.sin(u * math.pi * 6.0)) * 4.5
                    tilt = -arc * 6.0
                    return dx, dy, tilt, -math.sin(u * math.pi * 8.0), False
                if self._action == "first":
                    # Fast dash all the way back left to slide 1
                    dx = -math.sin(u * math.pi) * 44.0
                    dy = -abs(math.sin(u * math.pi * 8.0)) * 5.0
                    tilt = -arc * 9.0
                    return dx, dy, tilt, -math.sin(u * math.pi * 10.0), False
                if self._action == "goto":
                    # Quick patrol sprint right then back left
                    dx = math.sin(u * math.pi * 2.0) * 30.0
                    dy = -abs(math.sin(u * math.pi * 6.0)) * 4.0
                    tilt = math.cos(u * math.pi * 2.0) * 5.5
                    return dx, dy, tilt, math.sin(u * math.pi * 8.0), False

        if self._blackout:
            # Center-stage playful dance & hover figure-8!
            dx = math.sin(t * 2.8) * 28.0
            dy = -abs(math.sin(t * 5.6)) * 18.0 - (14.0 if is_flyer else 4.0)
            tilt = math.sin(t * 2.8) * 11.0
            return dx, dy, tilt, math.sin(t * 8.5), True

        # Gentle alive idle motion
        if is_flyer:
            dy = math.sin(t * 2.8) * 5.0 - 6.0
            return 0.0, dy, math.sin(t * 1.4) * 2.2, math.sin(t * 4.5), False
        # Ground pets breathe softly right on the ground line
        dy = math.sin(t * 2.6) * 1.0
        return 0.0, dy, 0.0, math.sin(t * 3.0) * 0.28, False

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        now = time.monotonic()
        t = now - self._start_time
        dx, dy, tilt, phase, jet_on = self._compute_motion(t, now)

        blink_phase = now - self._last_blink
        is_blinking = self._blackout or (3.6 < blink_phase < 3.74)
        if blink_phase >= 3.76:
            self._last_blink = now

        base_cx = self.width() / 2.0
        ground_y = 140.0
        pet_cx = base_cx + dx
        pet_cy = 96.0 + dy

        # Dynamic contact shadow that shrinks when flying higher
        lift = max(0.0, -dy)
        sh_scale = max(0.40, 1.0 - lift / 68.0)
        sh_grad = QRadialGradient(pet_cx, ground_y, 34 * sh_scale)
        sh_grad.setColorAt(0.0, QColor(24, 23, 21, int(75 * sh_scale)))
        sh_grad.setColorAt(1.0, QColor(24, 23, 21, 0))
        p.setBrush(sh_grad)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(pet_cx, ground_y), 34 * sh_scale, 8.5 * sh_scale)

        # Draw orbiting starlight particles during Center-Stage Black Screen break!
        if self._blackout:
            orbit_cols = ("#D14325", "#E5B84B", "#2C6E49", "#FFFDFA")
            for idx in range(4):
                ang = t * 2.6 + idx * (math.pi / 2.0)
                ox = pet_cx + math.cos(ang) * 56.0
                oy = (pet_cy - 4.0) + math.sin(ang) * 22.0
                r = 3.8 + 1.4 * math.sin(t * 6.0 + idx)
                p.setBrush(QColor(orbit_cols[idx]))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(ox, oy), r, r)

        # Draw sculpted 3/4-view full-body pet facing slide direction
        p.save()
        p.translate(pet_cx, pet_cy)
        p.rotate(tilt)
        if self._pet not in FLYING_PETS or self._pet == "Dragon":
            p.scale(self._facing, 1.0)
        self._draw_pet(p, is_blinking, t, phase, jet_on)
        self._draw_accessory(p)
        p.restore()

        # Compact Braun HUD plaque underneath
        plaque = QRectF(26, 152, self.width() - 52, 46)
        path = QPainterPath()
        path.addRoundedRect(plaque, 9, 9)
        p.fillPath(path, QColor(255, 253, 250, 245))
        p.setPen(QPen(QColor(BORDER_STRONG), 1.2))
        p.drawPath(path)

        dot_col = QColor("#857E72" if self._blackout else (SAGE if self._listening else "#A89E8B"))
        p.setBrush(dot_col)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(plaque.left() + 14, plaque.top() + 16), 3.6, 3.6)

        p.setFont(QFont("Segoe UI", 11, QFont.Weight.Black))
        p.setPen(QColor(TEXT_PRIMARY))
        p.drawText(
            plaque.adjusted(24, 5, -10, -20),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self._slide_text,
        )

        p.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
        p.setPen(QColor(ACCENT if (now - self._action_start) < 0.7 else TEXT_SECONDARY))
        p.drawText(
            plaque.adjusted(12, 24, -10, -5),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self._sub_text,
        )

    def _sphere(self, p: QPainter, x: float, y: float, rx: float, ry: float, hi: str, mid: str, lo: str) -> None:
        g = QRadialGradient(x - rx * 0.30, y - ry * 0.32, max(rx, ry) * 1.38)
        g.setColorAt(0.0, QColor(hi))
        g.setColorAt(0.55, QColor(mid))
        g.setColorAt(1.0, QColor(lo))
        p.setBrush(g)
        p.setPen(QPen(QColor(0, 0, 0, 30), 0.9))
        p.drawEllipse(QPointF(x, y), rx, ry)

    def _eyes(self, p: QPainter, y: float, spread: float, blinking: bool, color: str = "#181715") -> None:
        for sx in (-1, 1):
            ex = sx * spread
            if blinking:
                p.setPen(QPen(QColor(color), 2.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(ex - 4.2, y), QPointF(ex + 4.2, y))
            else:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(color))
                p.drawEllipse(QPointF(ex, y), 4.2, 4.6)
                p.setBrush(QColor(255, 255, 255, 235))
                p.drawEllipse(QPointF(ex - 1.4, y - 1.6), 1.6, 1.6)

    def _flame(self, p: QPainter, x: float, y: float, scale: float) -> None:
        outer = QPainterPath()
        outer.moveTo(x - 7 * scale, y)
        outer.lineTo(x + 7 * scale, y)
        outer.lineTo(x, y + 20 * scale)
        outer.closeSubpath()
        p.setBrush(QColor("#D14325"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(outer)
        inner = QPainterPath()
        inner.moveTo(x - 4 * scale, y)
        inner.lineTo(x + 4 * scale, y)
        inner.lineTo(x, y + 12 * scale)
        inner.closeSubpath()
        p.setBrush(QColor("#F7C948"))
        p.drawPath(inner)

    def _leg(self, p: QPainter, x: float, y: float, angle: float, length: float, w: float, c_hi: str, c_lo: str, paw: str) -> None:
        p.save()
        p.translate(x, y)
        p.rotate(angle)
        g = QLinearGradient(0, 0, 0, length)
        g.setColorAt(0.0, QColor(c_hi))
        g.setColorAt(1.0, QColor(c_lo))
        p.setBrush(g)
        p.setPen(QPen(QColor(0, 0, 0, 35), 0.8))
        p.drawRoundedRect(QRectF(-w / 2.0, 0, w, length), w / 2.0, w / 2.0)
        p.setBrush(QColor(paw))
        p.drawEllipse(QPointF(1.5, length), w * 0.65, w * 0.45)
        p.restore()

    def _draw_pet(self, p: QPainter, blinking: bool, t: float, phase: float, jet_on: bool) -> None:
        stride = phase * 6.5
        leg_a = phase * 26.0
        leg_b = -phase * 26.0

        if self._pet == "Fox":
            # 3/4 realistic quadruped Fox: articulated 4 legs, curved torso, bushy tail, angled head
            self._leg(p, -14, 21, leg_b, 16, 6.0, "#B43418", "#7A200D", "#23211E")
            self._leg(p, 11, 21, leg_a, 16, 6.0, "#B43418", "#7A200D", "#23211E")
            # Bushy S-curve tail
            p.save()
            p.translate(-22, 14)
            p.rotate(-18 + math.sin(t * 7.0) * 12.0 + phase * 16.0)
            self._sphere(p, -14, -4, 18, 8.5, "#F27A54", "#D94E28", "#9D2E15")
            self._sphere(p, -27, -5, 8, 6.5, "#FFFFFF", "#F4ECE0", "#DBD1C2")
            p.restore()
            # Angled quadruped torso + chest
            self._sphere(p, -2, 15, 24, 14, "#F27A54", "#D94E28", "#9D2E15")
            self._sphere(p, 12, 15, 11, 12, "#FFFFFF", "#F5EFE4", "#DFD6C7")
            # Near-side front & back legs
            self._leg(p, -10, 22, leg_a, 16, 6.5, "#F27A54", "#C43E1F", "#23211E")
            self._leg(p, 14, 22, leg_b, 16, 6.5, "#F27A54", "#C43E1F", "#23211E")
            # Head shifted forward
            for sx in (-1, 1):
                ear = QPainterPath()
                ear.moveTo(10 + sx * 6, -16)
                ear.lineTo(12 + sx * 13, -38)
                ear.lineTo(18 + sx * 10, -10)
                ear.closeSubpath()
                p.setBrush(QColor("#D94E28"))
                p.setPen(QPen(QColor("#8C2812"), 0.9))
                p.drawPath(ear)
            self._sphere(p, 14, -5, 18, 16, "#F27A54", "#D94E28", "#9D2E15")
            # Tapered fox muzzle
            self._sphere(p, 26, -1, 10, 6.5, "#FFFDFA", "#F5EFE4", "#DFD6C7")
            p.setBrush(QColor("#181715"))
            p.setPen(Qt.PenStyle.NoPen)
            for ex in (14.0, 22.0):
                if blinking:
                    p.setPen(QPen(QColor("#181715"), 2.0))
                    p.drawLine(QPointF(ex - 3, -7), QPointF(ex + 3, -7))
                    p.setPen(Qt.PenStyle.NoPen)
                else:
                    p.drawEllipse(QPointF(ex, -7), 3.3, 3.7)
                    p.setBrush(QColor("#FFFFFF"))
                    p.drawEllipse(QPointF(ex - 1, -8), 1.2, 1.2)
                    p.setBrush(QColor("#181715"))
            p.drawEllipse(QPointF(34, -2), 3.4, 2.8)

        elif self._pet == "Cat":
            # 3/4 realistic prowling Cat with 4 articulated legs & upright tail
            self._leg(p, -13, 21, leg_b, 16, 5.5, "#23211E", "#12110F", "#FFFFFF")
            self._leg(p, 11, 21, leg_a, 16, 5.5, "#23211E", "#12110F", "#FFFFFF")
            p.save()
            p.translate(-21, 14)
            p.rotate(-25 + math.sin(t * 5.0) * 14.0 + phase * 14.0)
            p.setPen(QPen(QColor("#23211E"), 6.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(0, 0), QPointF(-18, -16))
            p.restore()
            self._sphere(p, -2, 15, 22, 13.5, "#4A4640", "#262420", "#141311")
            self._sphere(p, 11, 16, 10, 11, "#FFFFFF", "#F1EAE0", "#D6CCB9")
            self._leg(p, -9, 22, leg_a, 16, 6.0, "#4A4640", "#262420", "#FFFFFF")
            self._leg(p, 14, 22, leg_b, 16, 6.0, "#4A4640", "#262420", "#FFFFFF")
            for sx in (-1, 1):
                ear = QPainterPath()
                ear.moveTo(9 + sx * 6, -16)
                ear.lineTo(11 + sx * 12, -37)
                ear.lineTo(17 + sx * 9, -11)
                ear.closeSubpath()
                p.setBrush(QColor("#262420"))
                p.setPen(QPen(QColor("#141311"), 0.9))
                p.drawPath(ear)
            self._sphere(p, 14, -5, 17, 15.5, "#4A4640", "#262420", "#141311")
            self._sphere(p, 21, -1, 9, 6.5, "#FFFFFF", "#F1EAE0", "#D6CCB9")
            p.setBrush(QColor("#F2D16B"))
            p.setPen(Qt.PenStyle.NoPen)
            for ex in (14.0, 22.0):
                if blinking:
                    p.setPen(QPen(QColor("#F2D16B"), 2.0))
                    p.drawLine(QPointF(ex - 3, -7), QPointF(ex + 3, -7))
                    p.setPen(Qt.PenStyle.NoPen)
                else:
                    p.drawEllipse(QPointF(ex, -7), 3.3, 3.8)
                    p.setBrush(QColor("#181715"))
                    p.drawEllipse(QPointF(ex + 0.5, -7), 1.4, 2.4)
                    p.setBrush(QColor("#F2D16B"))
            p.setBrush(QColor("#D97A6C"))
            p.drawEllipse(QPointF(27, -2), 2.8, 2.2)

        elif self._pet == "Owl":
            # Flapping wings behind torso!
            flap = (phase * 28.0) if jet_on else (math.sin(t * 5.2) * 14.0)
            for sx in (-1, 1):
                p.save()
                p.translate(sx * 16, 4)
                p.rotate(sx * (20 + flap))
                self._sphere(p, sx * 12, 6, 15, 8.5, "#8C7B65", "#5C4E3E", "#3B3126")
                p.restore()
            # Talons
            self._sphere(p, -8, 33, 6, 4.5, "#E8B145", "#C4861C", "#8F6010")
            self._sphere(p, 8, 33, 6, 4.5, "#E8B145", "#C4861C", "#8F6010")
            # Sculpted plump body
            self._sphere(p, 0, 10, 23, 24, "#8C7B65", "#605242", "#3B3126")
            self._sphere(p, 0, 16, 14, 15, "#FFFDFA", "#EDE5D6", "#D6CCB9")
            # Big glossy eye discs
            self._sphere(p, -9, -4, 9.5, 9.5, "#FFFFFF", "#F3EDE1", "#D8CEBC")
            self._sphere(p, 9, -4, 9.5, 9.5, "#FFFFFF", "#F3EDE1", "#D8CEBC")
            self._eyes(p, -4, 9, blinking)
            beak = QPainterPath()
            beak.moveTo(-5, 3)
            beak.lineTo(5, 3)
            beak.lineTo(0, 11)
            beak.closeSubpath()
            p.setBrush(QColor("#D99B26"))
            p.setPen(QPen(QColor("#9E6C12"), 0.8))
            p.drawPath(beak)

        elif self._pet == "Robot":
            # Jetpack flames!
            if jet_on:
                self._flame(p, -9, 32, 0.9 + abs(phase) * 0.35)
                self._flame(p, 9, 32, 0.9 + abs(phase) * 0.35)
            # Little thruster boots
            self._sphere(p, -9, 31, 6.5, 5.5, "#787165", "#4A4640", "#2A2825")
            self._sphere(p, 9, 31, 6.5, 5.5, "#787165", "#4A4640", "#2A2825")
            # Articulated arms
            self._sphere(p, -22, 16 - stride * 0.5, 6, 9, "#E5DED2", "#C9C0B0", "#A69B88")
            self._sphere(p, 22, 16 + stride * 0.5, 6, 9, "#E5DED2", "#C9C0B0", "#A69B88")
            # Braun torso chassis
            torso = QPainterPath()
            torso.addRoundedRect(QRectF(-17, 6, 34, 24), 9, 9)
            tg = QLinearGradient(-17, 6, 17, 30)
            tg.setColorAt(0.0, QColor("#FFFFFF"))
            tg.setColorAt(1.0, QColor("#CFC6B6"))
            p.setBrush(tg)
            p.setPen(QPen(QColor("#B5AA97"), 1.0))
            p.drawPath(torso)
            # Vermilion power core button
            p.setBrush(QColor(ACCENT if jet_on else SAGE))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(0, 18), 4.5, 4.5)
            # Antenna
            p.setPen(QPen(QColor("#59544C"), 2.2))
            p.drawLine(QPointF(0, -30), QPointF(0, -42))
            self._sphere(p, 0, -44, 5.0, 5.0, "#F27A54", "#D14325", "#8F2A14")
            # Sculpted head
            head = QPainterPath()
            head.addRoundedRect(QRectF(-25, -30, 50, 38), 13, 13)
            p.setBrush(tg)
            p.setPen(QPen(QColor("#B5AA97"), 1.1))
            p.drawPath(head)
            visor = QPainterPath()
            visor.addRoundedRect(QRectF(-18, -21, 36, 20), 6, 6)
            p.setBrush(QColor("#1B1A18"))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawPath(visor)
            led = ACCENT if jet_on else ("#857E72" if self._blackout else SAGE)
            self._eyes(p, -11, 8.5, blinking, color=led)

        elif self._pet == "Dog":
            # 3/4 realistic happy Dog with 4 trotting legs, wagging tail & floppy ears
            self._leg(p, -14, 21, leg_b, 16, 6.5, "#C48449", "#8F5A2B", "#F2DFC4")
            self._leg(p, 11, 21, leg_a, 16, 6.5, "#C48449", "#8F5A2B", "#F2DFC4")
            p.save()
            p.translate(-22, 14)
            p.rotate(-15 + math.sin(t * 10.0) * 18.0 + phase * 20.0)
            p.setPen(QPen(QColor("#B6763E"), 7.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(0, 0), QPointF(-16, -12))
            p.restore()
            self._sphere(p, -2, 15, 23, 14, "#D99B5E", "#B6763E", "#875024")
            self._sphere(p, 11, 16, 10, 12, "#FFF9F0", "#F3E6D3", "#DAC5A8")
            self._leg(p, -10, 22, leg_a, 16, 7.0, "#E3A76B", "#B6763E", "#FFF9F0")
            self._leg(p, 14, 22, leg_b, 16, 7.0, "#E3A76B", "#B6763E", "#FFF9F0")
            self._sphere(p, 13, -5, 18, 16, "#E3A76B", "#BE7D42", "#8E5626")
            self._sphere(p, 24, -1, 10, 7.5, "#FFF9F0", "#F3E6D3", "#DAC5A8")
            # Floppy ear bouncing as it trots
            p.save()
            p.translate(8, -10)
            p.rotate(14 + math.sin(t * 6.0) * 8.0 + phase * 10.0)
            self._sphere(p, 0, 10, 7, 13, "#8F5A2B", "#6B3F1B", "#4A2A10")
            p.restore()
            p.setBrush(QColor("#181715"))
            p.setPen(Qt.PenStyle.NoPen)
            for ex in (14.0, 22.0):
                if blinking:
                    p.setPen(QPen(QColor("#181715"), 2.0))
                    p.drawLine(QPointF(ex - 3, -7), QPointF(ex + 3, -7))
                    p.setPen(Qt.PenStyle.NoPen)
                else:
                    p.drawEllipse(QPointF(ex, -7), 3.4, 3.8)
                    p.setBrush(QColor("#FFFFFF"))
                    p.drawEllipse(QPointF(ex - 1, -8), 1.3, 1.3)
                    p.setBrush(QColor("#181715"))
            p.setBrush(QColor("#D95E52"))
            p.drawEllipse(QPointF(26, 4), 3.0, 3.8)
            p.setBrush(QColor("#181715"))
            p.drawEllipse(QPointF(32, -2), 3.8, 3.0)

        elif self._pet == "Dragon":
            # Emerald flapping wings
            flap = (phase * 26.0) if jet_on else (math.sin(t * 4.6) * 14.0)
            for sx in (-1, 1):
                p.save()
                p.translate(sx * 16, 8)
                p.rotate(sx * (16 + flap))
                wing = QPainterPath()
                wing.moveTo(0, 0)
                wing.lineTo(sx * 26, -16)
                wing.lineTo(sx * 22, 8)
                wing.lineTo(sx * 8, 12)
                wing.closeSubpath()
                p.setBrush(QColor("#2C6E49"))
                p.setPen(QPen(QColor("#1C472F"), 1.0))
                p.drawPath(wing)
                p.restore()
            # Tail + tiny firepuff when moving
            p.save()
            p.translate(-15, 24)
            p.rotate(-12 + math.sin(t * 5.0) * 14.0)
            p.setPen(QPen(QColor("#2C6E49"), 7.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(0, 0), QPointF(-20, -4))
            p.restore()
            if jet_on:
                self._flame(p, 0, 26, 0.75 + abs(phase) * 0.25)
            # Feet & body
            self._sphere(p, -9, 34, 7, 5.5, "#3E8C5F", "#2C6E49", "#1B462E")
            self._sphere(p, 9, 34, 7, 5.5, "#3E8C5F", "#2C6E49", "#1B462E")
            self._sphere(p, 0, 18, 19, 19, "#48A06C", "#2C6E49", "#1C472F")
            self._sphere(p, 0, 20, 11, 13, "#F7E5B4", "#E5C97B", "#C2A14E")
            # Horns + head
            for sx in (-1, 1):
                horn = QPainterPath()
                horn.moveTo(sx * 9, -24)
                horn.lineTo(sx * 16, -42)
                horn.lineTo(sx * 18, -22)
                horn.closeSubpath()
                p.setBrush(QColor("#E5C97B"))
                p.setPen(QPen(QColor("#A38333"), 0.8))
                p.drawPath(horn)
            self._sphere(p, 0, -10, 25, 21, "#48A06C", "#2C6E49", "#1C472F")
            self._sphere(p, 0, -2, 13, 8.5, "#60B583", "#3D8A5D", "#275E3E")
            self._eyes(p, -12, 10, blinking, color="#F7C948")

        elif self._pet == "Penguin":
            # Flippers
            flap = (phase * 22.0) if jet_on else (math.sin(t * 3.8) * 10.0)
            for sx in (-1, 1):
                p.save()
                p.translate(sx * 19, 8)
                p.rotate(sx * (22 + flap))
                self._sphere(p, sx * 4, 10, 6.5, 14, "#3F464F", "#20242A", "#121518")
                p.restore()
            # Orange webbed feet
            self._sphere(p, -9, 34 + stride * 0.3, 8.5, 5, "#F2994A", "#D97524", "#A15112")
            self._sphere(p, 9, 34 - stride * 0.3, 8.5, 5, "#F2994A", "#D97524", "#A15112")
            # Sculpted plump body + belly
            self._sphere(p, 0, 14, 22, 24, "#404852", "#22272E", "#12151A")
            self._sphere(p, 0, 18, 15, 17, "#FFFFFF", "#F4EFE6", "#DCD4C6")
            # Head + eyes + beak
            self._sphere(p, 0, -10, 23, 21, "#404852", "#22272E", "#12151A")
            self._sphere(p, -8, -8, 8.5, 10, "#FFFFFF", "#F4EFE6", "#DDD5C7")
            self._sphere(p, 8, -8, 8.5, 10, "#FFFFFF", "#F4EFE6", "#DDD5C7")
            self._eyes(p, -10, 8, blinking)
            beak = QPainterPath()
            beak.moveTo(-6, -3)
            beak.lineTo(6, -3)
            beak.lineTo(0, 5)
            beak.closeSubpath()
            p.setBrush(QColor("#E68A2E"))
            p.setPen(QPen(QColor("#A35D15"), 0.8))
            p.drawPath(beak)

        elif self._pet == "Astronaut":
            if jet_on:
                self._flame(p, -9, 32, 0.95 + abs(phase) * 0.35)
                self._flame(p, 9, 32, 0.95 + abs(phase) * 0.35)
            # Backpack
            p.setBrush(QColor("#C5BBA8"))
            p.setPen(QPen(QColor("#8C8272"), 1.0))
            p.drawRoundedRect(QRectF(-22, 4, 44, 24), 6, 6)
            # Boots & arms
            self._sphere(p, -9, 32, 7, 5.5, "#635D54", "#3E3B36", "#23211E")
            self._sphere(p, 9, 32, 7, 5.5, "#635D54", "#3E3B36", "#23211E")
            self._sphere(p, -22, 16 - stride * 0.5, 6.5, 9, "#FFFFFF", "#E8E2D5", "#C5BBA8")
            self._sphere(p, 22, 16 + stride * 0.5, 6.5, 9, "#FFFFFF", "#E8E2D5", "#C5BBA8")
            # Suit torso + vermilion badge
            self._sphere(p, 0, 18, 18, 17, "#FFFFFF", "#EDE7DC", "#CBC2B2")
            p.setBrush(QColor(ACCENT))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(-7, 13, 14, 9), 2.5, 2.5)
            # Round space helmet + reflective gold/espresso visor
            self._sphere(p, 0, -11, 27, 25, "#FFFFFF", "#F0EAE0", "#CFC6B6")
            vg = QRadialGradient(-6, -15, 24)
            vg.setColorAt(0.0, QColor("#E8C476"))
            vg.setColorAt(0.45, QColor("#3A414A"))
            vg.setColorAt(1.0, QColor("#181A1E"))
            p.setBrush(vg)
            p.setPen(QPen(QColor("#A89E8B"), 1.0))
            p.drawEllipse(QPointF(0, -11), 19, 15)
            # Specular reflection arc
            p.setBrush(QColor(255, 255, 255, 160))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(-8, -17), 5.5, 3.0)

        elif self._pet == "Luffy":
            # Custom 3D-shaded articulated Straw Hat Luffy (walks/runs in slide direction)
            self._leg(p, -7, 22, leg_b, 14, 6.2, "#F2B892", "#D6946B", "#C89B54")
            self._leg(p, 7, 22, leg_a, 14, 6.2, "#F9C5A2", "#DC9B72", "#C89B54")
            for sx, ang in ((-7, leg_b), (7, leg_a)):
                p.save()
                p.translate(sx, 20)
                p.rotate(ang * 0.65)
                p.setBrush(QColor("#234B8A"))
                p.setPen(QPen(QColor("#16315C"), 0.8))
                p.drawRoundedRect(QRectF(-5.5, 0, 11, 10), 3, 3)
                p.setBrush(QColor("#F5F1E8"))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRoundedRect(QRectF(-6.2, 8, 12.4, 3.8), 2, 2)
                p.restore()
            self._leg(p, -14, 5, leg_a * 0.85, 14, 5.2, "#F2B892", "#D6946B", "#F9C5A2")
            self._sphere(p, 0, 12, 13.5, 13.5, "#FBD0B0", "#EAA982", "#CC8962")
            p.setPen(QPen(QColor("#B5654D"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(-5, 7), QPointF(5, 15))
            p.drawLine(QPointF(5, 7), QPointF(-5, 15))
            for side in (-1, 1):
                vest = QPainterPath()
                vest.moveTo(side * 3, 1)
                vest.lineTo(side * 15, 2)
                vest.lineTo(side * 15.5, 22)
                vest.lineTo(side * 4.5, 21)
                vest.closeSubpath()
                g = QLinearGradient(0, 1, 0, 22)
                g.setColorAt(0.0, QColor("#E03E2D"))
                g.setColorAt(1.0, QColor("#9C1F13"))
                p.setBrush(g)
                p.setPen(QPen(QColor("#73150C"), 0.8))
                p.drawPath(vest)
            p.setBrush(QColor("#F5C43D"))
            p.setPen(Qt.PenStyle.NoPen)
            for by in (8, 13, 18):
                p.drawEllipse(QPointF(-6.5, by), 1.8, 1.8)
            p.setBrush(QColor("#F0BE3A"))
            p.setPen(QPen(QColor("#B5891B"), 0.7))
            p.drawRoundedRect(QRectF(-13, 19.5, 26, 5), 2.5, 2.5)
            self._leg(p, 15, 5, leg_b * 0.85, 14, 5.2, "#FBD0B0", "#DC9B72", "#FBD0B0")
            self._sphere(p, 0, -10, 21, 19.5, "#FFE0C4", "#F7C29B", "#D99A72")
            hair = QPainterPath()
            hair.moveTo(-19, -12)
            hair.lineTo(-22, -22)
            hair.lineTo(-13, -19)
            hair.lineTo(-12, -29)
            hair.lineTo(-4, -22)
            hair.lineTo(1, -31)
            hair.lineTo(7, -21)
            hair.lineTo(15, -28)
            hair.lineTo(15, -18)
            hair.lineTo(22, -20)
            hair.lineTo(19, -11)
            hair.quadTo(0, -19, -19, -12)
            p.setBrush(QColor("#1A1918"))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawPath(hair)
            self._eyes(p, -9, 7.5, blinking, "#181715")
            p.setPen(QPen(QColor("#8C4A3A"), 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(8.5, -3.5), QPointF(12.5, -2.5))
            p.drawLine(QPointF(10.5, -4.5), QPointF(10.5, -1.5))
            smile = QPainterPath()
            smile.moveTo(-6, -1)
            smile.quadTo(0, 4.5, 6, -1)
            smile.closeSubpath()
            p.setBrush(QColor("#FFFDFA"))
            p.setPen(QPen(QColor("#4A251D"), 1.2))
            p.drawPath(smile)
            self._sphere(p, 0, -25, 19, 13, "#FCE07B", "#E6B43A", "#B88418")
            p.setBrush(QColor("#C82B1E"))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(-18.5, -25.5, 37, 5.2), 2.5, 2.5)
            brim = QLinearGradient(-30, -22, 30, -16)
            brim.setColorAt(0.0, QColor("#E3AE32"))
            brim.setColorAt(0.5, QColor("#FAD96B"))
            brim.setColorAt(1.0, QColor("#BA861A"))
            p.setBrush(brim)
            p.setPen(QPen(QColor("#8F6510"), 1.0))
            p.drawEllipse(QPointF(0, -20.5), 29.5, 7.0)

        else:  # Panda
            # Feet & chubby body
            self._sphere(p, -10, 34 + stride * 0.4, 8, 5.5, "#3E3B36", "#23211E", "#12110F")
            self._sphere(p, 10, 34 - stride * 0.4, 8, 5.5, "#3E3B36", "#23211E", "#12110F")
            self._sphere(p, 0, 18, 21, 19, "#FFFFFF", "#F4EFE6", "#DBD3C4")
            self._sphere(p, -18, 16 - stride * 0.5, 6.5, 9, "#3E3B36", "#23211E", "#12110F")
            self._sphere(p, 18, 16 + stride * 0.5, 6.5, 9, "#3E3B36", "#23211E", "#12110F")
            # Ears + head
            self._sphere(p, -17, -28, 9, 9, "#45423D", "#23211E", "#12110F")
            self._sphere(p, 17, -28, 9, 9, "#45423D", "#23211E", "#12110F")
            self._sphere(p, 0, -10, 25, 22, "#FFFFFF", "#F4EFE6", "#DBD3C4")
            p.setBrush(QColor("#23211E"))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(-10, -12), 7.5, 8.5)
            p.drawEllipse(QPointF(10, -12), 7.5, 8.5)
            self._eyes(p, -12, 10, blinking, color="#FFFDFA")
            p.setBrush(QColor("#23211E"))
            p.drawEllipse(QPointF(0, -3), 4.0, 3.0)

    def _draw_accessory(self, p: QPainter) -> None:
        acc = self._accessory
        if acc == "None":
            return
        # Offset accessories onto forward-facing 3/4 head for quadrupeds
        if self._pet in ("Fox", "Cat", "Dog"):
            p.save()
            p.translate(14, 5)
            p.scale(0.80, 0.80)
            self._paint_accessory_shapes(p, acc)
            p.restore()
        else:
            self._paint_accessory_shapes(p, acc)

    def _paint_accessory_shapes(self, p: QPainter, acc: str) -> None:
        if acc == "Crown":
            c = QPainterPath()
            c.moveTo(-14, -29)
            c.lineTo(-16, -44)
            c.lineTo(-6, -35)
            c.lineTo(0, -47)
            c.lineTo(6, -35)
            c.lineTo(16, -44)
            c.lineTo(14, -29)
            c.closeSubpath()
            g = QLinearGradient(-16, -47, 16, -29)
            g.setColorAt(0.0, QColor("#F7D469"))
            g.setColorAt(1.0, QColor("#C8941A"))
            p.setBrush(g)
            p.setPen(QPen(QColor("#8C6510"), 1.0))
            p.drawPath(c)
        elif acc == "Glasses":
            p.setBrush(QColor(24, 23, 21, 90))
            p.setPen(QPen(QColor("#181715"), 2.0))
            p.drawEllipse(QPointF(-10, -12), 7.5, 6.0)
            p.drawEllipse(QPointF(10, -12), 7.5, 6.0)
            p.drawLine(QPointF(-2.5, -12), QPointF(2.5, -12))
        elif acc == "Hat":
            p.setBrush(QColor("#181715"))
            p.setPen(QPen(QColor("#3D3A35"), 1.0))
            p.drawEllipse(QPointF(0, -29), 22, 5.5)
            p.drawRoundedRect(QRectF(-13, -47, 26, 20), 4, 4)
            p.setBrush(QColor(ACCENT))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRect(QRectF(-13, -33, 26, 4))
        elif acc == "Headset":
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor("#2A2825"), 3.2))
            p.drawArc(QRectF(-26, -34, 52, 42), 0, 180 * 16)
            p.setBrush(QColor(ACCENT))
            p.setPen(QPen(QColor("#181715"), 1.0))
            p.drawRoundedRect(QRectF(-30, -16, 7, 13), 3, 3)
            p.drawRoundedRect(QRectF(23, -16, 7, 13), 3, 3)
            p.setPen(QPen(QColor("#2A2825"), 1.8))
            p.drawLine(QPointF(24, -8), QPointF(10, -1))
        elif acc == "Scarf":
            p.setBrush(QColor(ACCENT))
            p.setPen(QPen(QColor("#8F2A14"), 0.9))
            p.drawRoundedRect(QRectF(-18, 2, 36, 9), 4.5, 4.5)
            p.drawRoundedRect(QRectF(6, 7, 9, 17), 3.5, 3.5)
