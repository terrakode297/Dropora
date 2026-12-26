# -*- coding: utf-8 -*-
"""
User presets: one click runs an action with saved quality, size, DPI, output folder
and file-name pattern. Stored in ``presets.json`` beside the other user data, so
portable copies keep their presets. Strictly Python 3.8 compatible.
"""

import datetime
import os
import uuid

from PyQt5 import QtGui, QtWidgets
from PyQt5.QtCore import Qt

from . import win7_compat as wc
from .dialog_common import _active_theme_palette, _make_footer_buttons, _scroll_dialog_body, _setup_filee_dialog
from .output_naming import sanitize_filename_stem
from .profiles import ALL_IMAGE_EXTS, AUDIO_EXTS, OFFICE_EXTS, PDF_EXTS, VIDEO_EXTS
from . import image_edits

PREFIX = "preset:"

# kind -> [(action id, label, uses quality key, may limit size and edit the picture)]
ACTIONS = {
    "image": [
        ("img_jpg", "Ubah ke JPG", "jpeg_quality", True),
        ("img_webp", "Ubah ke WEBP", "webp_quality", True),
        ("img_png", "Ubah ke PNG", None, True),
        ("img_compress_smart", "Kompres otomatis", None, False),
        ("img_compress_custom", "Kompres ke target ukuran", None, False),
        ("img_upscale_2x", "Perbesar 2x", None, False),
        ("img_remove_bg", "Hapus Latar (AI)", None, False),
        ("img_white_bg", "Latar Putih (AI)", None, False),
        ("img_ocr_pdf", "PDF bisa dicari (OCR)", None, False),
        ("img_ocr_txt", "Ambil teks (OCR)", None, False),
        ("strip_metadata", "Hapus metadata", None, False),
    ],
    "pdf": [
        ("pdf_to_jpg", "PDF ke JPG", "jpeg_quality", False),
        ("pdf_to_png", "PDF ke PNG", None, False),
        ("pdf_to_docx", "PDF ke Word", None, False),
        ("pdf_ocr", "PDF bisa dicari (OCR)", None, False),
        ("pdf_ocr_txt", "Ambil teks (OCR)", None, False),
        ("pdf_clean", "Bersihkan Data Pribadi PDF", None, False),
        ("pdf_clean_scan", "Rapikan Hasil Scan", None, False),
        ("pdf_to_pdfa", "PDF ke PDF/A", None, False),
        ("pdf_compress", "Kompres PDF", None, False),
        ("pdf_compress_custom", "Kompres PDF ke target ukuran", None, False),
    ],
    "office": [("office_pdf", "Dokumen ke PDF", None, False)],
    "video": [
        ("media_mp4", "Ubah ke MP4", None, False),
        ("media_mp4_720", "MP4 720p", None, False),
        ("media_comp", "Kompres video", None, False),
        ("media_mute", "Hapus suara", None, False),
        ("media_mp3", "Ambil suara ke MP3", None, False),
    ],
    "audio": [
        ("media_mp3", "Ubah ke MP3", None, False),
        ("media_m4a", "Ubah ke M4A", None, False),
        ("media_wav", "Ubah ke WAV", None, False),
        ("media_flac", "Ubah ke FLAC", None, False),
    ],
}
KIND_LABELS = {"image": "Gambar", "pdf": "PDF", "office": "Dokumen", "video": "Video", "audio": "Audio"}
_EXTS = {"image": ALL_IMAGE_EXTS, "pdf": PDF_EXTS, "office": OFFICE_EXTS, "video": VIDEO_EXTS, "audio": AUDIO_EXTS}
_SAMPLE = {"image": "foto.jpg", "pdf": "laporan.pdf", "office": "surat.docx", "video": "video.mp4", "audio": "lagu.wav"}
DEFAULT_PATTERN = "{nama}"
TOKENS = ("{nama}", "{tanggal}", "{no}")


def _path():
    return os.path.join(wc.DATA_DIR, "presets.json")


def _action_info(kind, action):
    return next((row for row in ACTIONS.get(kind, ()) if row[0] == action), None)


def sanitize(raw):
    """Validate one stored preset; returns None when it cannot be used."""
    if not isinstance(raw, dict):
        return None
    kind, action = raw.get("kind"), raw.get("action")
    name = str(raw.get("name", "") or "").strip()[:40]
    if not name or not _action_info(kind, action):
        return None
    folder = raw.get("folder", "")
    pattern = str(raw.get("pattern", "") or "").strip() or DEFAULT_PATTERN
    return {
        "id": str(raw.get("id") or uuid.uuid4().hex[:12]),
        "name": name,
        "kind": kind,
        "action": action,
        "quality": wc._clamp_int(raw.get("quality"), 90, 50, 100),
        "max_side": wc._clamp_int(raw.get("max_side"), 0, 0, 20000),
        "dpi": wc._clamp_int(raw.get("dpi"), 300, 72, 600),
        "target_kb": wc._clamp_int(raw.get("target_kb"), 300, 10, 100000),
        "folder": folder.strip() if isinstance(folder, str) and "\x00" not in folder else "",
        "pattern": pattern[:120],
        "edits": image_edits.sanitize(raw.get("edits")),
    }


def load_presets():
    data = wc.read_json_or_set_aside(_path(), list)
    return [preset for preset in (sanitize(item) for item in data or []) if preset]


def save_presets(presets):
    return wc._atomic_write_json(_path(), [p for p in (sanitize(item) for item in presets) if p])


def kind_of(files):
    exts = {os.path.splitext(path)[1].lower() for path in files}
    if not files or any(not os.path.isfile(path) for path in files):
        return None
    return next((kind for kind, allowed in _EXTS.items() if exts and exts.issubset(allowed)), None)


def presets_for(files):
    kind = kind_of(files)
    return [preset for preset in load_presets() if preset["kind"] == kind] if kind else []


def donut_chapter(files, language="id"):
    """Donut section with the user's presets for these files, or None."""
    items = presets_for(files)[:12]
    if not items:
        return None
    en = language == "en"
    return {
        "id": "chap_presets", "label": "My Presets" if en else "Preset Saya",
        "sub": "{0} Menu".format(len(items)), "color": "#5AA2FF", "is_chapter": True, "icon": "tune",
        "children": [{"id": PREFIX + p["id"], "label": p["name"], "sub": "Preset", "color": "#5AA2FF"}
                     for p in items],
    }


def output_stem(pattern, path, number, total):
    today = datetime.date.today().strftime("%Y-%m-%d")
    original = os.path.splitext(os.path.basename(path))[0]
    text = pattern
    for token, value in (("{tanggal}", today), ("{no}", str(number).zfill(max(2, len(str(total))))),
                         ("{nama}", original)):
        text = text.replace(token, value)
    return sanitize_filename_stem(text, fallback=original)


def job_for(preset, files):
    """Translate a preset to ``(action id, extra parameters)`` for ConversionWorker."""
    override = {"pdf_dpi": preset["dpi"]}
    info = _action_info(preset["kind"], preset["action"])
    if info[2]:
        override[info[2]] = preset["quality"]
    extra = {"cfg_override": override}
    if info[3] and preset["max_side"]:
        extra["max_side"] = preset["max_side"]
    if info[3] and image_edits.is_active(preset["edits"]):
        extra["edits"] = preset["edits"]
    if preset["action"] in ("img_compress_custom", "pdf_compress_custom"):
        extra.update(target_bytes=preset["target_kb"] * 1024, priority="quality")
    if preset["folder"]:
        if not os.path.isdir(preset["folder"]):
            raise ValueError("Folder hasil preset tidak ditemukan:\n" + preset["folder"])
        extra["output_dir"] = preset["folder"]
    if preset["pattern"] != DEFAULT_PATTERN:
        extra["stem_map"] = {os.path.abspath(path): output_stem(preset["pattern"], path, index + 1, len(files))
                             for index, path in enumerate(files)}
    return preset["action"], extra


class PresetManagerDialog(QtWidgets.QDialog):
    """Create, edit and delete presets. Changes are written only by "Simpan"."""

    def __init__(self, parent=None):
        super(PresetManagerDialog, self).__init__(parent)
        self.presets = load_presets()
        self._loading = False
        self.resize(720, 520)
        root = _setup_filee_dialog(
            self, "Dropora — Preset Saya", "Preset Saya",
            "Simpan pengaturan favorit. Preset muncul di Menu Donut dan halaman Antrean.")
        body = QtWidgets.QHBoxLayout()
        body.setSpacing(12)
        root.addLayout(body, 1)

        left = QtWidgets.QVBoxLayout()
        left.setSpacing(8)
        self.list = QtWidgets.QListWidget()
        self.list.setMinimumWidth(170)
        self.list.setMaximumWidth(230)
        self.list.setTextElideMode(Qt.ElideRight)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setAccessibleName("Daftar preset")
        self.list.currentRowChanged.connect(self._show)
        left.addWidget(self.list, 1)
        row = QtWidgets.QHBoxLayout()
        self.btn_add = QtWidgets.QPushButton("Tambah")
        self.btn_add.clicked.connect(self._add)
        self.btn_delete = QtWidgets.QPushButton("Hapus")
        self.btn_delete.clicked.connect(self._delete)
        row.addWidget(self.btn_add)
        row.addWidget(self.btn_delete)
        left.addLayout(row)
        body.addLayout(left)

        right = QtWidgets.QVBoxLayout()
        body.addLayout(right, 1)
        form_lay = _scroll_dialog_body(self, right)
        self.form = QtWidgets.QFrame()
        self.form.setObjectName("Card")
        form = QtWidgets.QFormLayout(self.form)
        form.setContentsMargins(16, 14, 16, 14)
        form.setSpacing(10)
        form.setRowWrapPolicy(QtWidgets.QFormLayout.WrapLongRows)
        form_lay.addWidget(self.form)
        form_lay.addStretch()
        self.ed_name = QtWidgets.QLineEdit()
        self.ed_name.setMaxLength(40)
        form.addRow("Nama:", self.ed_name)
        self.cb_kind = QtWidgets.QComboBox()
        for key in ACTIONS:
            self.cb_kind.addItem(KIND_LABELS[key], key)
        form.addRow("Jenis file:", self.cb_kind)
        self.cb_action = QtWidgets.QComboBox()
        self.cb_action.setMinimumWidth(150)
        form.addRow("Aksi:", self.cb_action)
        self.sp_quality = self._spin(50, 100, " %")
        self.sp_side = self._spin(0, 20000, " px", 100)
        self.sp_side.setSpecialValueText("Ukuran asli")
        self.sp_dpi = self._spin(72, 600, " DPI", 10)
        self.sp_target = self._spin(10, 100000, " KB", 50)
        self.optional = []
        for label, widget in (("Kualitas:", self.sp_quality), ("Sisi terpanjang:", self.sp_side),
                              ("Resolusi:", self.sp_dpi), ("Target maksimal:", self.sp_target)):
            caption = QtWidgets.QLabel(label)
            form.addRow(caption, widget)
            self.optional.append((caption, widget))
        self._build_edits(form)
        self.ed_folder = QtWidgets.QLineEdit()
        self.ed_folder.setPlaceholderText("Kosong = ikut pengaturan umum")
        pick = QtWidgets.QPushButton("Pilih...")
        pick.clicked.connect(self._pick_folder)
        folder_row = QtWidgets.QHBoxLayout()
        folder_row.addWidget(self.ed_folder, 1)
        folder_row.addWidget(pick)
        form.addRow("Folder hasil:", folder_row)
        self.ed_pattern = QtWidgets.QLineEdit()
        form.addRow("Pola nama:", self.ed_pattern)
        self.lbl_example = QtWidgets.QLabel()
        self.lbl_example.setObjectName("MutedText")
        self.lbl_example.setWordWrap(True)
        form.addRow(self.lbl_example)

        self.lbl_empty = QtWidgets.QLabel("Belum ada preset. Klik Tambah untuk membuat yang pertama.")
        self.lbl_empty.setObjectName("MutedText")
        self.lbl_empty.setWordWrap(True)
        form_lay.insertWidget(0, self.lbl_empty)

        self.ed_name.textEdited.connect(self._store)
        self.cb_kind.currentIndexChanged.connect(self._kind_changed)
        self.cb_action.currentIndexChanged.connect(self._store)
        for spin in (self.sp_quality, self.sp_side, self.sp_dpi, self.sp_target):
            spin.valueChanged.connect(self._store)
        self.ed_folder.textChanged.connect(self._store)
        self.ed_pattern.textEdited.connect(self._store)
        footer = _make_footer_buttons(self, "Simpan", self._save)
        self.btn_save = footer.itemAt(footer.count() - 1).widget()
        root.addLayout(footer)
        self._reload(0)

    def _build_edits(self, form):
        """Picture edits; the rows appear only for actions that can apply them."""
        def choices(name, rows):
            box = QtWidgets.QComboBox()
            box.setAccessibleName(name)
            for value, label in rows:
                box.addItem(label, value)
            box.currentIndexChanged.connect(self._store)
            return box
        self.cb_shape = choices("Potong", [(row[0], row[1]) for row in image_edits.SHAPES])
        self.sp_width = self._spin(1, 20000, " px", 10)
        self.sp_height = self._spin(1, 20000, " px", 10)
        self.sp_width.setAccessibleName("Lebar")
        self.sp_height.setAccessibleName("Tinggi")
        self.size_row = QtWidgets.QWidget()
        size = QtWidgets.QHBoxLayout(self.size_row)
        size.setContentsMargins(0, 0, 0, 0)
        size.addWidget(self.sp_width, 1)
        size.addWidget(QtWidgets.QLabel("×"))
        size.addWidget(self.sp_height, 1)
        self.cb_turn = choices("Putar", image_edits.TURNS)
        self.cb_flip = choices("Balik", image_edits.FLIPS)
        self.chk_gray = QtWidgets.QCheckBox("Hitam putih")
        self.chk_fill = QtWidgets.QCheckBox("Warnai latar transparan")
        self.btn_fill = QtWidgets.QPushButton()
        self.btn_fill.setFixedSize(40, 34)
        self.btn_fill.setAccessibleName("Pilih warna latar")
        self.btn_fill.setAutoDefault(False)
        self.btn_fill.clicked.connect(self._pick_fill)
        self._fill = "#ffffff"
        fill_row = QtWidgets.QWidget()
        fill = QtWidgets.QHBoxLayout(fill_row)
        fill.setContentsMargins(0, 0, 0, 0)
        fill.addWidget(self.chk_fill, 1)
        fill.addWidget(self.btn_fill)
        for spin in (self.sp_width, self.sp_height):
            spin.valueChanged.connect(self._store)
        for box in (self.chk_gray, self.chk_fill):
            box.toggled.connect(self._store)
        self.edit_rows = []
        for label, widget in (("Potong tengah:", self.cb_shape), ("Ukuran:", self.size_row),
                              ("Putar:", self.cb_turn), ("Balik:", self.cb_flip),
                              ("Warna:", self.chk_gray), ("Latar:", fill_row)):
            caption = QtWidgets.QLabel(label)
            form.addRow(caption, widget)
            self.edit_rows.append((caption, widget))

    def _pick_fill(self):
        color = QtWidgets.QColorDialog.getColor(QtGui.QColor(self._fill), self, "Pilih warna latar")
        if color.isValid():
            self._fill = color.name()
            self.chk_fill.setChecked(True)
            self._store()

    def _show_edits(self, edits):
        self.cb_shape.setCurrentIndex(self.cb_shape.findData(edits["shape"]))
        self.sp_width.setValue(edits["width"])
        self.sp_height.setValue(edits["height"])
        self.cb_turn.setCurrentIndex(self.cb_turn.findData(edits["rotate"]))
        self.cb_flip.setCurrentIndex(self.cb_flip.findData(edits["flip"]))
        self.chk_gray.setChecked(edits["gray"])
        self.chk_fill.setChecked(bool(edits["background"]))
        self._fill = edits["background"] or "#ffffff"

    def _read_edits(self):
        return image_edits.sanitize({
            "shape": self.cb_shape.currentData(), "width": self.sp_width.value(), "height": self.sp_height.value(),
            "rotate": self.cb_turn.currentData(), "flip": self.cb_flip.currentData(),
            "gray": self.chk_gray.isChecked(), "background": self._fill if self.chk_fill.isChecked() else ""})

    @staticmethod
    def _spin(low, high, suffix, step=1):
        spin = QtWidgets.QSpinBox()
        spin.setRange(low, high)
        spin.setSuffix(suffix)
        spin.setSingleStep(step)
        return spin

    def _reload(self, row):
        self.list.blockSignals(True)
        self.list.clear()
        for preset in self.presets:
            self.list.addItem(preset["name"] or "(tanpa nama)")
        self.list.blockSignals(False)
        if self.presets:
            self.list.setCurrentRow(max(0, min(row, len(self.presets) - 1)))
        self._show(self.list.currentRow())

    def _show(self, row):
        has = 0 <= row < len(self.presets)
        self.form.setVisible(has)
        self.lbl_empty.setVisible(not has)
        self.btn_delete.setEnabled(has)
        if has:
            preset = self.presets[row]
            self._loading = True
            self.ed_name.setText(preset["name"])
            self.cb_kind.setCurrentIndex(self.cb_kind.findData(preset["kind"]))
            self._fill_actions(preset["kind"], preset["action"])
            self.sp_quality.setValue(preset["quality"])
            self.sp_side.setValue(preset["max_side"])
            self.sp_dpi.setValue(preset["dpi"])
            self.sp_target.setValue(preset["target_kb"])
            self._show_edits(preset["edits"])
            self.ed_folder.setText(preset["folder"])
            self.ed_pattern.setText(preset["pattern"])
            self._loading = False
        self._sync()

    def _fill_actions(self, kind, action=None):
        self.cb_action.blockSignals(True)
        self.cb_action.clear()
        for action_id, label, _quality, _side in ACTIONS[kind]:
            self.cb_action.addItem(label, action_id)
        self.cb_action.setCurrentIndex(max(0, self.cb_action.findData(action)))
        self.cb_action.blockSignals(False)

    def _kind_changed(self, _index):
        if not self._loading:
            self._fill_actions(self.cb_kind.currentData())
            self._store()

    def _store(self, *_args):
        row = self.list.currentRow()
        if self._loading or not 0 <= row < len(self.presets):
            return
        self.presets[row].update(
            edits=self._read_edits(),
            name=self.ed_name.text().strip(), kind=self.cb_kind.currentData(),
            action=self.cb_action.currentData(), quality=self.sp_quality.value(),
            max_side=self.sp_side.value(), dpi=self.sp_dpi.value(), target_kb=self.sp_target.value(),
            folder=self.ed_folder.text().strip(), pattern=self.ed_pattern.text().strip() or DEFAULT_PATTERN)
        self.list.item(row).setText(self.presets[row]["name"] or "(tanpa nama)")
        self._sync()

    def _sync(self):
        row = self.list.currentRow()
        if 0 <= row < len(self.presets):
            preset = self.presets[row]
            info = _action_info(preset["kind"], preset["action"])
            visible = (bool(info[2]), info[3], preset["action"] in ("pdf_to_jpg", "pdf_to_png"),
                       preset["action"].endswith("_compress_custom"))
            for (caption, widget), show in zip(self.optional, visible):
                caption.setVisible(show)
                widget.setVisible(show)
            for caption, widget in self.edit_rows:
                show = info[3] and (widget is not self.size_row or preset["edits"]["shape"] == "size")
                caption.setVisible(show)
                widget.setVisible(show)
            colors = _active_theme_palette()
            self.btn_fill.setStyleSheet(
                "QPushButton {{ background-color: {0}; border: 1px solid {1}; border-radius: 9px; padding: 0; "
                "min-height: 0; }} QPushButton:focus {{ border: 2px solid {2}; }}".format(
                    self._fill, colors["textSecondary"], colors.get("focus", colors["accent"])))
            self.lbl_example.setText("Contoh: {0}\nKode: {1}".format(
                output_stem(preset["pattern"], _SAMPLE[preset["kind"]], 1, 10), "  ".join(TOKENS)))
        self.btn_save.setEnabled(all(p["name"] for p in self.presets))

    def _add(self):
        self.presets.append(sanitize({"name": "Preset {0}".format(len(self.presets) + 1),
                                      "kind": "image", "action": "img_jpg"}))
        self._reload(len(self.presets) - 1)
        self.ed_name.setFocus()
        self.ed_name.selectAll()

    def _delete(self):
        row = self.list.currentRow()
        if 0 <= row < len(self.presets):
            del self.presets[row]
            self._reload(row)

    def _pick_folder(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, "Pilih folder hasil", self.ed_folder.text())
        if folder:
            self.ed_folder.setText(os.path.normpath(folder))

    def _save(self):
        missing = [p["name"] for p in self.presets if p["folder"] and not os.path.isdir(p["folder"])]
        if missing:
            QtWidgets.QMessageBox.warning(self, "Preset Saya",
                                          "Folder hasil tidak ditemukan untuk: " + ", ".join(missing))
            return
        if not save_presets(self.presets):
            QtWidgets.QMessageBox.warning(self, "Preset Saya",
                                          "Preset tidak dapat disimpan.\n" + wc.LAST_STORAGE_ERROR)
            return
        self.accept()
