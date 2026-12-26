# -*- coding: utf-8 -*-
"""
Queue page: collect files from several places, order them, then run an action or a
preset; and watch, reorder or remove the jobs that are waiting.
The page holds no job state. The controller owns the queue and calls ``set_jobs``.
Strictly Python 3.8 compatible.
"""

import os

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt, pyqtSignal

from . import presets
from .icons import get_svg_icon
from .widgets import ElidedLabel
from .win7_compat import open_folder, remember_open_folder


class FileListWidget(QtWidgets.QListWidget):
    """Reorderable file list that also accepts files dropped from Explorer."""
    files_dropped = pyqtSignal(list)

    def __init__(self, parent=None):
        super(FileListWidget, self).__init__(parent)
        self.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.setDragDropMode(QtWidgets.QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setAcceptDrops(True)
        self.setTextElideMode(Qt.ElideMiddle)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setUniformItemSizes(True)

    def dragEnterEvent(self, event):
        if event.source() is not self and event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super(FileListWidget, self).dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.source() is not self and event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super(FileListWidget, self).dragMoveEvent(event)

    def dropEvent(self, event):
        if event.source() is not self and event.mimeData().hasUrls():
            self.files_dropped.emit([url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()])
            event.acceptProposedAction()
        else:
            super(FileListWidget, self).dropEvent(event)


class QueuePage(QtWidgets.QWidget):
    run_requested = pyqtSignal(list)             # open the Donut menu for these files
    preset_requested = pyqtSignal(list, str)     # files, "preset:<id>"
    cancel_requested = pyqtSignal()
    move_job_requested = pyqtSignal(int, int)    # index, -1 / +1
    remove_job_requested = pyqtSignal(int)
    clear_jobs_requested = pyqtSignal()

    def __init__(self, t, palette, header, parent=None):
        super(QueuePage, self).__init__(parent)
        self._t = t
        self.palette_tokens = palette
        self._job_rows = []
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        lay.addLayout(header)
        self.columns = QtWidgets.QBoxLayout(QtWidgets.QBoxLayout.LeftToRight)
        self.columns.setSpacing(14)
        lay.addLayout(self.columns, 1)

        # --- collected files -------------------------------------------------
        files_card = QtWidgets.QFrame()
        files_card.setObjectName("Card")
        box = QtWidgets.QVBoxLayout(files_card)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(8)
        head = QtWidgets.QHBoxLayout()
        self.lbl_files = QtWidgets.QLabel()
        self.lbl_files.setObjectName("SectionTitle")
        head.addWidget(self.lbl_files)
        head.addStretch()
        self.btn_add = QtWidgets.QPushButton(t("q_add"))
        self.btn_add.clicked.connect(self._browse)
        head.addWidget(self.btn_add)
        box.addLayout(head)

        self.list = FileListWidget()
        self.list.setMinimumHeight(110)
        self.list.setAccessibleName(t("q_files"))
        self.list.files_dropped.connect(self.add_files)
        self.list.itemSelectionChanged.connect(self._sync)
        self.list.model().rowsMoved.connect(lambda *_a: self._sync())
        self.lbl_hint = QtWidgets.QLabel(t("q_empty"), self.list.viewport())
        self.lbl_hint.setObjectName("MutedText")
        self.lbl_hint.setAlignment(Qt.AlignCenter)
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.list.viewport().installEventFilter(self)
        box.addWidget(self.list, 1)

        tools = QtWidgets.QHBoxLayout()
        tools.setSpacing(6)
        self.btn_up = self._tool("↑", t("q_up") + " (Alt+↑)", lambda: self._move(-1))
        self.btn_down = self._tool("↓", t("q_down") + " (Alt+↓)", lambda: self._move(1))
        self.btn_remove = self._tool("", t("q_remove") + " (Delete)", self._remove)
        self.btn_clear = QtWidgets.QPushButton(t("q_clear"))
        self.btn_clear.clicked.connect(self.clear_files)
        for button in (self.btn_up, self.btn_down, self.btn_remove, self.btn_clear):
            tools.addWidget(button)
        tools.addStretch()
        box.addLayout(tools)
        self.columns.addWidget(files_card, 3)

        # --- what to do with them ---------------------------------------------
        side = QtWidgets.QVBoxLayout()
        side.setSpacing(14)
        self.columns.addLayout(side, 2)
        run_card = QtWidgets.QFrame()
        run_card.setObjectName("Card")
        run = QtWidgets.QVBoxLayout(run_card)
        run.setContentsMargins(16, 14, 16, 16)
        run.setSpacing(10)
        title = QtWidgets.QLabel(t("q_do"))
        title.setObjectName("SectionTitle")
        run.addWidget(title)
        self.btn_run = QtWidgets.QPushButton(t("q_run"))
        self.btn_run.setObjectName("PrimaryBtn")
        self.btn_run.clicked.connect(lambda: self.run_requested.emit(self.files()))
        run.addWidget(self.btn_run)
        note = QtWidgets.QLabel(t("q_or_preset"))
        note.setObjectName("MutedText")
        run.addWidget(note)

        preset_row = QtWidgets.QHBoxLayout()
        preset_row.setSpacing(6)
        self.cb_preset = QtWidgets.QComboBox()
        self.cb_preset.setAccessibleName(t("q_preset"))
        self.cb_preset.setMinimumWidth(120)
        self.cb_preset.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.btn_preset = QtWidgets.QPushButton(t("q_run_preset"))
        self.btn_preset.clicked.connect(self._run_preset)
        btn_manage = QtWidgets.QPushButton(t("q_manage"))
        btn_manage.clicked.connect(self._manage_presets)
        run.addWidget(self.cb_preset)
        preset_row.addWidget(self.btn_preset, 1)
        preset_row.addWidget(btn_manage, 1)
        run.addLayout(preset_row)
        side.addWidget(run_card)

        # --- jobs --------------------------------------------------------------
        jobs_card = QtWidgets.QFrame()
        jobs_card.setObjectName("Card")
        jobs = QtWidgets.QVBoxLayout(jobs_card)
        jobs.setContentsMargins(16, 14, 16, 14)
        jobs.setSpacing(8)
        head = QtWidgets.QHBoxLayout()
        self.lbl_jobs = QtWidgets.QLabel(t("q_jobs"))
        self.lbl_jobs.setObjectName("SectionTitle")
        head.addWidget(self.lbl_jobs)
        head.addStretch()
        self.btn_clear_jobs = QtWidgets.QPushButton(t("q_clear_jobs"))
        self.btn_clear_jobs.clicked.connect(self.clear_jobs_requested.emit)
        head.addWidget(self.btn_clear_jobs)
        jobs.addLayout(head)
        active = QtWidgets.QHBoxLayout()
        self.lbl_active = ElidedLabel(t("q_idle"))
        self.lbl_active.setObjectName("MutedText")
        self.btn_cancel = QtWidgets.QPushButton(t("q_cancel"))
        self.btn_cancel.clicked.connect(self._cancel)
        active.addWidget(self.lbl_active, 1)
        active.addWidget(self.btn_cancel)
        jobs.addLayout(active)
        self.bar = QtWidgets.QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.bar.setAccessibleName(t("q_jobs"))
        jobs.addWidget(self.bar)
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        holder = QtWidgets.QWidget()
        self.jobs_lay = QtWidgets.QVBoxLayout(holder)
        self.jobs_lay.setContentsMargins(0, 0, 4, 0)
        self.jobs_lay.setSpacing(6)
        self.jobs_lay.addStretch()
        scroll.setWidget(holder)
        scroll.setMinimumHeight(48)
        jobs.addWidget(scroll, 1)
        side.addWidget(jobs_card, 1)

        for keys, slot in (("Delete", self._remove), ("Alt+Up", lambda: self._move(-1)),
                           ("Alt+Down", lambda: self._move(1))):
            shortcut = QtWidgets.QShortcut(QtGui.QKeySequence(keys), self.list)
            shortcut.setContext(Qt.WidgetShortcut)
            shortcut.activated.connect(slot)
        self._paths = set()
        self.set_jobs("", 0, [])
        self.update_palette(palette)
        self.refresh_presets()
        self._sync()

    def resizeEvent(self, event):
        super(QueuePage, self).resizeEvent(event)
        self.columns.setDirection(QtWidgets.QBoxLayout.LeftToRight if self.width() >= 500
                                  else QtWidgets.QBoxLayout.TopToBottom)

    @staticmethod
    def _tool(text, tip, slot):
        button = QtWidgets.QPushButton(text)
        button.setProperty("compact", True)
        button.setMinimumWidth(36)
        button.setToolTip(tip)
        button.setAccessibleName(tip)
        button.clicked.connect(slot)
        return button

    def eventFilter(self, watched, event):
        if event.type() == QtCore.QEvent.Resize:
            self.lbl_hint.setGeometry(watched.rect().adjusted(16, 6, -16, -6))
        return False

    # --- files -------------------------------------------------------------
    def files(self):
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())]

    def add_files(self, paths):
        """Add existing files once each, keeping the order in which they arrived."""
        known = {os.path.normcase(path) for path in self.files()}
        added = 0
        for path in paths:
            path = os.path.abspath(path)
            if not os.path.exists(path) or os.path.normcase(path) in known:
                continue
            known.add(os.path.normcase(path))
            icon = "folder" if os.path.isdir(path) else "file"
            item = QtWidgets.QListWidgetItem(
                get_svg_icon(icon, self.palette_tokens["textSecondary"], 16), os.path.basename(path) or path)
            item.setData(Qt.UserRole, path)
            item.setToolTip(path)
            self.list.addItem(item)
            added += 1
        self._sync()
        return added

    def clear_files(self):
        self.list.clear()
        self._sync()

    def _browse(self):
        paths, _ = QtWidgets.QFileDialog.getOpenFileNames(self, self._t("q_add"), open_folder(), "*.*")
        if paths:
            remember_open_folder(paths[0])
        self.add_files(paths)

    def _remove(self):
        for item in self.list.selectedItems():
            self.list.takeItem(self.list.row(item))
        self._sync()

    def _move(self, delta):
        rows = sorted(self.list.row(item) for item in self.list.selectedItems())
        if not rows or rows[0] + delta < 0 or rows[-1] + delta >= self.list.count():
            return
        for row in (rows if delta < 0 else reversed(rows)):
            item = self.list.takeItem(row)
            self.list.insertItem(row + delta, item)
            item.setSelected(True)
        self.list.setCurrentRow(rows[0] + delta, QtCore.QItemSelectionModel.NoUpdate)
        self._sync()

    # --- presets --------------------------------------------------------------
    def refresh_presets(self):
        current = self.cb_preset.currentData()
        self.cb_preset.clear()
        self._presets = presets.load_presets()
        for preset in self._presets:
            self.cb_preset.addItem(preset["name"], preset["id"])
        if not self._presets:
            self.cb_preset.addItem(self._t("q_no_preset"), "")
        self.cb_preset.setCurrentIndex(max(0, self.cb_preset.findData(current)))
        self._sync()

    def _run_preset(self):
        files = self.files()
        preset = next((p for p in self._presets if p["id"] == self.cb_preset.currentData()), None)
        if not files or preset is None:
            return
        if presets.kind_of(files) != preset["kind"]:
            QtWidgets.QMessageBox.information(
                self, "Dropora", self._t("q_preset_kind").format(presets.KIND_LABELS[preset["kind"]]))
            return
        self.preset_requested.emit(files, presets.PREFIX + preset["id"])

    def _manage_presets(self):
        presets.PresetManagerDialog(self).exec_()
        self.refresh_presets()

    # --- jobs -------------------------------------------------------------------
    def _cancel(self):
        self.btn_cancel.setEnabled(False)
        self.cancel_requested.emit()

    def set_progress(self, percent):
        self.bar.setValue(int(percent))

    def set_jobs(self, active, percent, pending):
        """``active`` is the running job's label or "", ``pending`` the waiting labels."""
        self.lbl_active.set_full_text(active or self._t("q_idle"))
        self.btn_cancel.setVisible(bool(active))
        self.btn_cancel.setEnabled(bool(active))
        self.bar.setVisible(bool(active))
        self.bar.setValue(int(percent))
        self.btn_clear_jobs.setVisible(bool(pending))
        for row in self._job_rows:
            self.jobs_lay.removeWidget(row)
            row.hide()
            row.deleteLater()
        self._job_rows = []
        for index, label in enumerate(pending):
            row = QtWidgets.QFrame()
            row.setObjectName("Inset")
            line = QtWidgets.QHBoxLayout(row)
            line.setContentsMargins(10, 5, 6, 5)
            line.setSpacing(6)
            line.addWidget(ElidedLabel("{0}. {1}".format(index + 1, label)), 1)
            up = self._tool("↑", self._t("q_up"), lambda _c=False, i=index: self.move_job_requested.emit(i, -1))
            down = self._tool("↓", self._t("q_down"), lambda _c=False, i=index: self.move_job_requested.emit(i, 1))
            remove = self._tool("×", self._t("q_remove"), lambda _c=False, i=index: self.remove_job_requested.emit(i))
            up.setEnabled(index > 0)
            down.setEnabled(index < len(pending) - 1)
            for button in (up, down, remove):
                line.addWidget(button)
            self.jobs_lay.insertWidget(index, row)
            self._job_rows.append(row)

    # --- state ------------------------------------------------------------------
    def update_palette(self, palette):
        self.palette_tokens = palette
        self.btn_remove.setIcon(get_svg_icon("delete", palette["danger"], 16))
        self.btn_add.setIcon(get_svg_icon("plus", palette["text"], 15))
        for index in range(self.list.count()):
            item = self.list.item(index)
            icon = "folder" if os.path.isdir(item.data(Qt.UserRole)) else "file"
            item.setIcon(get_svg_icon(icon, palette["textSecondary"], 16))

    def _sync(self):
        count = self.list.count()
        rows = [self.list.row(item) for item in self.list.selectedItems()]
        self.lbl_files.setText("{0} ({1})".format(self._t("q_files"), count))
        self.lbl_hint.setVisible(not count)
        self.btn_run.setEnabled(bool(count))
        self.btn_clear.setEnabled(bool(count))
        self.btn_remove.setEnabled(bool(rows))
        self.btn_up.setEnabled(bool(rows) and min(rows) > 0)
        self.btn_down.setEnabled(bool(rows) and max(rows) < count - 1)
        self.btn_preset.setEnabled(bool(count and self.cb_preset.currentData()))
