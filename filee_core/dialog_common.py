# -*- coding: utf-8 -*-
"""
Shared building blocks for Dropora tool dialogs: window chrome, cards,
footers, image loading and quality-preserving saves, plus a cancellable
background task used by multi-file tools.
Strictly Python 3.8 compatible.
"""

import os
import tempfile
import threading

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QImage, QPixmap

try:
    from PIL import Image
    HAS_PIL = True
except Exception:
    HAS_PIL = False

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except Exception:
    pass

try:
    from psd_tools import PSDImage
    HAS_PSD = True
except Exception:
    HAS_PSD = False

from .converters import get_unique_output_path, resolve_out_dir
from .glass import install_ambient
from .i18n import translate_qt_tree
from .win7_compat import active_theme_palette, get_resource_path, load_config

WRITABLE_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff")


def _active_theme_palette():
    try:
        return active_theme_palette()
    except Exception:
        return {"page": "#1B1B19", "surface": "#262624", "surfaceAlt": "#31312E", "accent": "#7F77DD", "border": "#454542", "warning": "#EF9F27", "success": "#5DCAA5", "error": "#F09595"}


def _setup_filee_dialog(dlg, win_title, heading, subtext=""):
    """Applies unified Dropora chrome (icon, margins, header) to all Donut tool dialogs."""
    dlg.setWindowTitle(win_title)
    dlg.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
    dlg.setSizeGripEnabled(True)
    install_ambient(dlg)
    icon_p = get_resource_path(os.path.join("assets", "filee.ico"))
    if os.path.exists(icon_p):
        dlg.setWindowIcon(QtGui.QIcon(icon_p))
    root = QtWidgets.QVBoxLayout(dlg)
    root.setContentsMargins(20, 18, 20, 18)
    root.setSpacing(12)
    hdr = QtWidgets.QVBoxLayout()
    hdr.setSpacing(2)
    lbl_h = QtWidgets.QLabel(heading)
    lbl_h.setObjectName("SectionTitle")
    hdr.addWidget(lbl_h)
    if subtext:
        lbl_s = QtWidgets.QLabel(subtext)
        lbl_s.setObjectName("MutedText")
        lbl_s.setTextFormat(Qt.PlainText)
        lbl_s.setWordWrap(True)
        lbl_s.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred)
        hdr.addWidget(lbl_s)
    root.addLayout(hdr)
    # Respect the active display at normal and elevated DPI. Run once more after
    # the constructor has added its content, because sizeHint can grow then.
    def clamp_initial_size():
        if not dlg or dlg.isHidden():
            return
        screen = dlg.screen()
        if screen is None:
            return
        available = screen.availableGeometry()
        max_width = max(420, available.width() - 32)
        max_height = max(320, available.height() - 48)
        dlg.resize(min(dlg.width(), max_width), min(dlg.height(), max_height))
    QtCore.QTimer.singleShot(0, clamp_initial_size)
    # Tool dialogs contain older, literal labels. Translate after construction
    # and keep a light watcher while open so status/preview labels are covered.
    lang = str(load_config().get("language", "id") or "id")
    if lang == "en":
        timer = QtCore.QTimer(dlg)
        timer.setInterval(450)
        was_visible = [False]
        def translate_visible_dialog():
            if dlg.isVisible():
                was_visible[0] = True
                translate_qt_tree(dlg, lang)
            elif was_visible[0]:
                timer.stop()
        timer.timeout.connect(translate_visible_dialog)
        timer.start()
    return root


def _make_card_frame(margins=(14, 12, 14, 12), spacing=10):
    card = QtWidgets.QFrame()
    card.setObjectName("Card")
    lay = QtWidgets.QVBoxLayout(card)
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    return card, lay


def _scroll_dialog_body(dialog, root):
    """Keep the primary buttons visible when long forms exceed the screen."""
    scroll = QtWidgets.QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setMinimumHeight(120)
    content = QtWidgets.QWidget()
    body = QtWidgets.QVBoxLayout(content)
    body.setContentsMargins(0, 0, 4, 0)
    body.setSpacing(root.spacing())
    scroll.setWidget(content)
    root.addWidget(scroll, 1)
    screen = dialog.screen().availableGeometry()
    dialog.resize(min(dialog.width(), screen.width() - 32),
                  min(dialog.height(), screen.height() - 64))
    return body


def _make_footer_buttons(dlg, ok_text, ok_slot, cancel_text="Batal", extra_left=None):
    row = QtWidgets.QHBoxLayout()
    row.setSpacing(8)
    if extra_left:
        for w in extra_left:
            row.addWidget(w)
    row.addStretch()
    btn_c = QtWidgets.QPushButton(cancel_text)
    btn_c.setCursor(Qt.PointingHandCursor)
    btn_c.clicked.connect(dlg.reject)
    btn_ok = QtWidgets.QPushButton(ok_text)
    btn_ok.setObjectName("PrimaryBtn")
    btn_ok.setCursor(Qt.PointingHandCursor)
    btn_ok.setDefault(True)
    btn_ok.clicked.connect(ok_slot)
    row.addWidget(btn_c)
    row.addWidget(btn_ok)
    return row


def _open_image_safe(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".psd", ".psb") and HAS_PSD:
        return PSDImage.open(path).composite()
    return Image.open(path)


def _pil_to_qpixmap(pil_img):
    rgba = pil_img.convert("RGBA")
    data = rgba.tobytes("raw", "RGBA")
    qimg = QImage(data, rgba.width, rgba.height, QImage.Format_RGBA8888)
    return QPixmap.fromImage(qimg.copy())


def _qpixmap_to_pil(pixmap):
    image = pixmap.toImage().convertToFormat(QImage.Format_RGBA8888)
    bits = image.constBits()
    bits.setsize(image.byteCount())
    pil = Image.frombuffer("RGBA", (image.width(), image.height()), bytes(bits), "raw", "RGBA",
                           image.bytesPerLine(), 1)
    return pil if pixmap.hasAlpha() else pil.convert("RGB")


def _has_alpha(image):
    return image.mode in ("RGBA", "LA", "PA") or (image.mode == "P" and "transparency" in image.info)


def _to_rgb(image, background=(255, 255, 255)):
    """Flatten onto a solid color; plain convert('RGB') would expose hidden pixels."""
    if not _has_alpha(image):
        return image.convert("RGB")
    rgba = image.convert("RGBA")
    flat = Image.new("RGB", rgba.size, background)
    flat.paste(rgba, mask=rgba.getchannel("A"))
    return flat


def _matching_icc(image):
    """Return the source profile only while the pixels are still in its color space."""
    icc = image.info.get("icc_profile")
    return icc if icc and image.mode in ("RGB", "RGBA", "P", "PA") else None


def _save_pil_preserve_quality(pil_img, out_path, cfg):
    ext = os.path.splitext(out_path)[1].lower()
    dpi = cfg.get("crop_output_dpi")
    metadata = {"dpi": (dpi, dpi)} if dpi else {}
    icc = _matching_icc(pil_img)
    if icc:
        metadata["icc_profile"] = icc
    if ext in (".jpg", ".jpeg"):
        kw = {"quality": int(cfg.get("jpeg_quality", 98)), "optimize": True}
        if cfg.get("jpeg_subsampling_444", True):
            kw["subsampling"] = 0
        _to_rgb(pil_img).save(out_path, "JPEG", **kw, **metadata)
    elif ext == ".webp":
        metadata.pop("dpi", None)
        if dpi:
            from PIL.TiffImagePlugin import IFDRational
            exif = Image.Exif()
            exif[282] = exif[283] = IFDRational(dpi)
            exif[296] = 2
            metadata["exif"] = exif.tobytes()
        if pil_img.mode not in ("RGB", "RGBA"):
            pil_img = pil_img.convert("RGBA" if _has_alpha(pil_img) else "RGB")
        pil_img.save(out_path, "WEBP", quality=int(cfg.get("webp_quality", 95)),
                     lossless=bool(cfg.get("webp_lossless", False)), method=4, **metadata)
    elif ext == ".bmp":
        metadata.pop("icc_profile", None)
        _to_rgb(pil_img).save(out_path, "BMP", **metadata)
    elif ext in (".tif", ".tiff"):
        pil_img.save(out_path, "TIFF", compression="tiff_deflate", **metadata)
    else:
        if pil_img.mode == "CMYK":
            pil_img = pil_img.convert("RGB")
            pil_img.info.pop("icc_profile", None)
        pil_img.save(out_path, "PNG", compress_level=3, **metadata)


def write_image_output(image, source_path, suffix, cfg, dpi=None, ext=None):
    """
    Save next to the source (or in the configured folder) through a temporary file,
    so an interrupted save never leaves a half-written result. Returns the path.
    """
    out_dir = resolve_out_dir(source_path, cfg)
    stem, src_ext = os.path.splitext(os.path.basename(source_path))
    ext = (ext or src_ext).lower() if ext else src_ext
    if ext.lower() not in WRITABLE_IMAGE_EXTS:
        ext = ".png"
    overwrite = bool(cfg.get("overwrite_existing", False))
    destination = get_unique_output_path(out_dir, stem + suffix, ext, overwrite)
    pending = None
    try:
        with tempfile.NamedTemporaryFile(dir=out_dir, suffix=ext, prefix=".filee_", delete=False) as tmp:
            pending = tmp.name
        _save_pil_preserve_quality(image, pending, dict(cfg, crop_output_dpi=dpi) if dpi else cfg)
        if overwrite:
            os.replace(pending, destination)
        else:
            # Windows rename fails if another process has created the destination.
            os.rename(pending, destination)
        pending = None
    finally:
        if pending and os.path.exists(pending):
            try:
                os.unlink(pending)
            except OSError:
                pass
    return destination


def _save_image_output(dialog, image, source_path, suffix, dpi=None, ext=None):
    QtWidgets.QApplication.setOverrideCursor(Qt.WaitCursor)
    try:
        destination = write_image_output(image, source_path, suffix, dialog.cfg, dpi, ext)
    except (OSError, ValueError) as exc:
        QtWidgets.QApplication.restoreOverrideCursor()
        QtWidgets.QMessageBox.warning(dialog, "Simpan Gambar", "Gagal menyimpan gambar.\n" + str(exc))
        return
    QtWidgets.QApplication.restoreOverrideCursor()
    dialog.output_path = destination
    dialog.accept()


class FileTaskThread(QtCore.QThread):
    """Run ``work(path)`` for each file off the UI thread; collects results and errors."""
    progressed = QtCore.pyqtSignal(int, str)

    def __init__(self, paths, work, parent=None):
        super(FileTaskThread, self).__init__(parent)
        self.paths = list(paths)
        self.work = work
        self.created = []
        self.failed = []
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    @property
    def cancelled(self):
        return self._cancel.is_set()

    def run(self):
        for index, path in enumerate(self.paths):
            if self._cancel.is_set():
                break
            self.progressed.emit(index, os.path.basename(path))
            try:
                self.created.append(self.work(path))
            except Exception as exc:  # One bad file must not stop the rest; it is reported.
                self.failed.append((path, str(exc) or exc.__class__.__name__))


def run_file_task(parent, title, paths, work):
    """Modal, cancellable progress for a multi-file task. Returns the finished thread."""
    progress = QtWidgets.QProgressDialog(title, "Batal", 0, len(paths), parent)
    progress.setWindowTitle("Dropora")
    progress.setWindowModality(Qt.WindowModal)
    progress.setMinimumDuration(0)
    progress.setMinimumWidth(380)
    progress.setAutoClose(False)
    progress.setAutoReset(False)
    task = FileTaskThread(paths, work)
    loop = QtCore.QEventLoop()

    def show(index, name):
        progress.setValue(index)
        progress.setLabelText("{0}\n{1} / {2}  ·  {3}".format(
            title, index + 1, len(paths),
            progress.fontMetrics().elidedText(name, Qt.ElideMiddle, 300)))

    task.progressed.connect(show)
    task.finished.connect(loop.quit)
    progress.canceled.connect(task.cancel)
    task.start()
    progress.show()
    loop.exec_()
    task.wait()
    progress.close()
    progress.deleteLater()
    return task
