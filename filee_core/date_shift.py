# -*- coding: utf-8 -*-
"""
Shift the EXIF dates of JPEG photos, e.g. after a trip with a wrong camera clock.

EXIF stores dates as fixed-length ASCII ("YYYY:MM:DD HH:MM:SS"), so the bytes are
replaced in place inside a copy. The picture is never decoded or recompressed and
every other tag stays untouched. GPS and XMP dates are not changed.
Strictly Python 3.8 compatible.
"""

import datetime
import os
import struct
import tempfile

from PyQt5 import QtCore, QtWidgets

from .converters import get_unique_output_path, resolve_out_dir
from .dialog_common import _make_card_frame, _make_footer_buttons, _setup_filee_dialog, run_file_task

JPEG_EXTS = (".jpg", ".jpeg")
_FORMAT = "%Y:%m:%d %H:%M:%S"
_DATE_TAGS = {0x0132: "modified", 0x9003: "taken", 0x9004: "digitized"}
_EXIF_POINTER = 0x8769


def _exif_block(data):
    """Return (start, length) of the TIFF data in the EXIF segment, or None."""
    if data[:2] != b"\xff\xd8":
        raise ValueError("Bukan file JPG yang valid.")
    pos = 2
    while pos + 4 <= len(data) and data[pos] == 0xFF:
        marker = data[pos + 1]
        if marker == 0xFF:
            pos += 1
            continue
        if marker == 0xDA or marker == 0xD9:
            break
        size = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        if marker == 0xE1 and data[pos + 4:pos + 10] == b"Exif\x00\x00":
            return pos + 10, size - 8
        pos += 2 + size
    return None


def find_dates(data):
    """Return ``{name: (file offset, datetime)}`` for the readable EXIF dates."""
    block = _exif_block(data)
    if not block:
        return {}
    start, length = block
    tiff = data[start:start + length]
    order = {b"II": "<", b"MM": ">"}.get(bytes(tiff[:2]))
    if not order or len(tiff) < 8:
        return {}
    found = {}
    queue, seen = [struct.unpack(order + "I", tiff[4:8])[0]], set()
    while queue:
        ifd = queue.pop()
        if ifd in seen or ifd + 2 > len(tiff):
            continue
        seen.add(ifd)
        count = struct.unpack(order + "H", tiff[ifd:ifd + 2])[0]
        for index in range(count):
            entry = tiff[ifd + 2 + index * 12:ifd + 14 + index * 12]
            if len(entry) < 12:
                break
            tag, kind, size, value = struct.unpack(order + "HHII", entry)
            if tag == _EXIF_POINTER:
                queue.append(value)
            elif tag in _DATE_TAGS and kind == 2 and size >= 19 and value + 19 <= len(tiff):
                text = bytes(tiff[value:value + 19])
                try:
                    found[_DATE_TAGS[tag]] = (start + value, datetime.datetime.strptime(text.decode("ascii"), _FORMAT))
                except (ValueError, UnicodeDecodeError):
                    continue  # Blank dates such as "0000:00:00" stay as they are.
    return found


def _read_head(path):
    # EXIF lives in the first segments; 1 MB also covers large color profiles.
    with open(path, "rb") as stream:
        return stream.read(1024 * 1024)


def taken_date(path):
    dates = find_dates(_read_head(path))
    for name in ("taken", "digitized", "modified"):
        if name in dates:
            return dates[name][1]
    return None


def shift_file(path, delta, cfg):
    """Write a shifted copy and return its path."""
    with open(path, "rb") as stream:
        data = bytearray(stream.read())
    dates = find_dates(data)
    if not dates:
        raise ValueError("Foto ini tidak menyimpan tanggal EXIF.")
    for offset, value in dates.values():
        try:
            moved = value + delta
            text = "{0:04d}:{1}".format(moved.year, moved.strftime("%m:%d %H:%M:%S")).encode("ascii")
        except OverflowError:
            raise ValueError("Tanggal hasil di luar batas.")
        data[offset:offset + 19] = text
    out_dir = resolve_out_dir(path, cfg)
    stem, ext = os.path.splitext(os.path.basename(path))
    fd, pending = tempfile.mkstemp(prefix=".filee_", suffix=ext, dir=out_dir)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        target = get_unique_output_path(out_dir, stem + "_shifted", ext, False)
        os.rename(pending, target)
    except OSError:
        if os.path.exists(pending):
            os.unlink(pending)
        raise
    return target


class ShiftDatesDialog(QtWidgets.QDialog):
    def __init__(self, files, cfg, parent=None):
        super(ShiftDatesDialog, self).__init__(parent)
        self.cfg = cfg
        self.output_paths = []
        self.failed = []
        self.resize(640, 480)
        self.rows = []
        for path in files:
            date = None
            if os.path.splitext(path)[1].lower() in JPEG_EXTS:
                try:
                    date = taken_date(path)
                except (OSError, ValueError):
                    date = None
            self.rows.append((path, date))

        root = _setup_filee_dialog(
            self, "Dropora — Geser Tanggal Foto", "Geser Tanggal Foto",
            "Perbaiki tanggal foto JPG saat jam kamera salah. Foto asli tidak diubah.")
        card, lay = _make_card_frame((14, 12, 14, 12), 8)
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(8)
        self.cb_direction = QtWidgets.QComboBox()
        self.cb_direction.addItems(["Majukan", "Mundurkan"])
        self.cb_direction.setAccessibleName("Arah pergeseran")
        row.addWidget(self.cb_direction)
        self.spins = []
        for suffix, maximum in ((" hari", 36500), (" jam", 23), (" menit", 59)):
            spin = QtWidgets.QSpinBox()
            spin.setRange(0, maximum)
            spin.setSuffix(suffix)
            spin.setMinimumWidth(96)
            spin.setAccessibleName(suffix.strip())
            spin.valueChanged.connect(self._refresh)
            self.spins.append(spin)
            row.addWidget(spin)
        row.addStretch()
        self.cb_direction.currentIndexChanged.connect(self._refresh)
        lay.addLayout(row)
        root.addWidget(card)

        self.table = QtWidgets.QTableWidget(len(self.rows), 3)
        self.table.setHorizontalHeaderLabels(["Foto", "Tanggal sekarang", "Tanggal baru"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.NoSelection)
        self.table.setTextElideMode(QtCore.Qt.ElideMiddle)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        header.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeToContents)
        root.addWidget(self.table, 1)
        self.lbl_status = QtWidgets.QLabel()
        self.lbl_status.setObjectName("MutedText")
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred)
        footer = _make_footer_buttons(self, "Simpan Salinan", self._save, extra_left=[self.lbl_status])
        self.btn_save = footer.itemAt(footer.count() - 1).widget()
        root.addLayout(footer)
        self._refresh()

    def delta(self):
        days, hours, minutes = (spin.value() for spin in self.spins)
        delta = datetime.timedelta(days=days, hours=hours, minutes=minutes)
        return -delta if self.cb_direction.currentIndex() else delta

    def _refresh(self, *_args):
        delta = self.delta()
        usable = 0
        for index, (path, date) in enumerate(self.rows):
            new = "Tanpa tanggal, dilewati"
            if date is not None:
                usable += 1
                try:
                    new = (date + delta).strftime("%d/%m/%Y %H:%M")
                except (OverflowError, ValueError):
                    new = "Di luar batas"
            for column, text in enumerate((os.path.basename(path),
                                           date.strftime("%d/%m/%Y %H:%M") if date else "-", new)):
                item = QtWidgets.QTableWidgetItem(text)
                if column == 0:
                    item.setToolTip(path)
                self.table.setItem(index, column, item)
        self.lbl_status.setText("{0} dari {1} foto bisa diubah.".format(usable, len(self.rows)))
        self.btn_save.setEnabled(bool(usable and delta))

    def _save(self):
        delta = self.delta()
        paths = [path for path, date in self.rows if date is not None]
        if not paths or not delta:
            return
        self.btn_save.setEnabled(False)
        task = run_file_task(self, "Mengubah tanggal foto", paths, lambda path: shift_file(path, delta, self.cfg))
        self.output_paths, self.failed = task.created, task.failed
        if task.failed:
            QtWidgets.QMessageBox.warning(
                self, "Geser Tanggal Foto", "{0} foto disimpan, {1} gagal.\n\n{2}".format(
                    len(task.created), len(task.failed),
                    "\n".join("{0}: {1}".format(os.path.basename(p), e) for p, e in task.failed[:6])))
        if task.created:
            self.accept()
        else:
            self.btn_save.setEnabled(True)
