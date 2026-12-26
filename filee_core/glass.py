# -*- coding: utf-8 -*-
"""
Frosted glass for PyQt5 widgets.

Qt Widgets has no ``backdrop-filter``. The ambient backdrop is therefore rendered
once as an already blurred, low-resolution image, and panels are painted over it
with translucent colors. Blurring an already smooth backdrop again would not change
it, so the result matches a live blur while costing one scaled image per repaint.
It needs no window transparency, so it also works in Windows 7 Basic/Classic.
"""

import math

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt

from .motion import MotionClock, Scene
from .win7_compat import active_theme_palette, style_title_bar

_BASE_W, _BASE_H = 160, 100
DRIFT_PHASES = 12     # samples used to bound the colors of the moving backdrop
_base_cache = {}
_noise = None


def _blobs(palette):
    return palette.get("ambient") if palette.get("glass") else None


def _draw_backdrop(palette, phase):
    image = QtGui.QImage(_BASE_W, _BASE_H, QtGui.QImage.Format_RGB32)
    image.fill(QtGui.QColor(palette["page"]))
    painter = QtGui.QPainter(image)
    painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
    for index, (color, x, y, radius, alpha) in enumerate(_blobs(palette) or ()):
        if phase is not None:
            angle = 2 * math.pi * (phase + index / 3.0)
            x, y = x + 0.09 * math.sin(angle), y + 0.08 * math.cos(angle)
        center = QtCore.QPointF(x * _BASE_W, y * _BASE_H)
        gradient = QtGui.QRadialGradient(center, radius * _BASE_W)
        # Cosine-like falloff, as produced by a wide Gaussian blur.
        for stop, weight in ((0.0, 1.0), (0.25, 0.85), (0.5, 0.5), (0.75, 0.15), (1.0, 0.0)):
            tint = QtGui.QColor(color)
            tint.setAlphaF(max(0.0, min(1.0, alpha * weight)))
            gradient.setColorAt(stop, tint)
        painter.fillRect(image.rect(), gradient)
    painter.end()
    return image


def ambient_image(palette, phase=None):
    """
    Low-resolution blurred backdrop: soft color fields on the page color. ``phase``
    (0-1) moves the fields along a slow loop; None is the resting picture.
    """
    if phase is not None:
        return _draw_backdrop(palette, phase)
    key = (palette["page"], tuple(tuple(b) for b in _blobs(palette) or ()))
    image = _base_cache.get(key)
    if image is None:
        image = _draw_backdrop(palette, None)
        if len(_base_cache) > 80:
            _base_cache.clear()
        _base_cache[key] = image
    return image


def _noise_tile():
    """Very faint grain that hides banding in the wide gradients."""
    global _noise
    if _noise is None:
        size = 96
        image = QtGui.QImage(size, size, QtGui.QImage.Format_ARGB32)
        value = 12345
        for y in range(size):
            for x in range(size):
                value = (value * 1103515245 + 12345) & 0x7FFFFFFF
                shade = 255 if (value >> 16) & 1 else 0
                image.setPixel(x, y, QtGui.qRgba(shade, shade, shade, (value >> 20) % 6))
        _noise = QtGui.QPixmap.fromImage(image)
    return _noise


def paint_ambient(widget, painter, palette=None, image=None):
    palette = palette or active_theme_palette()
    if not _blobs(palette):
        painter.fillRect(widget.rect(), QtGui.QColor(palette["page"]))
        return
    painter.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, True)
    painter.drawImage(widget.rect(), image or ambient_image(palette))
    painter.drawTiledPixmap(widget.rect(), _noise_tile())


class AmbientWidget(QtWidgets.QWidget):
    """Root widget that paints the active theme's backdrop and its animation."""
    DRIFT_SECONDS = 48.0

    def __init__(self, parent=None):
        super(AmbientWidget, self).__init__(parent)
        self.setObjectName("AmbientRoot")
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self.palette_tokens = None
        self.scene = None
        self.enabled = False
        self.paused = False
        self._image = None
        self._image_age = 0.0
        self.clock = MotionClock(self)

    def set_theme(self, palette, animate):
        previous = self.scene.time if self.scene is not None else 0.0
        self.palette_tokens = palette
        self.scene = Scene(palette)
        self.scene.time = previous
        self.enabled = bool(animate) and (self.scene.animated or bool(_blobs(palette)))
        self._image = None
        self.sync()
        self.update()
        if self.isVisible():
            style_title_bar(self.window(), palette)

    def set_paused(self, paused):
        """Give the CPU to a running job."""
        self.paused = bool(paused)
        self.sync()

    def sync(self):
        window = self.window()
        self.clock.set_running(self.enabled and not self.paused and self.isVisible()
                               and window.isActiveWindow() and not window.isMinimized())

    def showEvent(self, event):
        super(AmbientWidget, self).showEvent(event)
        self.window().installEventFilter(self)
        self.sync()
        dress_window(self.window(), self.palette_tokens)

    def hideEvent(self, event):
        super(AmbientWidget, self).hideEvent(event)
        self.clock.set_running(False)

    def eventFilter(self, watched, event):
        if event.type() in (QtCore.QEvent.WindowActivate, QtCore.QEvent.WindowDeactivate, QtCore.QEvent.WindowStateChange):
            QtCore.QTimer.singleShot(0, self.sync)
        return False

    def advance(self, seconds):
        if self.scene is None:
            return
        self.scene.time += seconds
        self._image_age += seconds
        if _blobs(self.palette_tokens) and (self._image is None or self._image_age > 0.12):
            self._image_age = 0.0
            self._image = ambient_image(self.palette_tokens, (self.scene.time / self.DRIFT_SECONDS) % 1.0)
        self.update()

    def paint_backdrop(self, painter, offset=None):
        """Paint the backdrop, shifted for a child widget placed at ``offset``."""
        painter.save()
        if offset is not None:
            painter.translate(-offset.x(), -offset.y())
        paint_ambient(self, painter, self.palette_tokens, self._image)
        if self.scene is not None and self.enabled:
            self.scene.paint(painter, self.width(), self.height())
        painter.restore()

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setClipRect(event.rect())
        self.paint_backdrop(painter)
        painter.end()


def dress_window(window, palette=None):
    """Theme the title bar and give drop-down lists rows that are easy to hit."""
    style_title_bar(window, palette or active_theme_palette())
    for combo in window.findChildren(QtWidgets.QComboBox):
        if not isinstance(combo.itemDelegate(), QtWidgets.QStyledItemDelegate):
            combo.setItemDelegate(QtWidgets.QStyledItemDelegate(combo))


class _AmbientFilter(QtCore.QObject):
    def eventFilter(self, widget, event):
        if event.type() == QtCore.QEvent.Paint:
            painter = QtGui.QPainter(widget)
            paint_ambient(widget, painter)
            painter.end()
        elif event.type() == QtCore.QEvent.Show:
            dress_window(widget)
        return False


def install_ambient(dialog):
    """Paint the backdrop behind a dialog's own widgets."""
    dialog.setProperty("ambient", "true")
    ambient_filter = _AmbientFilter(dialog)
    dialog.installEventFilter(ambient_filter)
    return ambient_filter
