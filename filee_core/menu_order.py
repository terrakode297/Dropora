# -*- coding: utf-8 -*-
"""
Order of the donut menu: chapters and the actions in them, per file type. Stored in the
settings as {type: {"": [chapter ids], chapter id: [action ids]}}. Python 3.8 compatible.
"""

import os

from PyQt5 import QtCore, QtWidgets
from PyQt5.QtCore import Qt

from .dialog_common import _active_theme_palette, _make_footer_buttons, _setup_filee_dialog
from .icons import get_svg_icon
from .win7_compat import sanitize_menu_order


def arrange(entries, saved):
    """Saved ids first; an entry the user never placed stays behind its built-in neighbor."""
    by_id = {entry["id"]: entry for entry in entries}
    result = [entry_id for entry_id in dict.fromkeys(saved or ()) if entry_id in by_id]
    previous = None
    for entry in entries:
        if entry["id"] not in result:
            result.insert(result.index(previous) + 1 if previous is not None else 0, entry["id"])
        previous = entry["id"]
    return [by_id[entry_id] for entry_id in result]


def apply(kind, chapters, order):
    groups = (order or {}).get(kind)
    if not groups:
        return chapters
    return [dict(chapter, children=arrange(chapter.get("children", []), groups.get(chapter["id"])))
            for chapter in arrange(chapters, groups.get(""))]


class _DragList(QtWidgets.QListWidget):
    moved = QtCore.pyqtSignal()

    def __init__(self, name):
        super(_DragList, self).__init__()
        self.setAccessibleName(name)
        self.setDragDropMode(QtWidgets.QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QtWidgets.QAbstractItemView.ScrollPerPixel)
        self.setMinimumWidth(190)
        self.model().rowsMoved.connect(lambda *_a: self.moved.emit())

    def ids(self):
        return [self.item(row).data(Qt.UserRole) for row in range(self.count())]

    def shift(self, delta):
        row = self.currentRow()
        if 0 <= row and 0 <= row + delta < self.count():
            item = self.takeItem(row)
            self.insertItem(row + delta, item)
            self.setCurrentRow(row + delta)
            self.moved.emit()

    def keyPressEvent(self, event):
        if event.modifiers() & Qt.AltModifier and event.key() in (Qt.Key_Up, Qt.Key_Down):
            self.shift(-1 if event.key() == Qt.Key_Up else 1)
            return
        super(_DragList, self).keyPressEvent(event)


class MenuOrderDialog(QtWidgets.QDialog):
    """Drag to arrange, tick to show. Changes count only after "Simpan"."""

    def __init__(self, kinds, order, disabled, language="id", current=0, parent=None):
        """kinds: [(label, sample file name)]"""
        from .profiles import classify_files_chapters
        super(MenuOrderDialog, self).__init__(parent)
        self._classify = classify_files_chapters
        self._language = language
        self.order = sanitize_menu_order(order)
        self.disabled = set(disabled or ())
        self._kind = ""
        self._chapters = []
        self._loading = False
        self.resize(640, 540)
        root = _setup_filee_dialog(
            self, "Dropora — Susun Menu Donut", "Susun Menu Donut",
            "Seret untuk mengubah urutan. Hilangkan centang untuk menyembunyikan aksi.")
        self.cb_kind = QtWidgets.QComboBox()
        self.cb_kind.setAccessibleName("Jenis file")
        for label, sample in kinds:
            self.cb_kind.addItem(label, sample)
        root.addWidget(self.cb_kind)

        text_color = _active_theme_palette()["text"]
        columns = QtWidgets.QHBoxLayout()
        columns.setSpacing(14)
        self.chapter_list = _DragList("Kategori")
        self.action_list = _DragList("Aksi")
        for title, widget in (("Kategori", self.chapter_list), ("Aksi", self.action_list)):
            column = QtWidgets.QVBoxLayout()
            column.setSpacing(6)
            head = QtWidgets.QHBoxLayout()
            caption = QtWidgets.QLabel(title)
            caption.setObjectName("MutedText")
            head.addWidget(caption, 1)
            for icon, tip, delta in (("up", "Naikkan (Alt + panah atas)", -1),
                                     ("down", "Turunkan (Alt + panah bawah)", 1)):
                button = QtWidgets.QPushButton()
                button.setIcon(get_svg_icon(icon, text_color, 16))
                button.setFixedSize(40, 34)
                button.setToolTip(tip)
                button.setAccessibleName(tip)
                button.setAutoDefault(False)
                button.clicked.connect(lambda _c=False, w=widget, d=delta: w.shift(d))
                head.addWidget(button)
            column.addLayout(head)
            column.addWidget(widget, 1)
            columns.addLayout(column, 1)
        root.addLayout(columns, 1)

        reset = QtWidgets.QPushButton("Urutan bawaan")
        reset.setToolTip("Kembalikan urutan untuk jenis file ini")
        reset.setAutoDefault(False)
        reset.clicked.connect(self._reset)
        root.addLayout(_make_footer_buttons(self, "Simpan", self.accept, extra_left=[reset]))

        self.cb_kind.setCurrentIndex(max(0, current))
        self.cb_kind.currentIndexChanged.connect(self._load)
        self.chapter_list.currentRowChanged.connect(self._show_actions)
        self.chapter_list.moved.connect(self._store)
        self.action_list.moved.connect(self._store)
        self.action_list.itemChanged.connect(self._ticked)
        self._load()

    def _load(self, *_args):
        sample = self.cb_kind.currentData()
        stem, ext = os.path.splitext(sample)
        # Two files, so that actions such as "merge" can be placed as well.
        self._kind, self._chapters = self._classify(
            [sample, stem + "2" + ext], assume_exists=True, language=self._language, order=self.order, raw_kind=True)
        self._loading = True
        self.chapter_list.clear()
        for chapter in self._chapters:
            item = QtWidgets.QListWidgetItem(chapter["label"])
            item.setData(Qt.UserRole, chapter["id"])
            item.setFlags(item.flags() & ~Qt.ItemIsDropEnabled)
            self.chapter_list.addItem(item)
        self._loading = False
        self.chapter_list.setCurrentRow(0)
        self._show_actions()

    def _chapter(self):
        item = self.chapter_list.currentItem()
        return next((c for c in self._chapters if item is not None and c["id"] == item.data(Qt.UserRole)), None)

    def _show_actions(self, *_args):
        if self._loading:
            return
        chapter = self._chapter()
        self._loading = True
        self.action_list.clear()
        saved = self.order.get(self._kind, {}).get(chapter["id"]) if chapter else None
        for entry in arrange(chapter["children"], saved) if chapter else ():
            item = QtWidgets.QListWidgetItem(entry["label"])
            item.setData(Qt.UserRole, entry["id"])
            item.setFlags((item.flags() | Qt.ItemIsUserCheckable) & ~Qt.ItemIsDropEnabled)
            item.setCheckState(Qt.Unchecked if entry["id"] in self.disabled else Qt.Checked)
            self.action_list.addItem(item)
        if self.action_list.count():
            self.action_list.setCurrentRow(0)
        self._loading = False

    def _store(self):
        chapter = self._chapter()
        groups = self.order.setdefault(self._kind, {})
        groups[""] = self.chapter_list.ids()
        if chapter is not None:
            groups[chapter["id"]] = self.action_list.ids()

    def _ticked(self, item):
        if not self._loading:
            (self.disabled.discard if item.checkState() == Qt.Checked else self.disabled.add)(item.data(Qt.UserRole))

    def _reset(self):
        self.order.pop(self._kind, None)
        self._load()

    def result_settings(self):
        return sanitize_menu_order(self.order), sorted(self.disabled)
