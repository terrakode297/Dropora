# -*- coding: utf-8 -*-
"""
Theme motion: animated backdrops, page transitions and small widget animations.

Each theme names one backdrop effect and one transition in its JSON file. Effects
are drawn behind the translucent panels with an opacity that keeps text at WCAG AA.
The backdrop pauses when the window is inactive or a job is running, and slows down
or stops by itself on PCs that cannot keep up. Strictly Python 3.8 compatible.
"""

import math
import random

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QPen

EFFECTS = (
    "none", "drift", "stars", "sparkles", "fireflies", "petals", "leaves", "snow", "confetti", "embers", "bubbles",
    "rain", "matrix", "grid", "scan", "halftone", "speedlines", "bolts", "rays", "pulse", "runes", "waves", "clouds",
    "fog", "constellation", "hud", "equalizer",
)
TRANSITIONS = ("fade", "slide", "rise", "zoom", "wipe", "glitch")
TAU = math.pi * 2


# Effects whose shapes cross or pile up; the others overlap two deep at most.
LAYERED = frozenset(("constellation", "runes", "hud", "petals", "grid", "clouds", "fog", "waves"))


def safe_alpha(color, palette, wanted):
    """Largest opacity up to ``wanted`` that leaves text on the backdrop readable."""
    from .theme_tokens import backdrop_colors, mix
    from .win7_compat import contrast_ratio
    backs = backdrop_colors(palette)
    layered = (palette.get("motion") or {}).get("effect") in LAYERED
    alpha = wanted
    while alpha > 0.02:
        single = [mix(color, back, alpha) for back in backs]
        # Overlapping shapes briefly deepen the tint.
        stacked = [mix(color, blend, alpha) for blend in single]
        if layered:
            stacked = [mix(color, blend, alpha) for blend in stacked]
        if all(contrast_ratio(palette[key], blend) >= goal
               for blends, goals in ((single, (5.7, 4.8)), (stacked, (4.7, 4.55)))
               for key, goal in zip(("text", "textSecondary"), goals) for blend in blends):
            return alpha
        alpha -= 0.02
    return 0.02


class Scene(object):
    """One backdrop effect. Positions are fractions, so resizing needs no reset."""

    def __init__(self, palette, seed=7):
        spec = palette.get("motion") or {}
        self.effect = spec.get("effect", "none") if spec.get("effect") in EFFECTS else "none"
        self.time = 0.0
        self.rng = random.Random(seed)
        colors = [blob[0] for blob in palette.get("ambient") or ()] or [palette["accent"]]
        self.accent = palette["accent"]
        self.colors = [self.accent] + colors
        self._alpha = {(color, wanted): safe_alpha(color, palette, wanted)
                       for color in self.colors + [palette["text"], "#FFFFFF"] for wanted in (0.55, 0.30, 0.14)}
        self.text = palette["text"]
        rnd = self.rng.random
        count = {"stars": 70, "sparkles": 26, "fireflies": 26, "petals": 24, "leaves": 18, "snow": 60, "confetti": 34,
                 "embers": 34, "bubbles": 24, "rain": 70, "matrix": 26, "speedlines": 26, "constellation": 26,
                 "clouds": 5, "fog": 5, "equalizer": 28}.get(self.effect, 0)
        self.items = [(rnd(), rnd(), rnd(), rnd()) for _ in range(count)]

    @property
    def animated(self):
        return self.effect != "none"

    def color(self, value, wanted, strength=1.0):
        result = QColor(value)
        result.setAlphaF(max(0.0, min(1.0, self._alpha.get((value, wanted), 0.02) * strength)))
        return result

    def paint(self, painter, width, height):
        draw = getattr(self, "_" + self.effect, None)
        if draw is not None:
            painter.save()
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            draw(painter, float(width), float(height), self.time)
            painter.restore()

    # --- points of light ------------------------------------------------------
    def _stars(self, p, w, h, t):
        p.setPen(Qt.NoPen)
        for x, y, size, phase in self.items:
            glow = 0.45 + 0.55 * math.sin(t * (0.6 + size) + phase * TAU)
            p.setBrush(self.color(self.text, 0.55, max(0.1, glow)))
            r = 0.7 + size * 1.4
            p.drawEllipse(QPointF(x * w, y * h), r, r)

    def _sparkles(self, p, w, h, t):
        p.setPen(Qt.NoPen)
        for i, (x, y, size, phase) in enumerate(self.items):
            glow = max(0.0, math.sin(t * (0.5 + size * 0.7) + phase * TAU))
            if glow < 0.05:
                continue
            r = (5 + size * 9) * glow
            p.setBrush(self.color(self.colors[i % len(self.colors)], 0.55, glow))
            cx, cy = x * w, (y * h - t * 5 * (0.4 + size)) % h
            star = QtGui.QPainterPath(QPointF(cx, cy - r))
            for dx, dy in ((r, 0), (0, r), (-r, 0), (0, -r)):
                star.quadTo(QPointF(cx, cy), QPointF(cx + dx, cy + dy))
            p.drawPath(star)

    def _fireflies(self, p, w, h, t):
        p.setPen(Qt.NoPen)
        for x, y, size, phase in self.items:
            cx = (x + 0.05 * math.sin(t * 0.3 + phase * TAU)) * w
            cy = (y + 0.06 * math.cos(t * 0.25 + size * TAU)) * h
            glow = 0.25 + 0.75 * max(0.0, math.sin(t * (0.7 + size) + phase * 9))
            for radius, strength in ((9 + size * 6, 0.22), (2.2, 1.0)):
                p.setBrush(self.color(self.accent, 0.55, glow * strength))
                p.drawEllipse(QPointF(cx, cy), radius, radius)

    def _constellation(self, p, w, h, t):
        points = [((x + 0.03 * math.sin(t * 0.2 + a * TAU)) * w, (y + 0.03 * math.cos(t * 0.17 + b * TAU)) * h)
                  for x, y, a, b in self.items]
        limit = min(w, h) * 0.28
        for i, (x1, y1) in enumerate(points):
            for x2, y2 in points[i + 1:]:
                distance = math.hypot(x2 - x1, y2 - y1)
                if distance < limit:
                    p.setPen(QPen(self.color(self.accent, 0.30, 1 - distance / limit), 1))
                    p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        p.setPen(Qt.NoPen)
        p.setBrush(self.color(self.accent, 0.55))
        for x, y in points:
            p.drawEllipse(QPointF(x, y), 2, 2)

    # --- falling and rising -----------------------------------------------------
    def _fall(self, p, w, h, t, speed, shape):
        p.setPen(Qt.NoPen)
        for i, (x, y, size, phase) in enumerate(self.items):
            cy = ((y + t * speed * (0.5 + size)) % 1.12 - 0.06) * h
            cx = ((x + 0.035 * math.sin(t * 0.8 + phase * TAU) + t * 0.008) % 1.06 - 0.03) * w
            p.save()
            p.translate(cx, cy)
            p.rotate((t * 40 * (0.4 + phase) + phase * 360) % 360)
            shape(p, i, size, t * 1.3 + phase * TAU)
            p.restore()

    def _petals(self, p, w, h, t):
        def petal(p, i, size, turn):
            r = 6 + size * 8
            p.setBrush(self.color(self.colors[i % 2], 0.55, 0.9))
            path = QtGui.QPainterPath(QPointF(0, -r))
            flat = 0.35 + 0.35 * abs(math.cos(turn))
            path.cubicTo(r * flat * 2, -r * 0.3, r * flat, r, 0, r * 0.75)
            path.cubicTo(-r * flat, r, -r * flat * 2, -r * 0.3, 0, -r)
            p.drawPath(path)
        self._fall(p, w, h, t, 0.045, petal)

    def _leaves(self, p, w, h, t):
        def leaf(p, i, size, turn):
            r = 8 + size * 9
            p.setBrush(self.color(self.colors[i % len(self.colors)], 0.55, 0.85))
            path = QtGui.QPainterPath(QPointF(0, -r))
            bend = r * (0.3 + 0.35 * abs(math.cos(turn)))
            path.quadTo(QPointF(bend, 0), QPointF(0, r))
            path.quadTo(QPointF(-bend, 0), QPointF(0, -r))
            p.drawPath(path)
        self._fall(p, w, h, t, 0.055, leaf)

    def _confetti(self, p, w, h, t):
        def piece(p, i, size, turn):
            p.setBrush(self.color("#FFFFFF" if i % 2 else self.accent, 0.55))
            p.drawRect(QRectF(-5.5, -3.5, 11, 7 * max(0.15, abs(math.cos(turn)))))
        self._fall(p, w, h, t, 0.07, piece)

    def _snow(self, p, w, h, t):
        p.setPen(Qt.NoPen)
        for x, y, size, phase in self.items:
            cy = ((y + t * 0.035 * (0.4 + size)) % 1.04 - 0.02) * h
            cx = ((x + 0.02 * math.sin(t * 0.6 + phase * TAU)) % 1.0) * w
            p.setBrush(self.color("#FFFFFF", 0.55, 0.5 + size / 2) if self._alpha[("#FFFFFF", 0.55)] > 0.1
                       else self.color(self.accent, 0.30, 0.5 + size / 2))
            p.drawEllipse(QPointF(cx, cy), 1 + size * 2.4, 1 + size * 2.4)

    def _embers(self, p, w, h, t):
        p.setPen(Qt.NoPen)
        for i, (x, y, size, phase) in enumerate(self.items):
            rise = (y + t * 0.06 * (0.5 + size)) % 1.0
            cx = (x + 0.03 * math.sin(t + phase * TAU)) * w
            p.setBrush(self.color(self.colors[i % len(self.colors)], 0.55, 1 - rise))
            p.drawEllipse(QPointF(cx, h * (1 - rise)), 1.4 + size * 3, 1.4 + size * 3)

    def _bubbles(self, p, w, h, t):
        p.setBrush(Qt.NoBrush)
        for x, y, size, phase in self.items:
            rise = (y + t * 0.04 * (0.5 + size)) % 1.1
            r = 4 + size * 13
            center = QPointF((x + 0.02 * math.sin(t * 0.7 + phase * TAU)) * w, h * (1.05 - rise))
            p.setPen(QPen(self.color(self.accent, 0.55, 0.8), 1.2))
            p.drawEllipse(center, r, r)
            p.drawArc(QRectF(center.x() - r * 0.6, center.y() - r * 0.6, r * 1.2, r * 1.2), 100 * 16, 60 * 16)

    def _rain(self, p, w, h, t):
        p.setPen(QPen(self.color(self.accent, 0.30), 1.1))
        for x, y, size, _phase in self.items:
            cy = ((y + t * (0.5 + size * 0.5)) % 1.15 - 0.1) * h
            length = 10 + size * 16
            cx = x * w
            p.drawLine(QPointF(cx, cy), QPointF(cx - length * 0.18, cy + length))

    def _matrix(self, p, w, h, t):
        font = QtGui.QFont("Consolas", 10)
        font.setStyleHint(QtGui.QFont.Monospace)
        p.setFont(font)
        glyphs = "01<>/{}[]#$%&*+=:;?FILE"
        for x, y, size, phase in self.items:
            head = ((y + t * 0.09 * (0.5 + size)) % 1.5) * h
            cx = x * w
            tail = 12 + size * 18
            p.setPen(self.color(self.accent, 0.14, 0.8))
            p.drawLine(QPointF(cx, head - tail), QPointF(cx, head))
            for step in range(12):
                cy = head - step * 16
                if 0 < cy < h + 16:
                    index = int(phase * 97 + step * 7 + t * 3 * (step == 0)) % len(glyphs)
                    p.setPen(self.color(self.accent, 0.55, 1 - step / 13.0))
                    p.drawText(QPointF(cx, cy), glyphs[index])

    # --- graphic patterns ---------------------------------------------------------
    def _grid(self, p, w, h, t):
        horizon = h * 0.62
        p.setPen(QPen(self.color(self.accent, 0.30), 1.1))
        for i in range(-14, 15):
            p.drawLine(QPointF(w / 2 + i * w * 0.035, horizon), QPointF(w / 2 + i * w * 0.16, h))
        for i in range(10):
            depth = ((i + (t * 0.5) % 1.0) / 10.0) ** 2.2
            y = horizon + depth * (h - horizon)
            p.setPen(QPen(self.color(self.accent, 0.30, 0.3 + depth * 0.7), 1.1))
            p.drawLine(QPointF(0, y), QPointF(w, y))

    def _scan(self, p, w, h, t):
        p.setPen(QPen(self.color(self.accent, 0.14, 0.45), 1))
        for y in range(0, int(h), 5):
            p.drawLine(0, y, int(w), y)
        beam = (t * 0.12 % 1.2 - 0.1) * h
        gradient = QtGui.QLinearGradient(0, beam - 70, 0, beam)
        gradient.setColorAt(0, QColor(0, 0, 0, 0))
        gradient.setColorAt(1, self.color(self.colors[-2], 0.30))
        p.fillRect(QRectF(0, beam - 70, w, 70), gradient)
        cycle = t % 4.5
        if cycle < 0.28:
            burst = random.Random(int(t / 4.5) * 31 + int(cycle * 18))
            for _ in range(7):
                p.fillRect(QRectF(burst.random() * w, burst.random() * h, 40 + burst.random() * 200, 2 + burst.random() * 7),
                           self.color(self.colors[burst.randrange(len(self.colors))], 0.55))

    def _halftone(self, p, w, h, t):
        p.setPen(Qt.NoPen)
        p.setBrush(self.color(self.accent, 0.30))
        step = 26
        for row in range(int(h / step) + 2):
            y = row * step
            # Dots start right of the diagonal, so skip the empty part of the row.
            first = max(0, int((0.8 - y / h) * w / step) - 1)
            for column in range(first, int(w / step) + 2):
                x = column * step + (row % 2) * step / 2.0
                r = ((x / w + y / h) / 2.0 + 0.10 * math.sin(t * 0.7 + x * 0.006) - 0.5) * 19
                if r > 0.8:
                    r = min(11.0, r)
                    p.drawEllipse(QRectF(x - r, y - r, r * 2, r * 2))

    def _speedlines(self, p, w, h, t):
        for x, y, size, phase in self.items:
            length = (0.10 + size * 0.22) * w
            cx = ((x + t * (0.5 + size)) % 1.5 - 0.3) * w
            gradient = QtGui.QLinearGradient(cx, 0, cx + length, 0)
            gradient.setColorAt(0, QColor(0, 0, 0, 0))
            gradient.setColorAt(1, self.color(self.colors[int(phase * len(self.colors))], 0.55, 0.8))
            p.fillRect(QRectF(cx, y * h, length, 1.5 + size * 2), gradient)

    def _bolts(self, p, w, h, t):
        cycle = t % 3.6
        flash = max(0.0, 1 - cycle / 0.55)
        if flash <= 0:
            return
        shape = random.Random(int(t / 3.6) * 17)
        x, y = w * (0.3 + shape.random() * 0.65), 0.0
        path = QtGui.QPainterPath(QPointF(x, y))
        while y < h * 0.8:
            x += (shape.random() - 0.5) * 90
            y += 24 + shape.random() * 40
            path.lineTo(x, y)
        p.setBrush(Qt.NoBrush)
        for width, wanted in ((9, 0.14), (2.2, 0.55)):
            p.setPen(QPen(self.color(self.accent, wanted, flash), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(path)

    def _rays(self, p, w, h, t):
        p.setPen(Qt.NoPen)
        origin, reach = QPointF(w * 0.9, -h * 0.08), math.hypot(w, h) * 1.1
        for i in range(9):
            angle = math.radians(95 + i * 13 + 4 * math.sin(t * 0.25 + i))
            half = math.radians(2.0 + 1.4 * math.sin(t * 0.4 + i * 1.7))
            gradient = QtGui.QRadialGradient(origin, reach)
            gradient.setColorAt(0, self.color(self.accent, 0.30))
            gradient.setColorAt(1, QColor(0, 0, 0, 0))
            p.setBrush(gradient)
            p.drawPolygon(QtGui.QPolygonF([origin] + [
                QPointF(origin.x() + reach * math.cos(a), origin.y() + reach * math.sin(a))
                for a in (angle - half, angle + half)]))

    def _pulse(self, p, w, h, t):
        p.setBrush(Qt.NoBrush)
        center, reach = QPointF(w * 0.62, h * 0.55), math.hypot(w, h) * 0.6
        for i in range(4):
            grow = (t * 0.10 + i / 4.0) % 1.0
            p.setPen(QPen(self.color(self.accent, 0.30, 1 - grow), 2.0))
            p.drawEllipse(center, reach * grow, reach * grow)

    def _runes(self, p, w, h, t):
        p.setBrush(Qt.NoBrush)
        p.translate(w * 0.72, h * 0.58)
        base = min(w, h) * 0.42
        # Thinner tint, because these lines cross each other.
        p.setPen(QPen(self.color(self.accent, 0.30, 0.65), 1.4))
        for scale, turn, sides in ((1.0, 6, 0), (0.86, -9, 3), (0.86, -9, -3), (0.5, 14, 4), (0.36, -18, 0)):
            r = base * scale
            p.save()
            p.rotate(t * turn + (180 if sides < 0 else 0))
            if sides:
                p.drawPolygon(QtGui.QPolygonF([QPointF(r * math.cos(TAU * k / abs(sides)), r * math.sin(TAU * k / abs(sides)))
                                              for k in range(abs(sides))]))
            else:
                p.drawEllipse(QPointF(0, 0), r, r)
                for k in range(24):
                    p.rotate(15)
                    p.drawLine(QPointF(r * 0.94, 0), QPointF(r, 0))
            p.restore()

    def _waves(self, p, w, h, t):
        p.setPen(Qt.NoPen)
        for i in range(3):
            path = QtGui.QPainterPath(QPointF(0, h))
            base = h * (0.80 + i * 0.06)
            for step in range(33):
                x = w * step / 32.0
                y = base + math.sin(x * 0.008 + t * (0.5 + i * 0.22) + i * 2) * (15 - i * 3)
                path.lineTo(x, y)
            path.lineTo(w, h)
            p.setBrush(self.color(self.colors[i % len(self.colors)], 0.30, 0.75))
            p.drawPath(path)

    def _soft(self, p, center, rx, ry, color):
        gradient = QtGui.QRadialGradient(QPointF(0, 0), 1.0)
        gradient.setColorAt(0, color)
        clear = QColor(color)
        clear.setAlpha(0)
        gradient.setColorAt(1, clear)
        p.save()
        p.translate(center)
        p.scale(rx, ry)
        p.setBrush(gradient)
        p.drawEllipse(QPointF(0, 0), 1.0, 1.0)
        p.restore()

    def _clouds(self, p, w, h, t):
        p.setPen(Qt.NoPen)
        for x, y, size, phase in self.items:
            cx = ((x + t * 0.006 * (0.5 + size)) % 1.4 - 0.2) * w
            cy = (0.05 + y * 0.6) * h
            for dx, dy, scale in ((-0.7, 0.1, 0.7), (0, -0.12, 1.0), (0.75, 0.08, 0.75)):
                r = (55 + size * 60) * scale
                self._soft(p, QPointF(cx + dx * 70, cy + dy * 60), r * 1.5, r * 0.62, self.color("#FFFFFF", 0.55, 0.9))

    def _fog(self, p, w, h, t):
        p.setPen(Qt.NoPen)
        for i, (x, y, size, phase) in enumerate(self.items):
            cx = ((x + t * 0.010 * (0.4 + size)) % 1.5 - 0.25) * w
            cy = (0.35 + y * 0.65 + 0.03 * math.sin(t * 0.3 + phase * TAU)) * h
            self._soft(p, QPointF(cx, cy), w * (0.22 + size * 0.16), h * 0.15, self.color(self.colors[i % len(self.colors)], 0.30))

    def _hud(self, p, w, h, t):
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(self.color(self.accent, 0.14), 1))
        for x in range(0, int(w), 44):
            p.drawLine(x, 0, x, int(h))
        for y in range(0, int(h), 44):
            p.drawLine(0, y, int(w), y)
        center, r = QPointF(w * 0.80, h * 0.70), min(w, h) * 0.24
        for scale, turn, span in ((1.0, 20, 80), (0.8, -32, 120), (0.55, 45, 60)):
            p.setPen(QPen(self.color(self.accent, 0.30), 2.4))
            box = QRectF(center.x() - r * scale, center.y() - r * scale, r * scale * 2, r * scale * 2)
            for k in range(2):
                p.drawArc(box, int((t * turn + k * 180) * 16), span * 16)
        p.drawLine(center - QPointF(r * 0.25, 0), center + QPointF(r * 0.25, 0))
        p.drawLine(center - QPointF(0, r * 0.25), center + QPointF(0, r * 0.25))

    def _equalizer(self, p, w, h, t):
        p.setPen(Qt.NoPen)
        slot = w / float(len(self.items))
        for i, (_x, _y, size, phase) in enumerate(self.items):
            level = 0.5 + 0.5 * math.sin(t * (1.6 + size * 2) + phase * TAU)
            tall = h * (0.04 + 0.20 * level)
            gradient = QtGui.QLinearGradient(0, h - tall, 0, h)
            gradient.setColorAt(0, self.color(self.colors[i % 3], 0.55))
            gradient.setColorAt(1, self.color(self.accent, 0.14))
            p.setBrush(gradient)
            p.drawRoundedRect(QRectF(i * slot + slot * 0.18, h - tall, slot * 0.64, tall + 6), 3, 3)


class MotionClock(QtCore.QObject):
    """Drives one widget's scene and backs off when the PC is too slow."""
    INTERVALS = (42, 66, 110)

    def __init__(self, widget):
        super(MotionClock, self).__init__(widget)
        self.widget = widget
        self.level = 0
        self.stopped_slow = False
        self._slow = 0
        self._elapsed = QtCore.QElapsedTimer()
        self._timer = QtCore.QTimer(self)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.timeout.connect(self._tick)

    def set_running(self, running):
        if running and not self.stopped_slow:
            if not self._timer.isActive():
                self._elapsed.invalidate()
                self._timer.start(self.INTERVALS[self.level])
        else:
            self._timer.stop()

    def is_running(self):
        return self._timer.isActive()

    def note_gap(self, gap):
        """Ten late frames in a row step down; the slowest level then stops."""
        self._slow = self._slow + 1 if gap > self.INTERVALS[self.level] * 1.8 else max(0, self._slow - 1)
        if self._slow >= 10:
            self._slow = 0
            if self.level + 1 < len(self.INTERVALS):
                self.level += 1
                self._timer.setInterval(self.INTERVALS[self.level])
            else:
                self.stopped_slow = True
                self._timer.stop()

    def _tick(self):
        gap = self._elapsed.restart() if self._elapsed.isValid() else self._elapsed.start() or self._timer.interval()
        self.note_gap(gap)
        self.widget.advance(min(0.2, gap / 1000.0))


class TransitionOverlay(QtWidgets.QWidget):
    """Plays old -> new snapshots above a widget, then removes itself."""

    def __init__(self, parent, paint_back=None):
        super(TransitionOverlay, self).__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.paint_back = paint_back
        self.old = self.new = None
        self.style_name = "fade"
        self.progress = 1.0
        self.anim = QtCore.QVariantAnimation(self)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.valueChanged.connect(self._step)
        self.anim.finished.connect(self._finish)
        self.hide()

    def play(self, old, new, geometry, style="fade", duration=230):
        self.anim.stop()
        self.old, self.new = old, new
        self.style_name = style if style in TRANSITIONS else "fade"
        self.progress = 0.0
        self.setGeometry(geometry)
        self.anim.setEasingCurve(QtCore.QEasingCurve.Linear if self.style_name == "glitch" else QtCore.QEasingCurve.OutCubic)
        self.anim.setDuration(duration)
        self.show()
        self.raise_()
        self.anim.start()

    def _step(self, value):
        self.progress = float(value)
        self.update()

    def _finish(self):
        self.hide()
        self.old = self.new = None

    def paintEvent(self, event):
        if self.new is None:
            return
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, True)
        if self.paint_back is not None:
            self.paint_back(p, self.geometry().topLeft())
        t, w, h = self.progress, self.width(), self.height()
        full = QtCore.QRect(0, 0, w, h)
        name = self.style_name
        if name == "glitch":
            shift = random.Random(int(t * 9))
            source = self.old if t < 0.45 else self.new
            ratio = source.devicePixelRatioF()
            bands = 12
            for i in range(bands):
                top, bottom = h * i // bands, h * (i + 1) // bands
                dx = int((shift.random() - 0.5) * 70 * (1 - t)) if shift.random() < 0.6 else 0
                p.drawPixmap(QtCore.QRect(dx, top, w, bottom - top), source,
                             QtCore.QRect(0, int(top * ratio), source.width(), int((bottom - top) * ratio)))
            return
        if name == "wipe":
            p.drawPixmap(full, self.old)
            edge = QtGui.QPainterPath()
            x = t * (w + h * 0.35)
            edge.addPolygon(QtGui.QPolygonF([QPointF(0, 0), QPointF(x, 0), QPointF(x - h * 0.35, h), QPointF(0, h)]))
            p.setClipPath(edge)
            if self.paint_back is not None:
                self.paint_back(p, self.geometry().topLeft())
            p.drawPixmap(full, self.new)
            return
        p.setOpacity(max(0.0, 1 - t * 2.2))
        p.drawPixmap(full, self.old)
        p.setOpacity(t)
        if name == "slide":
            p.translate((1 - t) * 46, 0)
        elif name == "rise":
            p.translate(0, (1 - t) * 26)
        elif name == "zoom":
            scale = 0.965 + 0.035 * t
            p.translate(w / 2.0, h / 2.0)
            p.scale(scale, scale)
            p.translate(-w / 2.0, -h / 2.0)
        p.drawPixmap(full, self.new)


class NavPill(QtWidgets.QWidget):
    """Highlight that glides behind the active navigation button."""

    def __init__(self, parent, mark="left"):
        super(NavPill, self).__init__(parent)
        self.mark = mark  # side of the accent stripe: "left" or "bottom"
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.palette_tokens = {}
        self.radius = 9
        self.target = None
        self.anim = QtCore.QPropertyAnimation(self, b"geometry", self)
        self.anim.setDuration(240)
        self.anim.setEasingCurve(QtCore.QEasingCurve.OutCubic)
        self.lower()

    def set_look(self, palette, radius):
        from .donut_style import menu_move
        self.palette_tokens, self.radius = palette, radius
        move = menu_move(palette)
        self.anim.setDuration(max(120, min(420, move.ms)))
        self.anim.setEasingCurve(move.curve)
        self.update()

    def move_to(self, button, animate):
        if self.target is not None and self.target is not button:
            self.target.removeEventFilter(self)
        if self.target is not button:
            button.installEventFilter(self)
        self.target = button
        self.anim.stop()
        if animate and self.isVisible() and self.geometry().isValid():
            self.anim.setStartValue(self.geometry())
            self.anim.setEndValue(button.geometry())
            self.anim.start()
        else:
            self.setGeometry(button.geometry())

    def eventFilter(self, watched, event):
        if watched is self.target and event.type() in (QtCore.QEvent.Move, QtCore.QEvent.Resize):
            self.anim.stop()
            self.setGeometry(watched.geometry())
        return False

    def paintEvent(self, event):
        if not self.palette_tokens:
            return
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.palette_tokens["accentSoft"]))
        p.drawRoundedRect(QRectF(self.rect()), self.radius, self.radius)
        p.setBrush(QColor(self.palette_tokens["accent"]))
        if self.mark == "left":
            stripe = QRectF(3, self.height() * 0.28, 3.5, self.height() * 0.44)
        else:
            stripe = QRectF(self.width() * 0.3, self.height() - 3.5, self.width() * 0.4, 3.0)
        p.drawRoundedRect(stripe, 1.5, 1.5)


class ActionTile(QtWidgets.QAbstractButton):
    """Quick action with an animated hover. Files can be dropped straight onto it."""
    files_dropped = QtCore.pyqtSignal(list)

    def __init__(self, icon_name, text, palette, radius=12, parent=None, note=""):
        super(ActionTile, self).__init__(parent)
        self.note = note
        self.setAccessibleDescription(note)
        self.icon_name = icon_name
        self.palette_tokens = palette
        self.radius = radius
        self.animate = True
        self._hover = 0.0
        self.setText(text)
        self.setAccessibleName(text)
        self.setToolTip(text)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.setAcceptDrops(True)
        self.setMinimumSize(112, 62 if note else 50)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.anim = QtCore.QVariantAnimation(self)
        self.anim.setDuration(170)
        self.anim.valueChanged.connect(self._set_hover)

    def sizeHint(self):
        return QtCore.QSize(150, 62 if self.note else 50)

    def set_short(self, short):
        """A low window has no room for the second line."""
        self.note = "" if short else self.accessibleDescription()
        self.setMinimumHeight(50 if short else 62)
        self.updateGeometry()
        self.update()

    def set_look(self, palette, radius, animate):
        self.palette_tokens, self.radius, self.animate = palette, radius, animate
        self.update()

    def _set_hover(self, value):
        self._hover = float(value)
        self.update()

    def _go(self, target):
        self.anim.stop()
        if not self.animate:
            self._set_hover(target)
            return
        self.anim.setStartValue(self._hover)
        self.anim.setEndValue(float(target))
        self.anim.start()

    def enterEvent(self, event):
        self._go(1.0)

    def leaveEvent(self, event):
        self._go(0.0)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._go(1.0)

    def dragLeaveEvent(self, event):
        self._go(0.0)

    def dropEvent(self, event):
        self._go(0.0)
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        event.acceptProposedAction()
        if paths:
            self.files_dropped.emit(paths)

    def paintEvent(self, event):
        from .icons import get_svg_pixmap
        from .theme_tokens import mix
        from .win7_compat import readable_color
        pal, t = self.palette_tokens, self._hover
        p = QtGui.QPainter(self)
        p.setRenderHints(QtGui.QPainter.Antialiasing | QtGui.QPainter.SmoothPixmapTransform)
        box = QRectF(self.rect()).adjusted(1.5, 1.5 + 1.5 * (1 - t) if self.animate else 1.5, -1.5, -1.5)
        if self.isDown():
            box.translate(0, 1)
        fill = mix(pal["accentSoft"], pal["surface"], t)
        shown = QColor(fill)
        shown.setAlphaF(0.80 + 0.20 * t if pal.get("glass") else 1.0)
        focus = self.hasFocus()
        p.setPen(QPen(QColor(pal.get("focus", pal["accent"]) if focus else mix(pal["accent"], pal["border"], t)), 2 if focus else 1.2))
        p.setBrush(shown)
        p.drawRoundedRect(box, self.radius, self.radius)
        note = self.note if self.width() >= 185 else ""  # A small window keeps only the name.
        side = 36.0 if note else 28.0
        badge = QRectF(box.left() + (11 if note else 8), box.center().y() - side / 2, side, side)
        gradient = QtGui.QLinearGradient(badge.topLeft(), badge.bottomRight())
        gradient.setColorAt(0, QColor(pal["accent"]).lighter(108))
        gradient.setColorAt(1, QColor(pal["accent"]).darker(108))
        p.setPen(Qt.NoPen)
        p.setBrush(gradient)
        p.drawRoundedRect(badge, 10 if note else 8, 10 if note else 8)
        glyph = 19 if note else 17
        icon = get_svg_pixmap(self.icon_name, pal["onAccent"], glyph)
        p.drawPixmap(QPointF(badge.center().x() - glyph / 2.0, badge.center().y() - glyph / 2.0), icon)
        p.setPen(QColor(readable_color(pal["text"], fill)))
        font = QtGui.QFont(self.font())
        font.setBold(True)
        p.setFont(font)
        area = QRectF(badge.right() + (11 if note else 8), box.top(), box.right() - badge.right() - 15, box.height())
        text = QtGui.QFontMetrics(font).elidedText(self.text(), Qt.ElideRight, int(area.width()))
        if not note:
            p.drawText(area, Qt.AlignVCenter | Qt.AlignLeft, text)
            return
        middle = box.center().y()
        p.drawText(QRectF(area.left(), box.top(), area.width(), middle - box.top() + 1), Qt.AlignBottom | Qt.AlignLeft, text)
        font.setBold(False)
        font.setPointSizeF(max(7.5, font.pointSizeF() - 1.2))
        p.setFont(font)
        p.setPen(QColor(readable_color(pal["textSecondary"], fill)))
        text = QtGui.QFontMetrics(font).elidedText(note, Qt.ElideRight, int(area.width()))
        p.drawText(QRectF(area.left(), middle + 1, area.width(), box.bottom() - middle), Qt.AlignTop | Qt.AlignLeft, text)
