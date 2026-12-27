# -*- coding: utf-8 -*-
"""
Puts a drawn, typed or photographed signature on a copy of a PDF. It is a picture of a
signature, not a digital signature with a certificate. Python 3.8 compatible.
"""

import io
import os

import fitz
from PIL import Image, ImageDraw, ImageFont
from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt

from .win7_compat import open_folder

from .converters import get_unique_output_path, resolve_out_dir
from .dialog_common import _active_theme_palette, _make_footer_buttons, _setup_filee_dialog, run_file_task

INKS = (("Hitam", "#101010"), ("Biru", "#1237a6"))
_FONTS = ("Segoe Script", "Brush Script MT", "Lucida Handwriting", "Comic Sans MS")


def _trim(image):
    box = image.getchannel("A").getbbox()
    return image.crop(box) if box else None


def signature_from_photo(path, ink=None):
    """Keeps the dark strokes of a photographed signature and makes the paper transparent."""
    from PIL import ImageOps
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGBA")
    image.thumbnail((1600, 1600), Image.LANCZOS)
    if image.getchannel("A").getextrema()[0] < 250:
        return _trim(image)
    import cv2
    import numpy
    gray = cv2.cvtColor(numpy.asarray(image.convert("RGB")), cv2.COLOR_RGB2GRAY)
    size = max(31, min(gray.shape) // 6 | 1)
    paper = cv2.blur(cv2.dilate(gray, numpy.ones((9, 9), numpy.uint8)), (size, size)).astype(numpy.float32)
    strength = numpy.clip((1 - gray / numpy.maximum(paper, 1) - 0.18) / 0.35, 0, 1)
    if ink:
        image = Image.new("RGBA", image.size, ink)
    image.putalpha(Image.fromarray((strength * 255).astype(numpy.uint8)))
    return _trim(image)


def _to_pil(picture):
    buffer = QtCore.QBuffer()
    buffer.open(QtCore.QIODevice.WriteOnly)
    picture.save(buffer, "PNG")
    return Image.open(io.BytesIO(bytes(buffer.data()))).convert("RGBA")


def signature_from_text(text, family, ink):
    font = QtGui.QFont(family)
    font.setPixelSize(180)
    if family not in QtGui.QFontDatabase().families():
        font.setItalic(True)
    bounds = QtGui.QFontMetrics(font).boundingRect(text).adjusted(-60, -60, 60, 60)
    picture = QtGui.QImage(max(1, bounds.width()), max(1, bounds.height()), QtGui.QImage.Format_ARGB32)
    picture.fill(Qt.transparent)
    painter = QtGui.QPainter(picture)
    painter.setRenderHints(QtGui.QPainter.Antialiasing | QtGui.QPainter.TextAntialiasing)
    painter.setFont(font)
    painter.setPen(QtGui.QColor(ink))
    painter.drawText(-bounds.left(), -bounds.top(), text)
    painter.end()
    signature = _trim(_to_pil(picture))
    if signature is not None:
        return signature

    # Qt's offscreen/font backend can report a family yet render a blank image.
    # Fall back to Pillow so typed signatures remain usable in that case.
    font_names = {
        "Segoe Script": "segoesc.ttf",
        "Brush Script MT": "BRUSHSCI.TTF",
        "Lucida Handwriting": "LHANDW.TTF",
        "Comic Sans MS": "comic.ttf",
    }
    candidates = [font_names.get(family, "")]
    if family:
        candidates.append(family)
    fonts_dir = os.path.join(os.environ.get("WINDIR", r"C:\\Windows"), "Fonts")
    for candidate in candidates:
        if not candidate:
            continue
        try:
            font = ImageFont.truetype(os.path.join(fonts_dir, candidate), 180)
            break
        except (OSError, IOError):
            try:
                font = ImageFont.truetype(candidate, 180)
                break
            except (OSError, IOError):
                font = None
    else:
        font = None
    if font is None:
        font = ImageFont.load_default()
        scale = 8
    else:
        scale = 1
    left, top, right, bottom = font.getbbox(text)
    fallback = Image.new("RGBA", (max(1, right - left) + 24, max(1, bottom - top) + 24), (0, 0, 0, 0))
    ImageDraw.Draw(fallback).text((12 - left, 12 - top), text, font=font, fill=ink)
    if scale > 1:
        size = (fallback.width * scale, fallback.height * scale)
        resampling = getattr(Image, "Resampling", Image).LANCZOS
        fallback = fallback.resize(size, resampling)
    return _trim(fallback)


def sign_pdf(source, signature, place, pages, cfg):
    """place: (left, top, width) as parts of the page as it is shown. Returns the new file."""
    data = io.BytesIO()
    signature.save(data, "PNG")
    folder = resolve_out_dir(source, cfg)
    target = get_unique_output_path(folder, os.path.splitext(os.path.basename(source))[0] + "_ttd", ".pdf", False)
    with fitz.open(source) as pdf:
        for number in pages:
            page = pdf[number]
            width = page.rect.width * place[2]
            shown = fitz.Rect(0, 0, width, width * signature.height / signature.width) + (
                page.rect.width * place[0], page.rect.height * place[1],
                page.rect.width * place[0], page.rect.height * place[1])
            page.wrap_contents()
            page.insert_image(shown * page.derotation_matrix, stream=data.getvalue(), rotate=page.rotation,
                              keep_proportion=True)
        pdf.save(target, garbage=3, deflate=True)
    return target


class _Pad(QtWidgets.QWidget):
    """Draw with mouse, touch or pen."""

    changed = QtCore.pyqtSignal()

    def __init__(self):
        super(_Pad, self).__init__()
        self.strokes = []
        self.setFixedHeight(130)
        self.setCursor(Qt.CrossCursor)
        self.setAccessibleName("Area gambar tanda tangan")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.strokes.append([event.localPos()])
            self.update()

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton and self.strokes:
            self.strokes[-1].append(event.localPos())
            self.update()

    def mouseReleaseEvent(self, _event):
        self.changed.emit()

    def clear(self):
        self.strokes = []
        self.update()
        self.changed.emit()

    def _draw(self, painter, ink, scale=1.0):
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        painter.setPen(QtGui.QPen(QtGui.QColor(ink), 3 * scale, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        for stroke in self.strokes:
            points = [QtCore.QPointF(point.x() * scale, point.y() * scale) for point in stroke]
            if len(points) == 1:
                painter.drawPoint(points[0])
                continue
            path = QtGui.QPainterPath(points[0])
            for first, second in zip(points[1:], points[2:]):
                path.quadTo(first, (first + second) / 2)
            path.lineTo(points[-1])
            painter.drawPath(path)

    def picture(self, ink):
        if not self.strokes:
            return None
        image = QtGui.QImage(self.width() * 4, self.height() * 4, QtGui.QImage.Format_ARGB32)
        image.fill(Qt.transparent)
        painter = QtGui.QPainter(image)
        self._draw(painter, ink, 4.0)
        painter.end()
        return _trim(_to_pil(image))

    def paintEvent(self, _event):
        colors = _active_theme_palette()
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        painter.setPen(QtGui.QPen(QtGui.QColor(colors["border"]), 1))
        painter.setBrush(QtGui.QColor("#ffffff"))  # paper
        painter.drawRoundedRect(QtCore.QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 9, 9)
        self._draw(painter, "#101010")


class _Page(QtWidgets.QWidget):
    """The page with the signature on it; drag it or use the arrow keys."""

    moved = QtCore.pyqtSignal()

    def __init__(self):
        super(_Page, self).__init__()
        self.setMinimumSize(300, 340)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Halaman PDF. Geser tanda tangan dengan mouse atau tombol panah.")
        self.page = QtGui.QPixmap()
        self.signature = None
        self.place = [0.58, 0.78, 0.28]
        self._grab = None

    def _sheet(self):
        size = QtCore.QSizeF(self.page.size()).scaled(QtCore.QSizeF(self.width() - 8, self.height() - 8),
                                                      Qt.KeepAspectRatio)
        return QtCore.QRectF(QtCore.QPointF((self.width() - size.width()) / 2, (self.height() - size.height()) / 2), size)

    def _box(self):
        sheet = self._sheet()
        width = sheet.width() * self.place[2]
        return QtCore.QRectF(sheet.left() + sheet.width() * self.place[0], sheet.top() + sheet.height() * self.place[1],
                             width, width * self.signature.height() / max(1, self.signature.width()))

    def keep_inside(self):
        if self.signature is None or self.page.isNull():
            return
        sheet = self._sheet()
        tall = sheet.width() * self.place[2] * self.signature.height() / max(1, self.signature.width()) / sheet.height()
        self.place[0] = min(max(0.0, self.place[0]), max(0.0, 1 - self.place[2]))
        self.place[1] = min(max(0.0, self.place[1]), max(0.0, 1 - tall))
        self.update()

    def mousePressEvent(self, event):
        if self.signature is None or event.button() != Qt.LeftButton:
            return
        box = self._box()
        self._grab = event.localPos() - box.topLeft() if box.contains(event.localPos()) else \
            QtCore.QPointF(box.width() / 2, box.height() / 2)
        self.mouseMoveEvent(event)

    def mouseMoveEvent(self, event):
        if self._grab is None:
            return
        sheet, corner = self._sheet(), event.localPos() - self._grab
        self.place[0] = (corner.x() - sheet.left()) / sheet.width()
        self.place[1] = (corner.y() - sheet.top()) / sheet.height()
        self.keep_inside()

    def mouseReleaseEvent(self, _event):
        self._grab = None

    def keyPressEvent(self, event):
        step = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}.get(event.key())
        if step is None:
            super(_Page, self).keyPressEvent(event)
            return
        size = 0.002 if event.modifiers() & Qt.ShiftModifier else 0.01
        self.place[0] += step[0] * size
        self.place[1] += step[1] * size
        self.keep_inside()

    def paintEvent(self, _event):
        colors = _active_theme_palette()
        painter = QtGui.QPainter(self)
        painter.setRenderHints(QtGui.QPainter.Antialiasing | QtGui.QPainter.SmoothPixmapTransform)
        if self.page.isNull():
            return
        sheet = self._sheet()
        painter.drawPixmap(sheet, self.page, QtCore.QRectF(self.page.rect()))
        painter.setPen(QtGui.QPen(QtGui.QColor(colors.get("focus", colors["accent"]) if self.hasFocus()
                                               else colors["border"]), 2 if self.hasFocus() else 1))
        painter.drawRect(sheet)
        if self.signature is not None:
            box = self._box()
            painter.drawPixmap(box, self.signature, QtCore.QRectF(self.signature.rect()))
            painter.setPen(QtGui.QPen(QtGui.QColor("#1237a6"), 1, Qt.DashLine))
            painter.drawRect(box)


class SignPdfDialog(QtWidgets.QDialog):
    def __init__(self, path, cfg=None, parent=None):
        super(SignPdfDialog, self).__init__(parent)
        self.path, self.cfg, self.output_path = path, cfg or {}, ""
        self.pdf = fitz.open(path)
        if self.pdf.needs_pass:
            self.pdf.close()
            raise ValueError("PDF terkunci. Buka password-nya dulu.")
        self.photo = ""
        self.resize(900, 660)
        root = _setup_filee_dialog(self, "Dropora — Tanda Tangan PDF", "Tanda Tangan PDF",
                                   "Gambar, ketik, atau pilih foto tanda tangan, lalu geser ke tempatnya.")
        columns = QtWidgets.QHBoxLayout()
        columns.setSpacing(18)
        self.view = _Page()
        columns.addWidget(self.view, 1)
        side = QtWidgets.QWidget()
        side.setFixedWidth(310)
        panel = QtWidgets.QVBoxLayout(side)
        panel.setContentsMargins(0, 0, 0, 0)
        panel.setSpacing(10)
        columns.addWidget(side)
        root.addLayout(columns, 1)

        self.cb_kind = QtWidgets.QComboBox()
        self.cb_kind.addItems(["Gambar sendiri", "Ketik nama", "Foto tanda tangan"])
        self.cb_kind.setAccessibleName("Jenis tanda tangan")
        panel.addWidget(self.cb_kind)
        self.stack = QtWidgets.QStackedWidget()
        self.pad = _Pad()
        draw = QtWidgets.QWidget()
        box = QtWidgets.QVBoxLayout(draw)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(self.pad)
        clear = QtWidgets.QPushButton("Ulangi")
        clear.setAutoDefault(False)
        clear.clicked.connect(self.pad.clear)
        box.addWidget(clear)
        self.stack.addWidget(draw)
        typed = QtWidgets.QWidget()
        box = QtWidgets.QVBoxLayout(typed)
        box.setContentsMargins(0, 0, 0, 0)
        self.ed_name = QtWidgets.QLineEdit()
        self.ed_name.setPlaceholderText("Nama Anda")
        self.ed_name.setAccessibleName("Nama Anda")
        self.ed_name.setMaxLength(60)
        self.cb_font = QtWidgets.QComboBox()
        self.cb_font.setAccessibleName("Gaya huruf")
        families = QtGui.QFontDatabase().families()
        self.cb_font.addItems([name for name in _FONTS if name in families] or [self.font().family()])
        box.addWidget(self.ed_name)
        box.addWidget(self.cb_font)
        box.addStretch()
        self.stack.addWidget(typed)
        photo = QtWidgets.QWidget()
        box = QtWidgets.QVBoxLayout(photo)
        box.setContentsMargins(0, 0, 0, 0)
        pick = QtWidgets.QPushButton("Pilih foto...")
        pick.setAutoDefault(False)
        pick.clicked.connect(self._pick_photo)
        self.chk_color = QtWidgets.QCheckBox("Pertahankan warna asli")
        box.addWidget(pick)
        box.addWidget(self.chk_color)
        box.addStretch()
        self.stack.addWidget(photo)
        panel.addWidget(self.stack)

        form = QtWidgets.QFormLayout()
        form.setSpacing(9)
        self.cb_ink = QtWidgets.QComboBox()
        for label, color in INKS:
            self.cb_ink.addItem(label, color)
        self.sp_width = QtWidgets.QSpinBox()
        self.sp_width.setRange(5, 90)
        self.sp_width.setValue(28)
        self.sp_width.setSuffix(" %")
        self.sp_page = QtWidgets.QSpinBox()
        self.sp_page.setRange(1, len(self.pdf))
        self.sp_page.setValue(len(self.pdf))
        self.sp_page.setSuffix(" / {0}".format(len(self.pdf)))
        for label, widget in (("Tinta:", self.cb_ink), ("Lebar:", self.sp_width), ("Halaman:", self.sp_page)):
            widget.setAccessibleName(label.rstrip(":"))
            form.addRow(label, widget)
        panel.addLayout(form)
        self.chk_all = QtWidgets.QCheckBox("Pasang di semua halaman")
        panel.addWidget(self.chk_all)
        note = QtWidgets.QLabel("Ini gambar tanda tangan, bukan tanda tangan digital bersertifikat.")
        note.setObjectName("MutedText")
        note.setWordWrap(True)
        panel.addWidget(note)
        panel.addStretch()
        footer = _make_footer_buttons(self, "Simpan Salinan", self._save)
        self.btn_save = footer.itemAt(footer.count() - 1).widget()
        root.addLayout(footer)

        self.cb_kind.currentIndexChanged.connect(self.stack.setCurrentIndex)
        for signal in (self.cb_kind.currentIndexChanged, self.pad.changed, self.ed_name.textChanged,
                       self.cb_font.currentIndexChanged, self.cb_ink.currentIndexChanged, self.chk_color.toggled):
            signal.connect(self._refresh)
        self.sp_width.valueChanged.connect(self._resize_signature)
        self.sp_page.valueChanged.connect(self._show_page)
        self.signature = None
        self._show_page()
        self._refresh()

    def _show_page(self, *_args):
        page = self.pdf[self.sp_page.value() - 1]
        zoom = 1400.0 / max(page.rect.width, page.rect.height)
        pixels = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
        image = QtGui.QImage(pixels.samples, pixels.width, pixels.height, pixels.stride, QtGui.QImage.Format_RGB888)
        self.view.page = QtGui.QPixmap.fromImage(image.copy())
        self.view.keep_inside()
        self.view.update()

    def _resize_signature(self, percent):
        self.view.place[2] = percent / 100.0
        self.view.keep_inside()

    def _pick_photo(self):
        path, _kind = QtWidgets.QFileDialog.getOpenFileName(
            self, "Pilih foto tanda tangan", open_folder(), "Gambar (*.png *.jpg *.jpeg *.webp *.bmp)")
        if path:
            self.photo = path
            self._refresh()

    def _refresh(self, *_args):
        ink = self.cb_ink.currentData()
        kind = self.cb_kind.currentIndex()
        self.signature = None
        if kind == 0:
            self.signature = self.pad.picture(ink)
        elif kind == 1 and self.ed_name.text().strip():
            self.signature = signature_from_text(self.ed_name.text().strip(), self.cb_font.currentText(), ink)
        elif kind == 2 and self.photo:
            try:
                self.signature = signature_from_photo(self.photo, None if self.chk_color.isChecked() else ink)
            except (OSError, ValueError) as error:
                self.photo = ""
                QtWidgets.QMessageBox.warning(self, "Tanda Tangan PDF", str(error))
        if self.signature is None:
            self.view.signature = None
        else:
            data = io.BytesIO()
            self.signature.save(data, "PNG")
            picture = QtGui.QPixmap()
            picture.loadFromData(data.getvalue())
            self.view.signature = picture
        self.btn_save.setEnabled(self.signature is not None)
        self.view.keep_inside()
        self.view.update()

    def _save(self):
        pages = list(range(len(self.pdf))) if self.chk_all.isChecked() else [self.sp_page.value() - 1]
        signature, place = self.signature, tuple(self.view.place)
        task = run_file_task(self, "Menandatangani PDF", [self.path],
                             lambda path: sign_pdf(path, signature, place, pages, self.cfg))
        if task.failed:
            QtWidgets.QMessageBox.warning(self, "Tanda Tangan PDF", str(task.failed[0][1]))
        elif task.created:
            self.output_path = task.created[0]
            self.accept()

    def done(self, result):
        self.pdf.close()
        super(SignPdfDialog, self).done(result)
