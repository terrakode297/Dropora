# -*- coding: utf-8 -*-
"""Shows every metadata field of a file and edits the common ones in a copy, with ExifTool."""

import json
import os
import re
import shutil
import subprocess
import tempfile

from PyQt5 import QtCore, QtWidgets

from . import win7_compat as wc
from .converters import get_unique_output_path, resolve_out_dir
from .dialog_common import _make_footer_buttons, _setup_filee_dialog, run_file_task

_PDF, _PICTURE, _MEDIA = "pdf", "picture", "media"
# key, label, {kind: tag read and written}
FIELDS = (
    ("title", "Judul", {_PDF: "Title", _PICTURE: "Title", _MEDIA: "Title"}),
    ("author", "Pembuat", {_PDF: "Author", _PICTURE: "Artist", _MEDIA: "Artist"}),
    ("copyright", "Hak cipta", {_PICTURE: "Copyright", _MEDIA: "Copyright"}),
    ("text", "Keterangan", {_PDF: "Subject", _PICTURE: "ImageDescription", _MEDIA: "Description"}),
    ("words", "Kata kunci", {_PDF: "Keywords"}),
    ("date", "Tanggal foto", {_PICTURE: "DateTimeOriginal"}),
)
_DATE = re.compile(r"^\d{4}:\d\d:\d\d \d\d:\d\d:\d\d$")
_HIDDEN = {"SourceFile", "ExifTool:ExifToolVersion", "System:Directory", "System:FilePermissions"}


def kind_of(path):
    ext = os.path.splitext(path)[1].lower()
    from .profiles import ALL_IMAGE_EXTS
    return _PDF if ext == ".pdf" else (_PICTURE if ext in ALL_IMAGE_EXTS else _MEDIA)


def _run(program, arguments):
    """Arguments go through a UTF-8 file, so names and values in any script arrive intact."""
    handle, listing = tempfile.mkstemp(prefix="dropora_", suffix=".txt")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as out:
            out.write("\n".join(["-charset", "filename=utf8", "-charset", "utf8"] + arguments) + "\n")
        result = subprocess.run([program, "-@", listing], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, timeout=120,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    finally:
        os.remove(listing)
    return result


def read_fields(program, path):
    """{"Group:Tag": value} for everything ExifTool finds."""
    result = _run(program, ["-j", "-G1", "-a", "-struct", path])
    try:
        found = json.loads(result.stdout.decode("utf-8", "replace"))[0]
    except (ValueError, IndexError):
        raise RuntimeError(" ".join(result.stderr.decode("utf-8", "replace").split())[-200:]
                           or "Metadata file ini tidak bisa dibaca.")
    return {key: value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
            for key, value in found.items() if key not in _HIDDEN}


def common_values(fields, kind):
    values = {}
    for key, _label, tags in FIELDS:
        if kind in tags:
            values[key] = next((value for name, value in fields.items() if name.split(":")[-1] == tags[kind]), "")
    return values


def write_copy(program, path, changes, drop_location, cfg):
    """changes: {field key: new text}; an empty text removes the field. Returns the edited copy."""
    kind = kind_of(path)
    arguments = []
    for key, _label, tags in FIELDS:
        if key in changes and kind in tags:
            text = " ".join(str(changes[key]).split())
            if key == "date" and text and not _DATE.match(text):
                raise ValueError("Tulis tanggal seperti 2026:12:31 14:30:00.")
            arguments.append("-{0}={1}".format(tags[kind], text))
    if drop_location:
        arguments += ["-gps:all=", "-xmp:gps*=", "-Keys:GPSCoordinates=", "-ItemList:GPSCoordinates=",
                      "-UserData:GPSCoordinates="]
    folder = resolve_out_dir(path, cfg)
    stem, ext = os.path.splitext(os.path.basename(path))
    handle, part = tempfile.mkstemp(prefix=".dropora_", suffix=ext, dir=folder)
    os.close(handle)
    try:
        shutil.copyfile(path, part)
        result = _run(program, arguments + ["-overwrite_original", part])
        if result.returncode or b"1 image files updated" not in result.stdout:
            raise RuntimeError(" ".join(result.stderr.decode("utf-8", "replace").split())[-200:]
                               or "Metadata tidak berubah.")
        target = get_unique_output_path(folder, stem + "_metadata", ext, False)
        os.rename(part, target)
        return target
    finally:
        if os.path.exists(part):
            os.remove(part)


class MetadataDialog(QtWidgets.QDialog):
    """One file shows its values; with several, only the fields that are filled in change."""

    def __init__(self, files, cfg, parent=None):
        super(MetadataDialog, self).__init__(parent)
        self.program = wc.find_exiftool(cfg)
        self.files, self.cfg, self.output_paths = files, cfg, []
        self.kind = kind_of(files[0])
        self.resize(680, 620)
        root = _setup_filee_dialog(
            self, "Dropora — Metadata", "Metadata",
            os.path.basename(files[0]) if len(files) == 1 else
            "{0} file. Hanya kolom yang diisi yang diubah.".format(len(files)))
        self.fields = read_fields(self.program, files[0]) if len(files) == 1 else {}
        self.before = common_values(self.fields, self.kind)
        form = QtWidgets.QFormLayout()
        form.setSpacing(8)
        self.edits = {}
        for key, label, tags in FIELDS:
            if self.kind in tags:
                edit = QtWidgets.QLineEdit(self.before.get(key, "") if len(files) == 1 else "")
                edit.setAccessibleName(label)
                if key == "date":
                    edit.setPlaceholderText("2026:12:31 14:30:00")
                edit.textChanged.connect(self._changed)
                self.edits[key] = edit
                form.addRow(label + ":", edit)
        root.addLayout(form)
        self.chk_location = QtWidgets.QCheckBox("Hapus lokasi GPS")
        self.chk_location.setVisible(self.kind != _PDF)
        self.chk_location.toggled.connect(self._changed)
        root.addWidget(self.chk_location)
        self.table = QtWidgets.QTableWidget(len(self.fields), 2)
        self.table.setHorizontalHeaderLabels(["Nama data", "Isi"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAccessibleName("Semua metadata")
        for row, (name, value) in enumerate(self.fields.items()):
            for column, text in enumerate((name, value[:500])):
                item = QtWidgets.QTableWidgetItem(text)
                item.setToolTip(value[:500])
                self.table.setItem(row, column, item)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.table.setVisible(len(files) == 1)
        root.addWidget(self.table, 1)
        if len(files) > 1:
            root.addStretch(1)
        footer = _make_footer_buttons(self, "Simpan Salinan", self._save)
        self.btn_save = footer.itemAt(footer.count() - 1).widget()
        root.addLayout(footer)
        self._changed()

    def changes(self):
        if len(self.files) > 1:
            return {key: edit.text() for key, edit in self.edits.items() if edit.text().strip()}
        return {key: edit.text() for key, edit in self.edits.items() if edit.text() != self.before.get(key, "")}

    def _changed(self, *_args):
        self.btn_save.setEnabled(bool(self.changes()) or self.chk_location.isChecked())

    def _save(self):
        changes, location = self.changes(), self.chk_location.isChecked()
        if changes.get("date", "").strip() and not _DATE.match(changes["date"].strip()):
            QtWidgets.QMessageBox.warning(self, "Metadata", "Tulis tanggal seperti 2026:12:31 14:30:00.")
            return
        task = run_file_task(self, "Menyimpan metadata", self.files,
                             lambda path: write_copy(self.program, path, changes, location, self.cfg))
        self.output_paths = task.created
        if task.failed:
            QtWidgets.QMessageBox.warning(self, "Metadata", "\n".join(
                "{0}: {1}".format(os.path.basename(path), error) for path, error in task.failed[:6]))
        if task.created:
            self.accept()
