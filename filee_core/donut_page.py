# -*- coding: utf-8 -*-
"""
Donut menu page: pick a file type, see its real menu, and switch actions on or off.
The page changes nothing by itself; it emits ``disabled_changed`` with the new list.
Strictly Python 3.8 compatible.
"""

import math
import os

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt, pyqtSignal

from .donut_menu import capsule_center, capsule_path, capsule_width
from .donut_style import hub_color, hub_text, icon_color, ink, look_of, paint_capsule, paint_rim, shape_of
from .icons import get_svg_icon, get_svg_pixmap
from .profiles import classify_files_chapters
from .theme_tokens import mix
from .widgets import ElidedLabel, FlowLayout
from .win7_compat import readable_color

_ID, _CHAPTER, _COLOR, _SUB = (Qt.UserRole + i for i in range(4))


def _accent_text(palette):
    return readable_color(palette["accentStrong"], palette["surface"])


class MenuPreview(QtWidgets.QWidget):
    """The categories as the donut shows them. A click selects one."""
    chapter_clicked = pyqtSignal(str)

    def __init__(self, palette):
        super(MenuPreview, self).__init__()
        self.palette_tokens = palette
        self.title = ""
        self.chapters = []
        self.current = ""
        self._hover = -1
        self.setMinimumSize(236, 236)
        self.setMouseTracking(True)

    def set_data(self, title, chapters, current):
        self.title, self.chapters, self.current = title, chapters, current
        self._hover = -1
        self.update()

    def _radii(self):
        outer = min(self.width(), self.height(), 360) / 2.0 - 8.0
        return outer * 0.37, outer

    def _index_at(self, pos):
        inner, outer = self._radii()
        dx, dy = pos.x() - self.width() / 2.0, pos.y() - self.height() / 2.0
        if not self.chapters or not inner <= math.hypot(dx, dy) <= outer:
            return -1
        angle = (math.degrees(math.atan2(dy, dx)) + 90.0) % 360.0
        return int(angle // (360.0 / len(self.chapters))) % len(self.chapters)

    def mouseMoveEvent(self, event):
        index = self._index_at(event.pos())
        if index != self._hover:
            self._hover = index
            self.setCursor(Qt.PointingHandCursor if index >= 0 else Qt.ArrowCursor)
            self.setToolTip(self.chapters[index]["label"] if index >= 0 else "")
            self.update()

    def leaveEvent(self, _event):
        self._hover = -1
        self.update()

    def mouseReleaseEvent(self, event):
        index = self._index_at(event.pos())
        if event.button() == Qt.LeftButton and index >= 0:
            self.chapter_clicked.emit(self.chapters[index]["id"])

    def paintEvent(self, _event):
        pal = self.palette_tokens
        p = QtGui.QPainter(self)
        p.setRenderHints(QtGui.QPainter.Antialiasing | QtGui.QPainter.SmoothPixmapTransform)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        inner, outer = self._radii()
        count = len(self.chapters)
        gap, corner = (size * 0.75 for size in shape_of(look_of(pal), count))
        for i, chapter in enumerate(self.chapters):
            chosen, hovered = chapter["id"] == self.current, i == self._hover
            lit = 1.0 if chosen else 0.15 if hovered else 0.0
            fills = paint_capsule(p, capsule_path(count, i, inner, outer, gap, corner).translated(cx, cy), pal, lit)
            dx, dy = capsule_center(count, i, inner, outer)
            x, y = cx + dx, cy + dy
            icon = 22 if count <= 7 else 18
            p.drawPixmap(QtCore.QPointF(x - icon / 2.0, y - icon + 1), get_svg_pixmap(
chapter.get("icon", "file"), ink(icon_color(pal, chapter.get("color", pal["accent"]), lit), *fills).name(), icon))
            p.setPen(ink(mix(pal["onAccent"], pal["text"], lit), *fills))
            room = capsule_width(count, i, inner, outer, 5.0, 12.0, gap, corner)
            for size in (8, 7.5, 7, 6.5):
                font = QtGui.QFont("Segoe UI", 8, QtGui.QFont.DemiBold)
                font.setPointSizeF(size)
                metrics, lines = QtGui.QFontMetrics(font), [chapter["label"]]
                if metrics.horizontalAdvance(lines[0]) > room and " " in lines[0]:
                    words = lines[0].split(" ")
                    lines = min(([" ".join(words[:k]), " ".join(words[k:])] for k in range(1, len(words))),
                                key=lambda pair: max(metrics.horizontalAdvance(part) for part in pair))
                if max(metrics.horizontalAdvance(part) for part in lines) <= room:
                    break
            p.setFont(font)
            for row, part in enumerate(lines):
                p.drawText(QtCore.QRectF(x - 70, y + 3 + row * 12, 140, 18), Qt.AlignCenter,
                           metrics.elidedText(part, Qt.ElideRight, room))
        p.setPen(QtGui.QPen(QtGui.QColor(pal["border"]), 1.2))
        hub = hub_color(pal)
        p.setBrush(QtGui.QColor(hub))
        p.drawEllipse(QtCore.QPointF(cx, cy), inner - 5, inner - 5)
        paint_rim(p, QtCore.QPointF(cx, cy), inner - 8, outer + 4, pal)
        p.setPen(QtGui.QColor(hub_text(pal)))
        p.setFont(QtGui.QFont("Segoe UI", 9, QtGui.QFont.Bold))
        width = int((inner - 9) * 2)
        p.drawText(QtCore.QRectF(cx - width / 2.0, cy - 10, width, 20), Qt.AlignCenter,
                   p.fontMetrics().elidedText(self.title, Qt.ElideRight, width))


class _ActionDelegate(QtWidgets.QStyledItemDelegate):
    """Rows with a switch. One painter instead of hundreds of widgets, for old computers."""

    def __init__(self, page):
        super(_ActionDelegate, self).__init__(page)
        self.page = page

    def sizeHint(self, option, index):
        lines = option.fontMetrics.height()
        return QtCore.QSize(120, lines + (18 if index.data(_ID) else 22))

    def paint(self, p, option, index):
        pal = self.page.palette_tokens
        box = QtCore.QRectF(option.rect).adjusted(2, 1, -6, -1)
        p.save()
        p.setRenderHints(QtGui.QPainter.Antialiasing | QtGui.QPainter.SmoothPixmapTransform)
        font = QtGui.QFont(option.font)
        if not index.data(_ID):
            p.drawPixmap(QtCore.QPointF(box.left() + 8, box.bottom() - 24), get_svg_pixmap(
                index.data(_SUB), _accent_text(pal), 16))
            font.setBold(True)
            p.setFont(font)
            p.setPen(QtGui.QColor(_accent_text(pal)))
            p.drawText(box.adjusted(32, 0, 0, -5), Qt.AlignLeft | Qt.AlignBottom, index.data(Qt.DisplayRole))
            p.restore()
            return
        state = option.state
        if state & QtWidgets.QStyle.State_MouseOver:
            p.setPen(Qt.NoPen)
            p.setBrush(QtGui.QColor(pal["surfaceAlt"]))
            p.drawRoundedRect(box, 8, 8)
        if state & QtWidgets.QStyle.State_HasFocus:
            p.setPen(QtGui.QPen(QtGui.QColor(pal.get("focus", pal["accent"])), 1.8))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(box.adjusted(1, 1, -1, -1), 8, 8)
        on = index.data(Qt.CheckStateRole) == Qt.Checked
        track = QtCore.QRectF(box.right() - 44, box.center().y() - 9, 34, 18)
        p.setPen(QtGui.QPen(QtGui.QColor(pal["accent"] if on else pal["textSecondary"]), 1.4))
        p.setBrush(QtGui.QColor(pal["accent"]) if on else Qt.NoBrush)
        p.drawRoundedRect(track, 9, 9)
        p.setPen(Qt.NoPen)
        p.setBrush(QtGui.QColor(pal["onAccent"] if on else pal["textSecondary"]))
        p.drawEllipse(QtCore.QPointF(track.right() - 9 if on else track.left() + 9, track.center().y()), 5.5, 5.5)
        room = int(track.left() - box.left() - 44)
        metrics = QtGui.QFontMetrics(font)
        label, sub = index.data(Qt.DisplayRole), index.data(_SUB) or ""
        shown = metrics.elidedText(label, Qt.ElideRight, room)
        p.setFont(font)
        p.setPen(QtGui.QColor(pal["text"] if on else pal["textSecondary"]))
        p.drawText(box.adjusted(32, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, shown)
        left = metrics.horizontalAdvance(shown) + 10
        if sub and room - left > 40:
            font.setPointSizeF(max(7.5, font.pointSizeF() - 1))
            p.setFont(font)
            metrics = QtGui.QFontMetrics(font)
            p.setPen(QtGui.QColor(pal["textSecondary"]))
            p.drawText(box.adjusted(32 + left, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter,
                       metrics.elidedText(sub, Qt.ElideRight, room - left))
        p.restore()


class _ActionList(QtWidgets.QListWidget):
    toggled = pyqtSignal(str)

    def _flip(self, item):
        if item is not None and item.data(_ID):
            self.toggled.emit(item.data(_ID))

    def mouseReleaseEvent(self, event):
        item = self.itemAt(event.pos())
        super(_ActionList, self).mouseReleaseEvent(event)
        if event.button() == Qt.LeftButton:
            self._flip(item)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self._flip(self.currentItem())
        else:
            super(_ActionList, self).keyPressEvent(event)


class DonutPage(QtWidgets.QWidget):
    disabled_changed = pyqtSignal(list)

    def __init__(self, translate, palette, language, header, types):
        """types: [(name, extensions, sample file name, icon)]"""
        super(DonutPage, self).__init__()
        self._t, self.palette_tokens, self._language, self.types = translate, palette, language, types
        self.current = 0
        self._chapter = ""
        self._disabled, self._order = [], None

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)
        top = QtWidgets.QHBoxLayout()
        top.setSpacing(8)
        top.addLayout(header, 1)
        self.arrange_button = QtWidgets.QPushButton(" " + translate("tb_arrange"))
        self.look_button = QtWidgets.QPushButton(" " + translate("tb_edit_size").replace("&", "&&"))
        for button in (self.arrange_button, self.look_button):
            button.setCursor(Qt.PointingHandCursor)
            button.setAutoDefault(False)
            top.addWidget(button, 0, Qt.AlignTop)
        root.addLayout(top)

        chips = QtWidgets.QWidget()
        policy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Minimum)
        policy.setHeightForWidth(True)
        chips.setSizePolicy(policy)
        flow = FlowLayout(7)
        chips.setLayout(flow)
        self.chips = []
        group = QtWidgets.QButtonGroup(self)
        for index, (name, _exts, _sample, _icon) in enumerate(types):
            chip = QtWidgets.QPushButton(" " + name.replace("&", "&&"))
            chip.setObjectName("TypeChip")
            chip.setCheckable(True)
            chip.setAutoDefault(False)
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _c=False, i=index: self.select_type(i))
            group.addButton(chip)
            flow.addWidget(chip)
            self.chips.append(chip)
        root.addWidget(chips)

        body = QtWidgets.QHBoxLayout()
        body.setSpacing(14)
        left = QtWidgets.QFrame()
        left.setObjectName("Card")
        side = QtWidgets.QVBoxLayout(left)
        side.setContentsMargins(14, 14, 14, 12)
        side.setSpacing(8)
        caption = QtWidgets.QLabel(translate("dp_preview"))
        caption.setObjectName("SectionTitle")
        side.addWidget(caption)
        self.preview = MenuPreview(palette)
        self.preview.chapter_clicked.connect(self._toggle_chapter)
        side.addWidget(self.preview, 1)
        hint = QtWidgets.QLabel(translate("dp_hint"))
        hint.setObjectName("MutedText")
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignCenter)
        side.addWidget(hint)
        body.addWidget(left, 5)

        right = QtWidgets.QFrame()
        right.setObjectName("Card")
        col = QtWidgets.QVBoxLayout(right)
        col.setContentsMargins(14, 14, 10, 12)
        col.setSpacing(8)
        head = QtWidgets.QHBoxLayout()
        head.setSpacing(8)
        self.heading = QtWidgets.QLabel()
        self.heading.setObjectName("SectionTitle")
        head.addWidget(self.heading, 1)
        self.all_button = QtWidgets.QPushButton(translate("dp_all"))
        self.all_button.setObjectName("LinkBtn")
        self.all_button.setCursor(Qt.PointingHandCursor)
        self.all_button.clicked.connect(lambda: self._toggle_chapter(self._chapter))
        head.addWidget(self.all_button)
        col.addLayout(head)
        self.extensions = ElidedLabel("", Qt.ElideRight)
        self.extensions.setObjectName("MutedText")
        col.addWidget(self.extensions)
        self.search = QtWidgets.QLineEdit()
        self.search.setPlaceholderText(translate("dp_search"))
        self.search.setAccessibleName(translate("dp_search"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh)
        col.addWidget(self.search)
        self.list = _ActionList()
        self.list.setObjectName("PlainList")
        self.list.setAccessibleName(translate("nav_toolbar"))
        self.list.setMouseTracking(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QtWidgets.QAbstractItemView.ScrollPerPixel)
        self.list.setItemDelegate(_ActionDelegate(self))
        self.list.toggled.connect(self._toggle)
        col.addWidget(self.list, 1)
        body.addWidget(right, 6)
        root.addLayout(body, 1)
        self.update_palette(palette)

    def resizeEvent(self, event):
        super(DonutPage, self).resizeEvent(event)
        # A small window needs the room for the names.
        size = QtCore.QSize(15, 15) if self.width() >= 640 else QtCore.QSize(0, 0)
        for chip, (name, _exts, _sample, _icon) in zip(self.chips, self.types):
            chip.setIconSize(size)
            chip.setText((" " if size.width() else "") + name.replace("&", "&&"))

    def update_palette(self, palette):
        self.palette_tokens = self.preview.palette_tokens = palette
        self.arrange_button.setIcon(get_svg_icon("tune", palette["text"], 15))
        self.look_button.setIcon(get_svg_icon("donut", palette["text"], 15))
        self._paint_chips()
        self.preview.update()
        self.list.viewport().update()

    def _paint_chips(self):
        for index, chip in enumerate(self.chips):
            chip.setChecked(index == self.current)
            chip.setIcon(get_svg_icon(
                self.types[index][3],
                _accent_text(self.palette_tokens) if index == self.current else self.palette_tokens["textSecondary"], 15))

    def set_state(self, disabled, order):
        self._disabled, self._order = list(disabled or ()), order
        self.refresh()

    def select_type(self, index):
        self.current, self._chapter = index, ""
        self._paint_chips()
        self.search.clear()
        self.refresh()
        self.list.scrollToTop()

    def _toggle_chapter(self, chapter_id):
        self._chapter = "" if chapter_id == self._chapter else chapter_id
        self.refresh()
        self.list.scrollToTop()

    def _toggle(self, action):
        if action in self._disabled:
            self._disabled.remove(action)
        else:
            self._disabled.append(action)
        self.refresh()
        self.disabled_changed.emit(list(self._disabled))

    def _chapters(self, disabled):
        sample = self.types[self.current][2]
        stem, ext = os.path.splitext(sample)
        # Two files, so that "merge" is listed as well.
        return classify_files_chapters([sample, stem + "2" + ext], disabled_actions=disabled, assume_exists=True,
                                       language=self._language, order=self._order)[1]

    def refresh(self, *_args):
        name, extensions = self.types[self.current][:2]
        everything = self._chapters(())
        self.preview.set_data(name, self._chapters(self._disabled), self._chapter)
        chosen = next((c for c in everything if c["id"] == self._chapter), None)
        self.heading.setText(chosen["label"] if chosen else name)
        self.all_button.setVisible(chosen is not None)
        names = ", ".join(e.lstrip(".").upper() for e in extensions)
        self.extensions.set_full_text("{0}: {1}".format(self._t("dp_types").format(len(extensions)), names)
                                      if len(extensions) > 1 else names)
        self.extensions.setToolTip(" ".join(extensions))
        query = self.search.text().strip().lower()
        position = self.list.verticalScrollBar().value()
        current = self.list.currentItem().data(_ID) if self.list.currentItem() else None
        self.list.clear()
        for chapter in everything:
            if chosen is not None and chapter is not chosen:
                continue
            rows = [c for c in chapter.get("children", ())
                    if not query or query in (c["label"] + " " + c.get("sub", "") + " " + chapter["label"]).lower()]
            if not rows:
                continue
            if chosen is None:
                title = QtWidgets.QListWidgetItem(chapter["label"])
                title.setData(_SUB, chapter.get("icon", "file"))
                title.setFlags(Qt.ItemIsEnabled)
                self.list.addItem(title)
            for row in rows:
                item = QtWidgets.QListWidgetItem(row["label"])
                item.setData(_ID, row["id"])
                item.setData(_SUB, row.get("sub", ""))
                item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                on = row["id"] not in self._disabled
                item.setData(Qt.CheckStateRole, Qt.Checked if on else Qt.Unchecked)
                item.setData(Qt.AccessibleTextRole, "{0}, {1}".format(row["label"], self._t("dp_on" if on else "dp_off")))
                self.list.addItem(item)
                if row["id"] == current:
                    self.list.setCurrentItem(item)
        if not self.list.count():
            empty = QtWidgets.QListWidgetItem(self._t("home_no_match"))
            empty.setData(_SUB, "search")
            empty.setFlags(Qt.ItemIsEnabled)
            self.list.addItem(empty)
        self.list.verticalScrollBar().setValue(position)
