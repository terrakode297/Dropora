# -*- coding: utf-8 -*-
"""
Other places for the main menu than the sidebar: a floating dock and a bar at the top.
Both only show the menu; the window decides what a click opens.
Strictly Python 3.8 compatible.
"""

import os

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal

from .donut_style import menu_move
from .icons import get_svg_icon, get_svg_pixmap
from .motion import NavPill
from .theme_tokens import mix
from .win7_compat import get_resource_path, readable_color

LAYOUTS = ("side", "dock", "top")
# Used by "follow the theme"; a theme file may name its own with "layout".
OF_GROUP = {"neon": "top", "elegant": "top", "anime": "dock", "season": "dock"}


def layout_of(palette):
    name = palette.get("layout")
    return name if name in LAYOUTS else OF_GROUP.get(palette.get("group"), "side")


class _DockButton(QtWidgets.QAbstractButton):
    TILE, GROW = 40, 13

    def __init__(self, dock, text, icon):
        super(_DockButton, self).__init__(dock)
        self.dock, self.icon_name = dock, icon
        self.setText(text)
        self.setAccessibleName(text)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.setFixedSize(self.TILE + self.GROW + 1, self.TILE + self.GROW + 10)
        self.size_now = 0.0

    def enterEvent(self, _event):
        self.dock.point_at(self)

    def leaveEvent(self, _event):
        self.dock.point_at(None)

    def focusInEvent(self, event):
        super(_DockButton, self).focusInEvent(event)
        self.dock.point_at(self)

    def focusOutEvent(self, event):
        super(_DockButton, self).focusOutEvent(event)
        self.dock.point_at(None)

    def paintEvent(self, _event):
        pal = self.dock.palette_tokens
        p = QtGui.QPainter(self)
        p.setRenderHints(QtGui.QPainter.Antialiasing | QtGui.QPainter.SmoothPixmapTransform)
        side = self.TILE + self.GROW * min(1.0, self.size_now)
        box = QRectF((self.width() - side) / 2.0, self.height() - 8 - side, side, side)
        on = self.isChecked()
        top, bottom = (mix("#FFFFFF", pal["accent"], 0.12), pal["accent"]) if on else (
            mix(pal["accent"], pal["surfaceAlt"], 0.16), pal["surfaceAlt"])
        shade = QtGui.QLinearGradient(box.topLeft(), box.bottomLeft())
        shade.setColorAt(0, QtGui.QColor(top))
        shade.setColorAt(1, QtGui.QColor(bottom))
        focused = self.hasFocus()
        p.setPen(QtGui.QPen(QtGui.QColor(pal["text"] if focused else pal["border"]), 2.0 if focused else 1.0))
        p.setBrush(shade)
        p.drawRoundedRect(box.adjusted(1, 1, -1, -1), side * 0.27, side * 0.27)
        glyph = int(round(side * 0.5))
        color = pal["onAccent"] if on else readable_color(pal["text"], pal["surfaceAlt"])
        p.drawPixmap(QPointF(box.center().x() - glyph / 2.0, box.center().y() - glyph / 2.0),
                     get_svg_pixmap(self.icon_name, color, glyph))
        if on:
            p.setPen(Qt.NoPen)
            p.setBrush(QtGui.QColor(pal["accent"]))
            p.drawEllipse(QPointF(self.width() / 2.0, self.height() - 3.5), 2.4, 2.4)


class DockBar(QtWidgets.QWidget):
    """Icons in a floating strip; the one under the pointer grows and shows its name."""
    chosen = pyqtSignal(int)
    LABEL = 24

    def __init__(self, items, palette):
        """items: [(name, page index, icon name)]"""
        super(DockBar, self).__init__()
        self.palette_tokens = palette
        self.animate = True
        self.buttons = {}
        self._goal, self._from, self._pointed = {}, {}, None
        row = QtWidgets.QHBoxLayout(self)
        row.setContentsMargins(14, self.LABEL + 2, 14, 16)
        row.setSpacing(3)
        row.addStretch()
        for text, page, icon in items:
            button = _DockButton(self, text, icon)
            button.clicked.connect(lambda _c=False, i=page: self._clicked(i))
            self.buttons[page] = button
            row.addWidget(button)
        self.update_button = QtWidgets.QPushButton()
        self.update_button.setObjectName("PrimaryBtn")
        self.update_button.hide()
        row.addSpacing(6)
        row.addWidget(self.update_button, 0, Qt.AlignVCenter)
        row.addStretch()
        self._motion = QtCore.QVariantAnimation(self)
        self._motion.setDuration(130)
        self._motion.setStartValue(0.0)
        self._motion.setEndValue(1.0)
        self._motion.valueChanged.connect(self._step)

    def point_at(self, button):
        """Grow ``button`` fully and its neighbours by half."""
        order = list(self.buttons.values())
        if button is None:
            button = next((b for b in order if b.underMouse() or b.hasFocus()), None)
        self._pointed = button
        at = order.index(button) if button is not None else None
        self._from = {b: b.size_now for b in order}
        self._goal = {b: 0.0 if at is None else max(0.0, 1.0 - 0.55 * abs(i - at)) for i, b in enumerate(order)}
        self._motion.stop()
        if self.animate:
            self._motion.start()
        else:
            self._step(1.0)
        self.update()

    def _clicked(self, page):
        """The icon ducks and comes back the way the theme moves."""
        self.chosen.emit(page)
        self.point_at(self.buttons[page])
        if self.animate:
            self._from[self.buttons[page]] = -0.45

    def _step(self, share):
        for button, goal in self._goal.items():
            button.size_now = self._from[button] + (goal - self._from[button]) * float(share)
            button.update()

    def set_current(self, page):
        for index, button in self.buttons.items():
            button.setChecked(index == page)
        self.update()

    def set_look(self, palette, animate):
        self.palette_tokens, self.animate = palette, animate
        move = menu_move(palette)
        self._motion.setDuration(max(90, move.hover_ms))
        self._motion.setEasingCurve(move.curve)
        self.update()

    def paintEvent(self, _event):
        pal = self.palette_tokens
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        shown = [b for b in self.buttons.values()]
        right = self.update_button.geometry().right() if self.update_button.isVisible() else shown[-1].geometry().right()
        plate = QRectF(shown[0].x() - 9, self.LABEL + 9, right - shown[0].x() + 18, self.height() - self.LABEL - 19)
        fill = QtGui.QColor(pal["surface"])
        fill.setAlphaF(0.78 if pal.get("glass") else 1.0)
        for spread, alpha in ((6, 10), (3, 16)):
            p.setPen(Qt.NoPen)
            p.setBrush(QtGui.QColor(0, 0, 0, alpha))
            p.drawRoundedRect(plate.adjusted(-spread / 2.0, 1, spread / 2.0, spread / 2.0), 21, 21)
        p.setPen(QtGui.QPen(QtGui.QColor(pal["border"]), 1.0))
        p.setBrush(fill)
        p.drawRoundedRect(plate, 19, 19)
        if self._pointed is not None:
            font = QtGui.QFont("Segoe UI", 9, QtGui.QFont.DemiBold)
            p.setFont(font)
            width = p.fontMetrics().horizontalAdvance(self._pointed.text()) + 22
            center = self._pointed.geometry().center().x()
            bubble = QRectF(min(max(2.0, center - width / 2.0), self.width() - width - 2.0), 0.5, width, self.LABEL - 3)
            p.setPen(QtGui.QPen(QtGui.QColor(pal["border"]), 1.0))
            p.setBrush(QtGui.QColor(pal["surfaceAlt"]))
            p.drawRoundedRect(bubble, 8, 8)
            p.setPen(QtGui.QColor(readable_color(pal["text"], pal["surfaceAlt"])))
            p.drawText(bubble, Qt.AlignCenter, self._pointed.text())


class TopBar(QtWidgets.QFrame):
    """One row: icons with names, then only names, then icons and the name of the open page."""
    chosen = pyqtSignal(int)

    def __init__(self, items, palette):
        super(TopBar, self).__init__()
        self.setObjectName("NavTop")
        self.palette_tokens = palette
        self.pill = NavPill(self, "bottom")
        self.animate = True
        self.items = {page: (text, icon) for text, page, icon in items}
        self.current = items[0][1]
        row = QtWidgets.QHBoxLayout(self)
        row.setContentsMargins(20, 9, 20, 9)
        row.setSpacing(3)
        logo = QtWidgets.QLabel()
        ratio = max(1.0, self.devicePixelRatioF())
        pixmap = QtGui.QPixmap(get_resource_path(os.path.join("assets", "filee.png"))).scaled(
            int(28 * ratio), int(28 * ratio), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        pixmap.setDevicePixelRatio(ratio)
        logo.setPixmap(pixmap)
        logo.setToolTip("Dropora")
        row.addWidget(logo)
        row.addSpacing(8)
        self.buttons = {}
        for text, page, icon in items:
            button = QtWidgets.QPushButton()
            button.setObjectName("NavTab")
            button.setCheckable(True)
            button.setAutoDefault(False)
            button.setCursor(Qt.PointingHandCursor)
            button.setAccessibleName(text)
            button.setToolTip(text)
            button.setIconSize(QtCore.QSize(16, 16))
            button.clicked.connect(lambda _c=False, i=page: self.chosen.emit(i))
            self.buttons[page] = button
            row.addWidget(button)
        row.addStretch()
        self.update_button = QtWidgets.QPushButton()
        self.update_button.setObjectName("PrimaryBtn")
        self.update_button.hide()
        row.addWidget(self.update_button)
        self._fit()

    def _fit(self):
        metrics = QtGui.QFontMetrics(self.buttons[self.current].font())
        room = self.width() - 84 - (0 if self.update_button.isHidden() else self.update_button.sizeHint().width())
        names = sum(metrics.horizontalAdvance(text) + 26 for text, _icon in self.items.values())
        icons = room >= names + 23 * len(self.items) or room < names
        for page, button in self.buttons.items():
            text = self.items[page][0] if room >= names or page == self.current else ""
            button.setIconSize(QtCore.QSize(16, 16) if icons else QtCore.QSize(0, 0))
            button.setText(" " + text if icons and text else text)

    def resizeEvent(self, event):
        super(TopBar, self).resizeEvent(event)
        self._fit()

    def set_current(self, page):
        self.current = page
        self._tint()
        self._fit()
        self.layout().activate()
        self.pill.move_to(self.buttons[page], self.animate and self.isVisible())

    def _tint(self):
        pal = self.palette_tokens
        for page, button in self.buttons.items():
            button.setChecked(page == self.current)
            button.setIcon(get_svg_icon(self.items[page][1], readable_color(pal["accentStrong"], pal["accentSoft"])
                                        if page == self.current else pal["text"], 16))

    def set_look(self, palette, animate):
        self.palette_tokens, self.animate = palette, animate
        self.pill.set_look(palette, 9)
        self._tint()
        self._fit()


def layout_preview(name, palette, width=92, height=58, ratio=1.0):
    """Small picture of a window with the menu at the side, below or above."""
    image = QtGui.QPixmap(int(width * ratio), int(height * ratio))
    image.setDevicePixelRatio(ratio)
    image.fill(Qt.transparent)
    p = QtGui.QPainter(image)
    p.setRenderHint(QtGui.QPainter.Antialiasing, True)
    p.setPen(QtGui.QPen(QtGui.QColor(palette["border"]), 1.0))
    p.setBrush(QtGui.QColor(palette["page"]))
    p.drawRoundedRect(QRectF(1, 1, width - 2, height - 2), 7, 7)
    p.setPen(Qt.NoPen)

    def block(x, y, w, h, color, radius=2.5):
        p.setBrush(QtGui.QColor(palette[color]))
        p.drawRoundedRect(QRectF(x, y, w, h), radius, radius)
    if name == "side":
        for row in range(5):
            block(7, 9 + row * 9, 16, 4, "accent" if row == 0 else "textSecondary")
        block(30, 9, 54, 17, "surfaceAlt")
        block(30, 31, 25, 17, "surfaceAlt")
        block(59, 31, 25, 17, "surfaceAlt")
    elif name == "top":
        for column in range(5):
            block(8 + column * 15.5, 8, 12, 4, "accent" if column == 0 else "textSecondary")
        block(8, 19, 76, 14, "surfaceAlt")
        block(8, 37, 36, 13, "surfaceAlt")
        block(48, 37, 36, 13, "surfaceAlt")
    else:
        block(8, 8, 76, 12, "surfaceAlt")
        block(8, 24, 36, 11, "surfaceAlt")
        block(48, 24, 36, 11, "surfaceAlt")
        block(19, 40, 54, 13, "hover", 5)
        for column in range(5):
            block(23 + column * 9.7, 43, 7, 7, "accent" if column == 0 else "textSecondary", 2)
    p.end()
    return image
