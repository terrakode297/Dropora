# -*- coding: utf-8 -*-
"""Small reusable widgets: elided labels and background thumbnails."""

import os

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt

from .icons import get_svg_icon
from .win7_compat import readable_color

IMAGE_THUMB_EXTS = {
    ".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".ico", ".heic", ".heif",
}


class ElidedLabel(QtWidgets.QLabel):
    """Single-line label that shortens long text instead of widening its parent."""

    def __init__(self, text="", mode=Qt.ElideMiddle, parent=None):
        super(ElidedLabel, self).__init__(parent)
        self._full = ""
        self._mode = mode
        self.setTextFormat(Qt.PlainText)
        self.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Fixed)
        self.setMinimumWidth(40)
        self.set_full_text(text)

    def set_full_text(self, text):
        self._full = str(text)
        self.setToolTip(self._full)
        self._elide()

    def full_text(self):
        return self._full

    def _elide(self):
        self.setText(self.fontMetrics().elidedText(self._full, self._mode, max(10, self.width())))

    def resizeEvent(self, event):
        super(ElidedLabel, self).resizeEvent(event)
        self._elide()

    def changeEvent(self, event):
        super(ElidedLabel, self).changeEvent(event)
        if event.type() in (QtCore.QEvent.FontChange, QtCore.QEvent.StyleChange):
            self._elide()


class FlowLayout(QtWidgets.QLayout):
    """Left to right, wrapping to as many lines as the width needs."""

    def __init__(self, spacing=8):
        super(FlowLayout, self).__init__()
        self._items = []
        self.setSpacing(spacing)
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(Qt.Orientation(0))

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._arrange(QtCore.QRect(0, 0, width, 0), False)

    def setGeometry(self, rect):
        super(FlowLayout, self).setGeometry(rect)
        self._arrange(rect, True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QtCore.QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _arrange(self, rect, apply):
        x, y, line = rect.x(), rect.y(), 0
        for item in self._items:
            hint = item.sizeHint()
            if x > rect.x() and x + hint.width() > rect.right() + 1:
                x, y, line = rect.x(), y + line + self.spacing(), 0
            if apply:
                item.setGeometry(QtCore.QRect(QtCore.QPoint(x, y), hint))
            x += hint.width() + self.spacing()
            line = max(line, hint.height())
        return y + line - rect.y()


class SectionTabs(QtWidgets.QWidget):
    """A page split into short sections, chosen with pills instead of one long scroll."""

    def __init__(self, header, sections, palette):
        """sections: [(title, icon name, widget)]"""
        super(SectionTabs, self).__init__()
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        lay.addLayout(header)
        holder = QtWidgets.QWidget()
        policy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Minimum)
        policy.setHeightForWidth(True)
        holder.setSizePolicy(policy)
        bar = FlowLayout(7)
        holder.setLayout(bar)
        self.stack = QtWidgets.QStackedWidget()
        self.buttons = []
        group = QtWidgets.QButtonGroup(self)
        for index, (title, icon, widget) in enumerate(sections):
            button = QtWidgets.QPushButton(" " + title.replace("&", "&&"))
            button.setObjectName("TypeChip")
            button.setCheckable(True)
            button.setAutoDefault(False)
            button.setCursor(Qt.PointingHandCursor)
            button.setProperty("icon_name", icon)
            button.clicked.connect(lambda _c=False, i=index: self.show_section(i))
            group.addButton(button)
            bar.addWidget(button)
            self.buttons.append(button)
            self.stack.addWidget(widget)
        lay.addWidget(holder)
        lay.addWidget(self.stack, 1)
        self._palette = palette
        self.show_section(0)

    def show_section(self, index):
        self.stack.setCurrentIndex(index)
        self.buttons[index].setChecked(True)
        self.update_palette(self._palette)

    def update_palette(self, palette):
        self._palette = palette
        strong = readable_color(palette["accentStrong"], palette["accentSoft"])
        for button in self.buttons:
            button.setIcon(get_svg_icon(button.property("icon_name"),
                                        strong if button.isChecked() else palette["textSecondary"], 15))


class _ThumbSignals(QtCore.QObject):
    done = QtCore.pyqtSignal(str, QtGui.QImage)


class _ThumbJob(QtCore.QRunnable):
    def __init__(self, key, path, side):
        super(_ThumbJob, self).__init__()
        self.key = key
        self.path = path
        self.side = side
        self.signals = _ThumbSignals()

    def run(self):
        image = QtGui.QImage()
        try:
            image = self._load()
        except Exception:
            # A damaged or unsupported file simply keeps its format badge.
            image = QtGui.QImage()
        try:
            self.signals.done.emit(self.key, image)
        except RuntimeError:
            pass  # The window was closed while loading.

    def _load(self):
        if os.path.splitext(self.path)[1].lower() == ".pdf":
            import fitz
            doc = fitz.open(self.path)
            try:
                if doc.needs_pass or not len(doc):
                    return QtGui.QImage()
                page = doc.load_page(0)
                zoom = self.side / max(1.0, page.rect.width, page.rect.height)
                pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
                return QtGui.QImage(pix.samples, pix.width, pix.height, pix.stride,
                                    QtGui.QImage.Format_RGB888).copy()
            finally:
                doc.close()
        from PIL import Image, ImageOps
        with Image.open(self.path) as source:
            # JPEG decodes directly at reduced size, so large photos stay cheap.
            source.draft("RGB", (self.side, self.side))
            thumb = source.copy()
        thumb.thumbnail((self.side, self.side))
        thumb = ImageOps.exif_transpose(thumb).convert("RGBA")
        data = thumb.tobytes("raw", "RGBA")
        return QtGui.QImage(data, thumb.width, thumb.height, thumb.width * 4, QtGui.QImage.Format_RGBA8888).copy()


class ThumbnailLoader(QtCore.QObject):
    """Loads thumbnails off the UI thread and remembers the most recent ones."""
    ready = QtCore.pyqtSignal(str, QtGui.QPixmap)
    LIMIT = 200

    def __init__(self, side=84, parent=None):
        super(ThumbnailLoader, self).__init__(parent)
        self.side = side
        self._cache = {}
        self._pending = {}
        self._pool = QtCore.QThreadPool(self)
        self._pool.setMaxThreadCount(2)

    @staticmethod
    def _key(path):
        stat = os.stat(path)
        return "{0}|{1}|{2}".format(path, int(stat.st_mtime), stat.st_size)

    def request(self, path):
        """Return a cached pixmap, or None and emit ``ready(path, pixmap)`` later."""
        ext = os.path.splitext(path)[1].lower()
        if ext not in IMAGE_THUMB_EXTS and ext != ".pdf":
            return None
        try:
            key = self._key(path)
        except OSError:
            return None
        if key in self._cache:
            return self._cache[key]
        if key not in self._pending:
            job = _ThumbJob(key, path, self.side)
            self._pending[key] = (path, job.signals)
            job.signals.done.connect(self._finished)
            self._pool.start(job)
        return None

    def _finished(self, key, image):
        path, _signals = self._pending.pop(key, ("", None))
        if len(self._cache) >= self.LIMIT:
            self._cache.pop(next(iter(self._cache)))
        self._cache[key] = None if image.isNull() else QtGui.QPixmap.fromImage(image)
        if path and self._cache[key] is not None:
            self.ready.emit(path, self._cache[key])


def rounded_thumb(pixmap, size, radius, ratio=1.0):
    """Center-crop a thumbnail into a rounded square."""
    side = int(round(size * ratio))
    scaled = pixmap.scaled(side, side, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    out = QtGui.QPixmap(side, side)
    out.fill(Qt.transparent)
    painter = QtGui.QPainter(out)
    painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
    clip = QtGui.QPainterPath()
    clip.addRoundedRect(0, 0, side, side, radius * ratio, radius * ratio)
    painter.setClipPath(clip)
    painter.drawPixmap((side - scaled.width()) // 2, (side - scaled.height()) // 2, scaled)
    painter.end()
    out.setDevicePixelRatio(ratio)
    return out
