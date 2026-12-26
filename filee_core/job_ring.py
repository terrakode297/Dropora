# -*- coding: utf-8 -*-
"""The small ring that reports a job: percent, then a check mark, then it is gone.

It opens where the Donut Menu was, never takes the focus and needs no click to go away. A job that
takes longer moves aside to the corner of the screen. Clicking the ring cancels the job. What was
saved, or why it failed, is told by the toast card.
"""

import math
import time

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import QPointF, QRectF, Qt

from .donut_style import look_name, look_of, menu_move
from .win7_compat import is_dwm_aero_enabled


def _luminance(color):
    parts = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in color.getRgbF()[:3]]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


# How each look draws its ring: width of the line, number of pieces (0 = one line), gap in degrees.
RINGS = {
    "glass": (6.0, 0, 0.0),
    "neon": (4.0, 24, 6.0),
    "bold": (9.0, 8, 7.0),
    "bubble": (7.0, 14, None),   # None: dots
    "elegant": (2.4, 0, 0.0),
    "soft": (8.0, 5, 20.0),
    "flat": (5.0, 0, 0.0),
}


class JobRing(QtWidgets.QWidget):
    SIZE = 116
    PLATE = 43.0
    RADIUS = 34.0
    ASIDE_AFTER_MS = 4000
    HOLD_MS = {"success": 1000, "failed": 1500, "cancelled": 900}
    FADE_MS = 240.0

    def __init__(self, palette, language="id", cancel_callback=None):
        super(JobRing, self).__init__(None)
        self.palette = dict(palette or {})
        self.language = "en" if str(language).lower() == "en" else "id"
        self.cancel_callback = cancel_callback
        self.reduce_animations = False
        self.ring_style = "arc"
        self.state = "idle"      # idle, working, success, failed, cancelled
        self.value = 0           # what the job reported
        self.count = 1
        self._shown = 0.0        # what is drawn; runs after the value
        self._enter = 1.0
        self._mark = 0.0
        self._opacity = 1.0
        self._result = ""        # known, but the ring is still filling up
        self._cancel_requested = False
        self._armed_at = 0.0
        self._glide_from = self._glide_to = None
        self._glide = 1.0

        self.setFixedSize(self.SIZE, self.SIZE)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        if is_dwm_aero_enabled():
            self.setAttribute(Qt.WA_TranslucentBackground, True)
        else:
            inset = int(self.SIZE / 2.0 - self.PLATE)
            self.setMask(QtGui.QRegion(inset, inset, self.SIZE - 2 * inset, self.SIZE - 2 * inset, QtGui.QRegion.Ellipse))

        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._clock = QtCore.QElapsedTimer()
        self._aside = QtCore.QTimer(self)
        self._aside.setSingleShot(True)
        self._aside.timeout.connect(self._move_aside)
        self._hold = QtCore.QTimer(self)
        self._hold.setSingleShot(True)
        self._hold.timeout.connect(self._leave)
        self._leaving = False

    def set_look(self, palette, language, reduce_animations, ring_style):
        self.palette = dict(palette or {})
        self.language = "en" if str(language).lower() == "en" else "id"
        self.reduce_animations = bool(reduce_animations)
        self.ring_style = "ticks" if str(ring_style).lower() == "ticks" else "arc"
        self.update()

    # ---- the job -------------------------------------------------------
    def begin(self, count, center):
        self._hold.stop()
        self._timer.stop()
        self.state, self.value, self.count = "working", 0, max(1, int(count or 1))
        self._shown, self._mark, self._opacity = 0.0, 0.0, 1.0
        self._result, self._leaving, self._cancel_requested = "", False, False
        self._glide, self._glide_to = 1.0, None
        self._enter = 1.0 if self.reduce_animations else 0.0
        # The click that chose the action may be a double click; it must not cancel the job.
        self._armed_at = time.monotonic() + 0.6
        en = self.language == "en"
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Click to cancel" if en else "Klik untuk membatalkan")
        self.setAccessibleName("Job progress" if en else "Progres proses")
        self.setWindowOpacity(1.0)
        self.move(self._inside(center))
        self.show()
        self.raise_()
        self._aside.start(self.ASIDE_AFTER_MS)
        self._run()

    def update_progress(self, percent, _message=""):
        if self.state == "working" and not self._result:
            self.value = max(self.value, min(100, int(percent)))
            if self.reduce_animations:
                self._shown = float(self.value)
                self.update()
            else:
                self._run()

    def finish(self, success, cancelled=False):
        self._aside.stop()
        if self.state != "working":
            return
        self._result = "success" if success else "cancelled" if cancelled else "failed"
        self.unsetCursor()
        self.setToolTip("")
        if success:
            self.value = 100
        if self.reduce_animations or not success:
            self._show_result()
        else:
            self._run()

    def _show_result(self):
        self.state, self._result = self._result, ""
        self._shown = float(self.value)
        self._mark = 1.0 if self.reduce_animations else 0.0
        self._hold.start(self.HOLD_MS[self.state])
        self.update()
        self._run()

    def _leave(self):
        if self.reduce_animations:
            self._gone()
        else:
            self._leaving = True
            self._run()

    def _gone(self):
        self._timer.stop()
        self._leaving = False
        self.state = "idle"
        self.hide()

    # ---- place ---------------------------------------------------------
    def _screen(self, point):
        screen = QtWidgets.QApplication.screenAt(point) or QtWidgets.QApplication.primaryScreen()
        return screen.availableGeometry()

    def _inside(self, center):
        area = self._screen(center)
        x = max(area.left(), min(area.right() - self.width(), center.x() - self.width() // 2))
        y = max(area.top(), min(area.bottom() - self.height(), center.y() - self.height() // 2))
        return QtCore.QPoint(x, y)

    def _move_aside(self):
        """To the lower right, above the place of the toast card."""
        if self.state != "working" or not self.isVisible():
            return
        self._aside.stop()
        area = self._screen(self.geometry().center())
        goal = QtCore.QPoint(area.right() - self.width() - 8, area.bottom() - self.height() - 150)
        if self.reduce_animations:
            self.move(goal)
        else:
            self._glide_from, self._glide_to, self._glide = self.pos(), goal, 0.0
            self._run()

    def event(self, event):
        # A dialog opened: do not lie on top of it.
        if event.type() == QtCore.QEvent.WindowBlocked:
            QtCore.QTimer.singleShot(0, self._move_aside)
        return super(JobRing, self).event(event)

    def mousePressEvent(self, event):
        event.accept()
        away = math.hypot(event.x() - self.width() / 2.0, event.y() - self.height() / 2.0)
        if (event.button() == Qt.LeftButton and away <= self.PLATE and self.state == "working" and not self._result
                and not self._cancel_requested and time.monotonic() >= self._armed_at):
            self._cancel_requested = True
            self.update()
            if callable(self.cancel_callback):
                self.cancel_callback()

    def enterEvent(self, event):
        self.update()
        super(JobRing, self).enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super(JobRing, self).leaveEvent(event)

    # ---- drawing -------------------------------------------------------
    def _run(self):
        if not self._timer.isActive():
            self._clock.start()
            self._timer.start()

    def _tick(self):
        step = float(max(1, min(48, self._clock.restart())))
        move = menu_move(self.palette)
        busy = False
        if self._enter < 1.0:
            self._enter = min(1.0, self._enter + step / max(160.0, move.ms))
            busy = True
        if self.state == "working":
            if self._shown < self.value:
                # The last stretch is quick but visible, also for a job of a few milliseconds.
                self._shown = min(float(self.value), self._shown + max(0.12, (self.value - self._shown) / 140.0) * step)
                busy = True
            if self._result and self._shown >= self.value:
                self._show_result()
                return
        elif self._mark < 1.0:
            self._mark = min(1.0, self._mark + step / 320.0)
            busy = True
        if self._glide < 1.0:
            self._glide = min(1.0, self._glide + step / 420.0)
            share = QtCore.QEasingCurve(QtCore.QEasingCurve.InOutCubic).valueForProgress(self._glide)
            self.move(self._glide_from + (self._glide_to - self._glide_from) * share)
            busy = True
        if self._leaving:
            self._opacity = max(0.0, self._opacity - step / self.FADE_MS)
            if self._opacity <= 0.0:
                self._gone()
                return
            busy = True
        if not busy:
            self._timer.stop()
        self.update()

    def _color(self, key, fallback):
        return QtGui.QColor(self.palette.get(key, fallback))

    def paintEvent(self, _event):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        move = menu_move(self.palette)
        middle = self.SIZE / 2.0
        entered = QtCore.QEasingCurve(move.curve).valueForProgress(self._enter)
        p.setOpacity(self._opacity * min(1.0, self._enter * 2.0))
        p.translate(middle, middle)
        scale = (0.6 + 0.4 * entered) * (0.9 + 0.1 * self._opacity)
        p.scale(scale, scale)

        surface = self._color("surface", "#262624")
        done = self.state in self.HOLD_MS
        tone = {"success": self._color("success", "#2ECC71"), "failed": self._color("danger", "#EF4444"),
                "cancelled": self._color("textSecondary", "#AEACA4")}.get(self.state, self._color("accent", "#7F77DD"))
        glows = bool(look_of(self.palette).glow)
        p.setPen(Qt.NoPen)
        for ring in range(6):
            shade = QtGui.QColor(tone if glows else Qt.black)
            shade.setAlpha(9 + ring * (8 if glows else 5))
            p.setBrush(shade)
            grow = 12 - 2 * ring
            p.drawEllipse(QPointF(0, 0 if glows else 2), self.PLATE + grow, self.PLATE + grow)
        p.setBrush(surface)
        p.setPen(QtGui.QPen(self._color("border", "#454542"), 1.0))
        p.drawEllipse(QPointF(0, 0), self.PLATE, self.PLATE)

        if done:
            self._paint_result(p, tone)
        else:
            self._paint_progress(p, tone)
        p.end()

    def _paint_progress(self, p, tone):
        track = self._color("border", "#454542")
        share = max(0.0, min(1.0, self._shown / 100.0))
        if self.ring_style == "ticks":
            ticks = 48
            lit = int(round(ticks * share))
            for index in range(ticks):
                angle = math.radians(index * 360.0 / ticks - 90.0)
                p.setPen(QtGui.QPen(tone if index < lit else track, 2.0, Qt.SolidLine, Qt.RoundCap))
                x, y = math.cos(angle), math.sin(angle)
                p.drawLine(QPointF(x * (self.RADIUS - 2), y * (self.RADIUS - 2)),
                           QPointF(x * (self.RADIUS + 3), y * (self.RADIUS + 3)))
        else:
            self._paint_ring(p, tone, track, share)
        p.setPen(self._color("text", "#F1EFE8"))
        font = QtGui.QFont("Segoe UI")
        if self.underMouse() and not self._cancel_requested and not self._result and time.monotonic() >= self._armed_at:
            p.setPen(QtGui.QPen(self._color("text", "#F1EFE8"), 3.0, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(-8, -8), QPointF(8, 8))
            p.drawLine(QPointF(8, -8), QPointF(-8, 8))
            return
        font.setPixelSize(17)
        font.setBold(True)
        p.setFont(font)
        text = "..." if self._cancel_requested else "{0}%".format(int(self._shown))
        many = self.count > 1
        p.drawText(QRectF(-30, -17 if many else -12, 60, 24), Qt.AlignCenter, text)
        if many:
            font.setPixelSize(11)
            font.setBold(False)
            p.setFont(font)
            p.setPen(self._color("textSecondary", "#AEACA4"))
            files = "{0} files" if self.language == "en" else "{0} file"
            p.drawText(QRectF(-30, 4, 60, 15), Qt.AlignCenter, files.format(self.count))

    def _paint_ring(self, p, tone, track, share):
        width, pieces, gap = RINGS[look_name(self.palette)]
        box = QRectF(-self.RADIUS, -self.RADIUS, 2 * self.RADIUS, 2 * self.RADIUS)
        p.setBrush(Qt.NoBrush)
        if not pieces:
            p.setPen(QtGui.QPen(track, width))
            p.drawEllipse(box)
            if share > 0.0:
                p.setPen(QtGui.QPen(tone, width, Qt.SolidLine, Qt.RoundCap))
                p.drawArc(box, 90 * 16, int(-360 * 16 * share))
            return
        part = 360.0 / pieces
        for index in range(pieces):
            filled = max(0.0, min(1.0, share * pieces - index))
            if gap is None:
                angle = math.radians((index + 0.5) * part - 90.0)
                spot = QPointF(self.RADIUS * math.cos(angle), self.RADIUS * math.sin(angle))
                p.setPen(Qt.NoPen)
                p.setBrush(track)
                p.drawEllipse(spot, width * 0.36, width * 0.36)
                if filled > 0.0:
                    p.setBrush(tone)
                    size = width * (0.36 + 0.34 * filled)
                    p.drawEllipse(spot, size, size)
                continue
            cap = Qt.RoundCap if gap > 10.0 else Qt.FlatCap
            start = 90.0 - index * part - gap / 2.0
            p.setPen(QtGui.QPen(track, width, Qt.SolidLine, cap))
            p.drawArc(box, int(start * 16), int(-(part - gap) * 16))
            if filled > 0.0:
                p.setPen(QtGui.QPen(tone, width, Qt.SolidLine, cap))
                p.drawArc(box, int(start * 16), int(-(part - gap) * filled * 16))

    def _paint_result(self, p, tone):
        """The ring closes to a disc and the mark is drawn like a pen stroke."""
        filled = min(1.0, self._mark * 2.2)
        grown = QtCore.QEasingCurve(QtCore.QEasingCurve.OutBack).valueForProgress(filled)
        p.setPen(Qt.NoPen)
        p.setBrush(tone)
        radius = (self.RADIUS + 3.0) * (0.55 + 0.45 * grown)
        p.drawEllipse(QPointF(0, 0), radius, radius)
        light = _luminance(tone)
        ink = QtGui.QColor("#FFFFFF" if 1.05 / (light + 0.05) >= (light + 0.05) / 0.05 else "#101014")
        drawn = max(0.0, min(1.0, (self._mark - 0.3) / 0.6))
        p.setPen(QtGui.QPen(ink, 5.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        lines = {"success": [[(-14, 1), (-4, 11), (15, -10)]],
                 "failed": [[(-10, -10), (10, 10)], [(10, -10), (-10, 10)]],
                 "cancelled": [[(-12, 0), (12, 0)]]}[self.state]
        for line in lines:
            points = [QPointF(*point) for point in line]
            lengths = [math.hypot(b.x() - a.x(), b.y() - a.y()) for a, b in zip(points, points[1:])]
            left = drawn * sum(lengths)
            if left <= 0.0:
                continue
            path = QtGui.QPainterPath(points[0])
            for a, b, length in zip(points, points[1:], lengths):
                part = min(1.0, left / length)
                path.lineTo(a + (b - a) * part)
                left -= length
                if left <= 0.0:
                    break
            p.drawPath(path)
