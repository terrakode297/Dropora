# -*- coding: utf-8 -*-
"""
Visual image crop: rectangle, fixed ratios, circle, passport-photo sizes and
four-corner perspective, with zoom, pan, undo/redo and "apply to all files".

All selections are stored in pixels of the original image, never of the preview,
so results always have full resolution. ``render_crop`` is the single code path
for the preview thumbnail, the saved file and batch processing.
Strictly Python 3.8 compatible.
"""

import os

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt, QPoint, QRect, QSize
from PyQt5.QtGui import QColor, QPainter, QPen

try:
    import numpy as np
    from PIL import Image, ImageChops, ImageOps
except Exception:
    pass

from .dialog_common import (
    WRITABLE_IMAGE_EXTS,
    _active_theme_palette,
    _has_alpha,
    _make_card_frame,
    _make_footer_buttons,
    _open_image_safe,
    _pil_to_qpixmap,
    _save_image_output,
    _setup_filee_dialog,
    _to_rgb,
    run_file_task,
    write_image_output,
)

MODE_RECT, MODE_PERSPECTIVE, MODE_CIRCLE = range(3)

RATIOS = [
    ("Bebas (Free)", 0.0),
    ("1 : 1 (Persegi)", 1.0),
    ("16 : 9", 16.0 / 9.0),
    ("4 : 3", 4.0 / 3.0),
    ("3 : 2", 3.0 / 2.0),
    ("3 : 4", 3.0 / 4.0),
    ("2 : 3", 2.0 / 3.0),
    ("9 : 16", 9.0 / 16.0),
    ("4 : 5", 4.0 / 5.0),
    ("5 : 4", 5.0 / 4.0),
    ("21 : 9", 21.0 / 9.0),
    ("Rasio kustom...", None),
]
CUSTOM_RATIO = len(RATIOS) - 1

# (label, width cm, height cm); printed at PHOTO_DPI.
PHOTO_SIZES = [
    ("Tanpa preset", 0, 0),
    ("Pasfoto 2 × 3 cm", 2, 3),
    ("Pasfoto 3 × 4 cm", 3, 4),
    ("Pasfoto 4 × 6 cm", 4, 6),
    ("Paspor / visa 3,5 × 4,5 cm", 3.5, 4.5),
    ("Visa AS 2 × 2 inci", 5.08, 5.08),
    ("Foto 4R 10,2 × 15,2 cm", 10.2, 15.2),
]
PHOTO_DPI = 300
_UNITS = (("px", 0), ("cm", 1.0), ("mm", 0.1), ("inci", 2.54))

ALPHA_EXTS = (".png", ".webp", ".tif", ".tiff")


def photo_pixels(width_cm, height_cm, dpi=PHOTO_DPI):
    return int(round(width_cm * dpi / 2.54)), int(round(height_cm * dpi / 2.54))


def paint_checkerboard(painter, rect, cell=9):
    """Neutral transparency pattern."""
    tile = QtGui.QPixmap(cell * 2, cell * 2)
    tile.fill(QColor("#FFFFFF"))
    p = QPainter(tile)
    p.fillRect(0, 0, cell, cell, QColor("#C9CCD3"))
    p.fillRect(cell, cell, cell, cell, QColor("#C9CCD3"))
    p.end()
    painter.drawTiledPixmap(rect, tile)


def circle_mask(width, height):
    """
    Anti-aliased ellipse coverage as an 8-bit mask. Edge alpha is the pixel's signed
    distance to the outline, computed in strips so huge photos stay within memory.
    """
    out = np.empty((height, width), dtype=np.uint8)
    rx, ry = width / 2.0, height / 2.0
    x = (np.arange(width, dtype=np.float32) + 0.5 - rx) / rx
    x2 = x * x
    gx2 = x2 / (rx * rx)
    for top in range(0, height, 256):
        y = (np.arange(top, min(height, top + 256), dtype=np.float32) + 0.5 - ry) / ry
        y2 = (y * y)[:, None]
        f = np.sqrt(x2 + y2)
        # Distance = (1 - f) / |gradient f|.
        grad = np.sqrt(gx2 + y2 / (ry * ry)) / np.maximum(f, 1e-6)
        distance = (1.0 - f) / np.maximum(grad, 1e-9)
        out[top:top + 256] = (np.clip(distance + 0.5, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
    return Image.fromarray(out, "L")


class CropSpec(object):
    """Everything needed to repeat one crop on another image."""

    def __init__(self, mode=MODE_RECT, box=None, quad=None, source_size=(1, 1), ratio=0.0,
                 fixed_size=False, output_size=None, dpi=None, transparent=True, fill=(255, 255, 255)):
        self.mode = mode
        self.box = box
        self.quad = quad
        self.source_size = source_size
        self.ratio = ratio
        self.fixed_size = fixed_size
        self.output_size = output_size
        self.dpi = dpi
        self.transparent = transparent
        self.fill = fill


def fit_box(center_x, center_y, width, height, image_w, image_h):
    """Integer box of an exact size, moved (not shrunk) to stay inside the image."""
    left = int(round(center_x - width / 2.0))
    top = int(round(center_y - height / 2.0))
    left = max(0, min(image_w - width, left))
    top = max(0, min(image_h - height, top))
    return left, top, left + width, top + height


def ratio_size(width, height, ratio, max_w, max_h):
    """Largest integer size with ``ratio`` that fits both the request and the image."""
    width = min(float(width), height * ratio, max_w, max_h * ratio)
    w = max(1, int(round(width)))
    h = max(1, int(round(w / ratio)))
    if h > max_h:
        h = int(max_h)
        w = max(1, int(round(h * ratio)))
    return min(w, int(max_w)), h


def box_for_image(spec, size):
    """Translate a selection to an image with different dimensions."""
    if tuple(size) == tuple(spec.source_size):
        return spec.box
    src_w, src_h = spec.source_size
    dst_w, dst_h = size
    left, top, right, bottom = spec.box
    w, h = right - left, bottom - top
    cx = (left + right) / 2.0 / src_w * dst_w
    cy = (top + bottom) / 2.0 / src_h * dst_h
    if spec.fixed_size:
        if w > dst_w or h > dst_h:
            raise ValueError("Gambar lebih kecil dari ukuran crop {0} × {1} px.".format(w, h))
    else:
        ratio = 1.0 if spec.mode == MODE_CIRCLE else spec.ratio
        if ratio:
            scale = min(dst_w / float(src_w), dst_h / float(src_h))
            w, h = ratio_size(w * scale, h * scale, ratio, dst_w, dst_h)
        else:
            w = max(1, int(round(w * dst_w / float(src_w))))
            h = max(1, int(round(h * dst_h / float(src_h))))
    return fit_box(cx, cy, w, h, dst_w, dst_h)


def straighten_quad(image, quad, size):
    """Map a convex four-corner selection to an upright rectangle."""
    destination = [QtCore.QPointF(x, y) for x, y in ((0, 0), (size[0], 0), (size[0], size[1]), (0, size[1]))]
    transform = QtGui.QTransform()
    if not is_convex(quad) or not QtGui.QTransform.quadToQuad(
            QtGui.QPolygonF(destination), QtGui.QPolygonF(quad), transform):
        raise ValueError("Geser sudut hingga membentuk bidang yang valid.")
    k = transform.m33()
    if not k:
        raise ValueError("Sudut crop tidak dapat diluruskan.")
    coeffs = tuple(n / k for n in (transform.m11(), transform.m21(), transform.dx(),
                                   transform.m12(), transform.m22(), transform.dy(),
                                   transform.m13(), transform.m23()))
    if image.mode in ("P", "1"):
        image = image.convert("RGBA")
    return image.transform(size, Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BICUBIC)


def is_convex(points):
    for i in range(4):
        a, b, c = (points[(i + j) % 4] for j in range(3))
        cross = (b.x() - a.x()) * (c.y() - b.y()) - (b.y() - a.y()) * (c.x() - b.x())
        if cross <= 0.5:
            return False
    return True


def quad_size(quad):
    a, b, c, d = quad
    return (max(1, int(round(max(QtCore.QLineF(a, b).length(), QtCore.QLineF(d, c).length())))),
            max(1, int(round(max(QtCore.QLineF(a, d).length(), QtCore.QLineF(b, c).length())))))


def render_crop(image, spec):
    """Produce the final image for one crop. Never upsizes unless a print size asks for it."""
    icc = image.info.get("icc_profile") if image.mode in ("RGB", "RGBA", "P") else None
    if spec.mode == MODE_PERSPECTIVE:
        sx = image.width / float(spec.source_size[0])
        sy = image.height / float(spec.source_size[1])
        quad = [QtCore.QPointF(p.x() * sx, p.y() * sy) for p in spec.quad]
        result = straighten_quad(image, quad, spec.output_size or quad_size(quad))
    else:
        result = image.crop(box_for_image(spec, image.size))
        if spec.output_size and result.size != tuple(spec.output_size):
            if result.mode in ("P", "1"):
                result = result.convert("RGBA" if _has_alpha(result) else "RGB")
            result = result.resize(tuple(spec.output_size), Image.LANCZOS)
        if spec.mode == MODE_CIRCLE:
            result = result.convert("RGBA")
            result.putalpha(ImageChops.multiply(result.getchannel("A"), circle_mask(*result.size)))
    if not spec.transparent and _has_alpha(result):
        result = _to_rgb(result, spec.fill)
    result.info.pop("icc_profile", None)
    if icc and result.mode in ("RGB", "RGBA", "P"):
        result.info["icc_profile"] = icc
    return result


def output_extension(source_ext, choice, needs_alpha):
    """Resolve the output format; transparency is never silently lost."""
    ext = choice or source_ext.lower()
    if ext not in WRITABLE_IMAGE_EXTS:
        ext = ".png"
    if needs_alpha and ext not in ALPHA_EXTS:
        ext = ".png"
    return ext


# ---------------------------------------------------------------------------
# CANVASES
# ---------------------------------------------------------------------------
class _CropCanvas(QtWidgets.QWidget):
    def __init__(self, pixmap, parent=None):
        super(_CropCanvas, self).__init__(parent)
        self.orig_pixmap = pixmap
        self.aspect_ratio = 0.0  # 0 = free
        self.dragging = False
        self.start_pt = QPoint()
        self.end_pt = QPoint()
        self.sel_rect = QRect()
        self.custom_box = None
        self.setMinimumSize(420, 320)

    def set_aspect_ratio(self, ratio):
        self.aspect_ratio = ratio
        self.update()

    def _display_rect(self):
        if self.orig_pixmap.isNull():
            return QRect()
        scaled = self.orig_pixmap.size()
        scaled.scale(self.size() - QSize(16, 16), Qt.KeepAspectRatio)
        x = (self.width() - scaled.width()) // 2
        y = (self.height() - scaled.height()) // 2
        return QRect(x, y, scaled.width(), scaled.height())

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self._display_rect().contains(event.pos()):
            self.custom_box = None
            self.dragging = True
            self.start_pt = event.pos()
            self.end_pt = event.pos()
            self.sel_rect = QRect(self.start_pt, self.end_pt)
            self.update()

    def _update_drag(self, point):
        display = self._display_rect()
        x = max(display.left(), min(point.x(), display.right()))
        y = max(display.top(), min(point.y(), display.bottom()))
        if self.aspect_ratio > 0:
            dx, dy = x - self.start_pt.x(), y - self.start_pt.y()
            scale_ratio = (display.width() * self.orig_pixmap.height()
                           / float(display.height() * self.orig_pixmap.width()))
            ratio = self.aspect_ratio * scale_ratio
            width = min(abs(dx) + 1, (abs(dy) + 1) * ratio)
            height = width / ratio
            x = self.start_pt.x() + (round(width) - 1) * (1 if dx >= 0 else -1)
            y = self.start_pt.y() + (round(height) - 1) * (1 if dy >= 0 else -1)
        self.end_pt = QPoint(x, y)
        self.sel_rect = QRect(self.start_pt, self.end_pt).normalized()
        self.update()

    def mouseMoveEvent(self, event):
        if self.dragging:
            self._update_drag(event.pos())

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.dragging:
            self._update_drag(event.pos())
            self.custom_box = self.get_image_crop_box()
            self.sel_rect = QRect()
            self.dragging = False
            self.update()

    def get_image_crop_box(self):
        if self.custom_box is not None:
            return self.custom_box
        disp = self._display_rect()
        if disp.isEmpty() or self.sel_rect.isEmpty():
            return None
        inter = self.sel_rect.intersected(disp)
        if inter.width() < 4 or inter.height() < 4:
            return None
        sx = self.orig_pixmap.width() / float(disp.width())
        sy = self.orig_pixmap.height() / float(disp.height())
        left = int((inter.left() - disp.left()) * sx)
        top = int((inter.top() - disp.top()) * sy)
        right = int((inter.right() + 1 - disp.left()) * sx)
        bottom = int((inter.bottom() + 1 - disp.top()) * sy)
        left = max(0, min(left, self.orig_pixmap.width() - 1))
        top = max(0, min(top, self.orig_pixmap.height() - 1))
        right = max(left + 1, min(right, self.orig_pixmap.width()))
        bottom = max(top + 1, min(bottom, self.orig_pixmap.height()))
        return (left, top, right, bottom)

    def paintEvent(self, event):
        pal = _active_theme_palette()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.fillRect(self.rect(), QColor(pal.get("page", "#1B1B19")))
        disp = self._display_rect()
        if not disp.isEmpty():
            p.drawPixmap(disp, self.orig_pixmap)
        selection = self.sel_rect
        if self.custom_box is not None and not disp.isEmpty():
            left, top, right, bottom = self.custom_box
            sx = disp.width() / float(self.orig_pixmap.width())
            sy = disp.height() / float(self.orig_pixmap.height())
            selection = QRect(disp.x() + int(left * sx), disp.y() + int(top * sy),
                              max(1, int((right - left) * sx)), max(1, int((bottom - top) * sy)))
        if not selection.isEmpty():
            inter = selection.intersected(disp)
            acc = QColor(pal.get("accent", "#7F77DD"))
            p.setPen(QPen(acc, 2, Qt.SolidLine))
            # Darken only the part that will be removed, like a crop shield.
            shield = QColor(0, 0, 0, 150)
            p.save()
            p.setClipRegion(QtGui.QRegion(disp).subtracted(QtGui.QRegion(inter)))
            p.fillRect(disp, shield)
            p.restore()
            p.setBrush(Qt.NoBrush)
            p.drawRect(inter)


class _ImageCropCanvas(_CropCanvas):
    """Crop canvas with an editable selection, zoom, pan and keyboard control."""
    selection_changed = QtCore.pyqtSignal()
    edit_finished = QtCore.pyqtSignal()
    zoom_changed = QtCore.pyqtSignal(float)

    MAX_ZOOM = 16.0
    # Handle index -> (horizontal edge, vertical edge); -1 low side, 1 high side.
    HANDLES = [(-1, -1), (1, -1), (1, 1), (-1, 1), (0, -1), (1, 0), (0, 1), (-1, 0)]

    def __init__(self, pixmap):
        super().__init__(pixmap)
        self.quad = []
        self.perspective = False
        self.circle = False
        self.fixed_size = False
        self.transparent = True
        self.fill = QColor("#FFFFFF")
        self.zoom = 1.0
        self.pan = QtCore.QPointF(0, 0)
        self._handle = None
        self._drag_shape = None
        self._origin = None
        self._pan_from = None
        self._space = False
        self._focus_ring = False
        self._new_from = None
        self._fit_cache = None
        self.setMinimumSize(300, 220)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Area crop")

    # --- geometry -----------------------------------------------------
    def _fit_size(self):
        size = self.orig_pixmap.size()
        size.scale(self.size() - QSize(24, 24), Qt.KeepAspectRatio)
        return size

    def _display_rect(self):
        if self.orig_pixmap.isNull():
            return QRect()
        fit = self._fit_size()
        w, h = int(round(fit.width() * self.zoom)), int(round(fit.height() * self.zoom))
        return QRect(int(round((self.width() - w) / 2.0 + self.pan.x())),
                     int(round((self.height() - h) / 2.0 + self.pan.y())), w, h)

    def _clamp_pan(self):
        fit = self._fit_size()
        limit_x = max(0.0, (fit.width() * self.zoom - self.width()) / 2.0 + 12)
        limit_y = max(0.0, (fit.height() * self.zoom - self.height()) / 2.0 + 12)
        if self.zoom <= 1.0:
            limit_x = limit_y = 0.0
        self.pan = QtCore.QPointF(max(-limit_x, min(limit_x, self.pan.x())),
                                  max(-limit_y, min(limit_y, self.pan.y())))

    def set_zoom(self, zoom, anchor=None):
        zoom = max(1.0, min(self.MAX_ZOOM, zoom))
        if abs(zoom - self.zoom) < 1e-6 or self.orig_pixmap.isNull():
            return
        center = QtCore.QPointF(self.width() / 2.0, self.height() / 2.0)
        anchor = QtCore.QPointF(anchor) if anchor is not None else center
        # Keep the image point under the cursor in place.
        offset = anchor - center - self.pan
        self.pan = anchor - center - offset * (zoom / self.zoom)
        self.zoom = zoom
        self._clamp_pan()
        self.update()
        self.zoom_changed.emit(self.zoom)

    def reset_view(self):
        self.zoom = 1.0
        self.pan = QtCore.QPointF(0, 0)
        self.update()
        self.zoom_changed.emit(self.zoom)

    def _image_point(self, pos):
        d = self._display_rect()
        w, h = self.orig_pixmap.width(), self.orig_pixmap.height()
        return QtCore.QPointF(
            max(0, min(w, (pos.x() - d.x()) * w / float(d.width()))),
            max(0, min(h, (pos.y() - d.y()) * h / float(d.height()))))

    def _view_points(self, points):
        d = self._display_rect()
        sx = d.width() / float(self.orig_pixmap.width())
        sy = d.height() / float(self.orig_pixmap.height())
        return [QtCore.QPointF(d.x() + pt.x() * sx, d.y() + pt.y() * sy) for pt in points]

    @staticmethod
    def _corners(box):
        l, t, r, b = box
        return [QtCore.QPointF(x, y) for x, y in ((l, t), (r, t), (r, b), (l, b))]

    def _points(self):
        if self.perspective:
            return self.quad
        box = self.get_image_crop_box()
        return self._corners(box) if box else []

    def _handle_points(self, points):
        """Corner handles, plus edge handles for rectangular selections."""
        if self.perspective or len(points) != 4:
            return list(points)
        a, b, c, d = points
        return [a, b, c, d, (a + b) / 2, (b + c) / 2, (c + d) / 2, (d + a) / 2]

    @staticmethod
    def _convex(points):
        return is_convex(points)

    # --- state ----------------------------------------------------------
    def _changed(self):
        self.update()
        self.selection_changed.emit()

    def state(self):
        return (self.perspective, self.circle, self.fixed_size, self.aspect_ratio, self.custom_box,
                tuple((p.x(), p.y()) for p in self.quad))

    def restore(self, state):
        self.perspective, self.circle, self.fixed_size, self.aspect_ratio, self.custom_box, quad = state
        self.quad = [QtCore.QPointF(x, y) for x, y in quad]
        self._changed()

    def set_perspective(self, enabled):
        self.perspective = enabled
        if enabled and not self.quad:
            w, h = self.orig_pixmap.width(), self.orig_pixmap.height()
            box = self.custom_box or (w * .08, h * .08, w * .92, h * .92)
            self.quad = self._corners(box)
        self._changed()

    def conform_to_ratio(self, ratio, create=True):
        """Apply a ratio while keeping the current selection's center and size."""
        self.aspect_ratio = ratio
        w, h = self.orig_pixmap.width(), self.orig_pixmap.height()
        box = self.custom_box
        if ratio and (box or create) and w and h:
            if box:
                cx, cy = (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0
                # Preserve area so switching ratios back and forth does not shrink it.
                area = float((box[2] - box[0]) * (box[3] - box[1]))
                want_w, want_h = (area * ratio) ** 0.5, (area / ratio) ** 0.5
            else:
                cx, cy, want_w, want_h = w / 2.0, h / 2.0, w * 0.9, h * 0.9
            size = ratio_size(want_w, max(want_h, want_w / ratio) if box else want_h, ratio, w, h)
            self.custom_box = fit_box(cx, cy, size[0], size[1], w, h)
        self._changed()

    def move_selection(self, dx, dy):
        w, h = self.orig_pixmap.width(), self.orig_pixmap.height()
        points = self._points()
        if not points:
            return
        dx = max(-min(p.x() for p in points), min(w - max(p.x() for p in points), dx))
        dy = max(-min(p.y() for p in points), min(h - max(p.y() for p in points), dy))
        if self.perspective:
            self.quad = [p + QtCore.QPointF(dx, dy) for p in points]
        else:
            l, t, r, b = self.get_image_crop_box()
            dx, dy = int(dx), int(dy)
            self.custom_box = (l + dx, t + dy, r + dx, b + dy)
        self._changed()

    # --- mouse ------------------------------------------------------------
    def _hit_handle(self, pos, points):
        if self.fixed_size and not self.perspective:
            return None
        for i, point in enumerate(self._view_points(self._handle_points(points))):
            if QtCore.QLineF(point, QtCore.QPointF(pos)).length() <= 11:
                return i
        return None

    def mousePressEvent(self, event):
        if self._display_rect().isEmpty():
            return
        if event.button() == Qt.MiddleButton or (event.button() == Qt.LeftButton and self._space):
            self._pan_from = QtCore.QPointF(event.pos()) - self.pan
            self.setCursor(Qt.ClosedHandCursor)
            return
        if event.button() != Qt.LeftButton:
            return
        self.setFocus(Qt.MouseFocusReason)
        points = self._points()
        pt = self._image_point(event.pos())
        self._handle = self._hit_handle(event.pos(), points)
        inside = (points and self._display_rect().contains(event.pos())
                  and QtGui.QPolygonF(points).containsPoint(pt, Qt.OddEvenFill))
        if self._handle is not None or inside:
            self._origin, self._drag_shape = pt, points
        elif not self.perspective and not self.fixed_size and self._display_rect().contains(event.pos()):
            self._new_from = pt

    def _anchored_box(self, anchor, pt):
        """Box from a fixed corner to the pointer; exact ratio in whole pixels."""
        w, h = self.orig_pixmap.width(), self.orig_pixmap.height()
        ax, ay = int(round(anchor.x())), int(round(anchor.y()))
        sx = 1 if pt.x() >= ax else -1
        sy = 1 if pt.y() >= ay else -1
        room_w = (w - ax) if sx > 0 else ax
        room_h = (h - ay) if sy > 0 else ay
        width = min(room_w, abs(int(round(pt.x())) - ax))
        height = min(room_h, abs(int(round(pt.y())) - ay))
        if room_w < 1 or room_h < 1:
            return None
        if self.aspect_ratio:
            width, height = ratio_size(max(1, width), max(1, height), self.aspect_ratio, room_w, room_h)
        width, height = max(1, width), max(1, height)
        x1, y1 = (ax, ay) if sx > 0 else (ax - width, ay)
        if sy < 0:
            y1 = ay - height
        return x1, y1, x1 + width, y1 + height

    def _edit_selection(self, location):
        pt = self._image_point(location)
        points = list(self._drag_shape)
        w, h = self.orig_pixmap.width(), self.orig_pixmap.height()
        if self._handle is None:
            dx = max(-min(p.x() for p in points),
                     min(w - max(p.x() for p in points), round(pt.x() - self._origin.x())))
            dy = max(-min(p.y() for p in points),
                     min(h - max(p.y() for p in points), round(pt.y() - self._origin.y())))
            if self.perspective:
                self.quad = [p + QtCore.QPointF(dx, dy) for p in points]
            else:
                l, t = int(round(points[0].x() + dx)), int(round(points[0].y() + dy))
                bw = int(round(points[2].x() - points[0].x()))
                bh = int(round(points[2].y() - points[0].y()))
                self.custom_box = (l, t, l + bw, t + bh)
        elif self.perspective:
            points[self._handle] = pt
            if not is_convex(points):
                return
            self.quad = points
        else:
            hx, hy = self.HANDLES[self._handle]
            l, t, r, b = points[0].x(), points[0].y(), points[2].x(), points[2].y()
            if hx and hy:
                anchor = QtCore.QPointF(l if hx > 0 else r, t if hy > 0 else b)
                # Do not flip through the anchor while resizing.
                x = max(anchor.x() + 1, pt.x()) if hx > 0 else min(anchor.x() - 1, pt.x())
                y = max(anchor.y() + 1, pt.y()) if hy > 0 else min(anchor.y() - 1, pt.y())
                box = self._anchored_box(anchor, QtCore.QPointF(x, y))
            else:
                box = self._edge_box((l, t, r, b), hx, hy, pt)
            if box is None:
                return
            self.custom_box = box
        self._changed()

    def _edge_box(self, box, hx, hy, pt):
        w, h = self.orig_pixmap.width(), self.orig_pixmap.height()
        l, t, r, b = (int(round(v)) for v in box)
        if hx:
            if hx > 0:
                r = max(l + 1, min(w, int(round(pt.x()))))
            else:
                l = min(r - 1, max(0, int(round(pt.x()))))
        else:
            if hy > 0:
                b = max(t + 1, min(h, int(round(pt.y()))))
            else:
                t = min(b - 1, max(0, int(round(pt.y()))))
        if not self.aspect_ratio:
            return l, t, r, b
        # Keep the opposite edge fixed and grow evenly to both sides across it.
        if hx:
            cy = (t + b) / 2.0
            nw, nh = ratio_size(r - l, 1e9, self.aspect_ratio, r - l, h)
            x1 = l if hx > 0 else r - nw
            _, t, _, b = fit_box(0, cy, nw, nh, 1 << 30, h)
            return x1, t, x1 + nw, b
        cx = (l + r) / 2.0
        nw, nh = ratio_size(1e9, b - t, self.aspect_ratio, w, b - t)
        y1 = t if hy > 0 else b - nh
        l, _, r, _ = fit_box(cx, 0, nw, nh, w, 1 << 30)
        return l, y1, r, y1 + nh

    def mouseMoveEvent(self, event):
        if self._pan_from is not None:
            self.pan = QtCore.QPointF(event.pos()) - self._pan_from
            self._clamp_pan()
            self.update()
        elif self._new_from is not None:
            box = self._anchored_box(self._new_from, self._image_point(event.pos()))
            if box and box[2] - box[0] >= 2 and box[3] - box[1] >= 2:
                self.custom_box = box
                self._changed()
        elif self._drag_shape is not None:
            self._edit_selection(event.pos())
        else:
            self._update_cursor(event.pos())

    def _update_cursor(self, pos):
        if self._space:
            self.setCursor(Qt.OpenHandCursor)
            return
        points = self._points()
        index = self._hit_handle(pos, points)
        if index is not None:
            shapes = [Qt.SizeFDiagCursor, Qt.SizeBDiagCursor, Qt.SizeFDiagCursor, Qt.SizeBDiagCursor,
                      Qt.SizeVerCursor, Qt.SizeHorCursor, Qt.SizeVerCursor, Qt.SizeHorCursor]
            self.setCursor(shapes[index])
        elif points and not self._display_rect().isEmpty() and QtGui.QPolygonF(points).containsPoint(
                self._image_point(pos), Qt.OddEvenFill):
            self.setCursor(Qt.SizeAllCursor)
        else:
            self.setCursor(Qt.CrossCursor)

    def mouseReleaseEvent(self, event):
        if self._pan_from is not None:
            self._pan_from = None
            self._update_cursor(event.pos())
            return
        if event.button() != Qt.LeftButton:
            return
        active = self._drag_shape is not None or self._new_from is not None
        if active:
            self.mouseMoveEvent(event)
        self._drag_shape = self._origin = self._handle = self._new_from = None
        if active:
            self.edit_finished.emit()

    def wheelEvent(self, event):
        steps = event.angleDelta().y() / 120.0
        if steps:
            self.set_zoom(self.zoom * (1.25 ** steps), event.pos())
        event.accept()

    # --- keyboard ---------------------------------------------------------
    def keyPressEvent(self, event):
        moves = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}
        if event.key() in moves:
            step = 10 if event.modifiers() & Qt.ShiftModifier else 1
            dx, dy = moves[event.key()]
            self.move_selection(dx * step, dy * step)
            self.edit_finished.emit()
        elif event.key() == Qt.Key_Space and not event.isAutoRepeat():
            self._space = True
            self.setCursor(Qt.OpenHandCursor)
        elif event.key() in (Qt.Key_Plus, Qt.Key_Equal):
            self.set_zoom(self.zoom * 1.25)
        elif event.key() == Qt.Key_Minus:
            self.set_zoom(self.zoom / 1.25)
        elif event.key() == Qt.Key_0:
            self.reset_view()
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key_Space and not event.isAutoRepeat():
            self._space = False
            self.setCursor(Qt.CrossCursor)
        else:
            super().keyReleaseEvent(event)

    def focusInEvent(self, event):
        # Show the ring for keyboard users only, like :focus-visible.
        self._focus_ring = event.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.ShortcutFocusReason)
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event):
        self._focus_ring = False
        self._space = False
        super().focusOutEvent(event)
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._clamp_pan()

    # --- painting -----------------------------------------------------------
    def _draw_image(self, p, d):
        if self.orig_pixmap.hasAlpha():
            p.save()
            p.setClipRect(self.rect())
            paint_checkerboard(p, QtCore.QRectF(d.intersected(self.rect())))
            p.restore()
        ratio = self.devicePixelRatioF()
        if self.zoom <= 1.0:
            size = d.size() * ratio
            if self._fit_cache is None or self._fit_cache.size() != size:
                # High-quality downscale once per size instead of on every mouse move.
                self._fit_cache = self.orig_pixmap.scaled(size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            p.drawPixmap(d, self._fit_cache)
            return
        visible = d.intersected(self.rect())
        sx = self.orig_pixmap.width() / float(d.width())
        sy = self.orig_pixmap.height() / float(d.height())
        source = QtCore.QRectF((visible.x() - d.x()) * sx, (visible.y() - d.y()) * sy,
                               visible.width() * sx, visible.height() * sy)
        p.drawPixmap(QtCore.QRectF(visible), self.orig_pixmap, source)

    def paintEvent(self, event):
        pal = _active_theme_palette()
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor(pal["page"]))
        d = self._display_rect()
        if d.isEmpty():
            return
        self._draw_image(p, d)
        if self._focus_ring:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(pal.get("focus", pal["accent"])), 2))
            p.drawRect(self.rect().adjusted(1, 1, -1, -1))
        points = self._view_points(self._points())
        if not points:
            return
        polygon = QtGui.QPolygonF(points)
        mask = QtGui.QPainterPath()
        mask.setFillRule(Qt.OddEvenFill)
        mask.addRect(QtCore.QRectF(d))
        mask.addPolygon(polygon)
        mask.closeSubpath()
        p.fillPath(mask, QColor(0, 0, 0, 155))
        round_crop = self.circle and not self.perspective
        if round_crop:
            # What the saved corners will contain: transparency or the solid color.
            corners = QtGui.QPainterPath()
            corners.setFillRule(Qt.OddEvenFill)
            bounds = polygon.boundingRect()
            corners.addRect(bounds)
            corners.addEllipse(bounds)
            p.save()
            p.setClipPath(corners)
            if self.transparent:
                paint_checkerboard(p, bounds)
            else:
                p.fillRect(bounds, self.fill)
            p.restore()
        a, b, c, e = points
        p.setPen(QPen(QColor(255, 255, 255, 120), 1))
        if round_crop:
            p.save()
            clip = QtGui.QPainterPath()
            clip.addEllipse(polygon.boundingRect())
            p.setClipPath(clip)
        for t in (1 / 3.0, 2 / 3.0):
            p.drawLine(a + (b - a) * t, e + (c - e) * t)
            p.drawLine(a + (e - a) * t, b + (c - b) * t)
        if round_crop:
            p.restore()
        p.setBrush(Qt.NoBrush)
        for color, width in ((QColor(0, 0, 0, 150), 3.0), (QColor("#FFFFFF"), 1.5)):
            p.setPen(QPen(color, width))
            if round_crop:
                p.drawEllipse(polygon.boundingRect())
            p.drawPolygon(polygon) if not round_crop else None
        if round_crop:
            p.setPen(QPen(QColor(pal["accent"]), 1, Qt.DashLine))
            p.drawPolygon(polygon)
        locked = self.fixed_size and not self.perspective
        p.setPen(QPen(QColor(pal["accent"]), 1.5))
        p.setBrush(QColor(pal["accent"]) if locked else QColor("#FFFFFF"))
        shown = points if locked else self._handle_points(points)
        for pt in shown:
            p.drawRect(QtCore.QRectF(pt.x() - 4.5, pt.y() - 4.5, 9, 9))

    def perspective_size(self):
        a, b, c, d = self.quad
        return (max(1, round(max(QtCore.QLineF(a, b).length(), QtCore.QLineF(d, c).length()))),
                max(1, round(max(QtCore.QLineF(a, d).length(), QtCore.QLineF(b, c).length()))))

    def straighten(self, image, size):
        destination = self._corners((0, 0, size[0], size[1]))
        transform = QtGui.QTransform()
        if not self._convex(self.quad) or not QtGui.QTransform.quadToQuad(
                QtGui.QPolygonF(destination), QtGui.QPolygonF(self.quad), transform):
            raise ValueError("Geser sudut hingga membentuk bidang yang valid.")
        k = transform.m33()
        if not k:
            raise ValueError("Sudut crop tidak dapat diluruskan.")
        coeffs = tuple(n / k for n in (transform.m11(), transform.m21(), transform.dx(),
                                       transform.m12(), transform.m22(), transform.dy(),
                                       transform.m13(), transform.m23()))
        if image.mode in ("P", "1"):
            image = image.convert("RGBA")
        return image.transform(size, Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BICUBIC)


class _ResultPreview(QtWidgets.QWidget):
    """Small live preview rendered by the same code that writes the file."""

    def __init__(self, parent=None):
        super(_ResultPreview, self).__init__(parent)
        self.pixmap = None
        self.setFixedHeight(132)
        self.setAccessibleName("Pratinjau hasil crop")

    def set_image(self, image):
        self.pixmap = _pil_to_qpixmap(image) if image is not None else None
        self.update()

    def paintEvent(self, event):
        pal = _active_theme_palette()
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        frame = QtGui.QPainterPath()
        frame.addRoundedRect(QtCore.QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 9, 9)
        p.fillPath(frame, QColor(pal["page"]))
        p.setPen(QPen(QColor(pal["border"]), 1))
        p.drawPath(frame)
        if self.pixmap is None:
            return
        size = self.pixmap.size()
        size.scale(self.size() - QSize(16, 16), Qt.KeepAspectRatio)
        target = QRect(QPoint((self.width() - size.width()) // 2, (self.height() - size.height()) // 2), size)
        if self.pixmap.hasAlpha():
            paint_checkerboard(p, QtCore.QRectF(target), 6)
        p.drawPixmap(target, self.pixmap)


# ---------------------------------------------------------------------------
# DIALOG
# ---------------------------------------------------------------------------
class CropToolDialog(QtWidgets.QDialog):
    """
    ``batch_files`` lists the images still waiting after this one. When present, the
    dialog also offers "skip" and "apply to all".
    """
    PREVIEW_SIDE = 900

    def __init__(self, image_path, cfg, parent=None, batch_files=None):
        super(CropToolDialog, self).__init__(parent)
        self.image_path = image_path
        self.cfg = cfg
        self.batch_files = list(batch_files or [])
        self.output_path = None
        self.output_paths = []
        self.failed = []
        self.applied_to_all = False
        self.stop_all = False
        self.resize(980, 640)

        with _open_image_safe(image_path) as source:
            self.pil_img = ImageOps.exif_transpose(source)
            self.pil_img.load()
        # Small copy for the live thumbnail, so dragging stays smooth on old PCs.
        self._small = self.pil_img.copy() if max(self.pil_img.size) <= self.PREVIEW_SIDE else self._shrink()
        self.perspective_size_override = None
        self.rect_dpi = self.perspective_dpi = None
        self.photo_size = None
        self._free_ratio_index = None
        self._syncing = False
        self._history = []
        self._history_index = -1

        layout = _setup_filee_dialog(
            self,
            "Dropora — Crop " + os.path.basename(image_path),
            "Crop Gambar",
            "Tarik untuk memilih, geser sudut untuk mengubah ukuran, scroll untuk zoom.",
        )
        body = QtWidgets.QHBoxLayout()
        body.setSpacing(12)
        layout.addLayout(body, 1)
        body.addWidget(self._build_canvas(), 1)
        body.addWidget(self._build_panel(), 0)

        left = []
        if self.batch_files:
            self.btn_skip = QtWidgets.QPushButton("Lewati")
            self.btn_skip.setToolTip("Lanjut ke gambar berikutnya tanpa menyimpan gambar ini.")
            self.btn_skip.clicked.connect(self.reject)
            left.append(self.btn_skip)
        self.lbl_selection = QtWidgets.QLabel()
        self.lbl_selection.setObjectName("MutedText")
        self.lbl_selection.setMinimumWidth(60)
        self.lbl_selection.setWordWrap(True)
        self.lbl_selection.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred)
        left.append(self.lbl_selection)
        footer = _make_footer_buttons(self, "Terapkan dan Simpan", self._save, extra_left=left)
        self.btn_save = footer.itemAt(footer.count() - 1).widget()
        self.btn_cancel = footer.itemAt(footer.count() - 2).widget()
        if self.batch_files:
            self.btn_cancel.setText("Batalkan Semua")
            self.btn_cancel.clicked.disconnect()
            self.btn_cancel.clicked.connect(self._cancel_all)
            self.btn_all = QtWidgets.QPushButton("Terapkan ke Semua ({0})".format(len(self.batch_files) + 1))
            self.btn_all.setToolTip("Pakai area dan format yang sama untuk semua gambar yang tersisa.")
            self.btn_all.clicked.connect(self._save_all)
            footer.insertWidget(footer.count() - 1, self.btn_all)
        layout.addLayout(footer)

        for keys, slot in (("Ctrl+Z", lambda: self._navigate(-1)), ("Ctrl+Y", lambda: self._navigate(1)),
                           ("Ctrl+Shift+Z", lambda: self._navigate(1))):
            QtWidgets.QShortcut(QtGui.QKeySequence(keys), self).activated.connect(slot)

        self._preview_timer = QtCore.QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(40)
        self._preview_timer.timeout.connect(self._render_preview)
        self._sync_selection()
        self._remember()
        self.canvas.setFocus()

    def _shrink(self):
        small = self.pil_img
        if small.mode in ("P", "1"):
            small = small.convert("RGBA" if _has_alpha(small) else "RGB")
        scale = self.PREVIEW_SIDE / float(max(small.size))
        size = (max(1, int(round(small.width * scale))), max(1, int(round(small.height * scale))))
        return small.resize(size, Image.BILINEAR, reducing_gap=2.0)

    # --- layout -----------------------------------------------------------
    def _build_canvas(self):
        card, lay = _make_card_frame((8, 8, 8, 8), 6)
        self.canvas = _ImageCropCanvas(_pil_to_qpixmap(self.pil_img))
        self.canvas.selection_changed.connect(self._sync_selection)
        self.canvas.edit_finished.connect(self._remember)
        lay.addWidget(self.canvas, 1)
        bar = QtWidgets.QHBoxLayout()
        bar.setSpacing(6)
        self.btn_undo = QtWidgets.QPushButton("Urungkan")
        self.btn_undo.setToolTip("Ctrl+Z")
        self.btn_undo.clicked.connect(lambda: self._navigate(-1))
        self.btn_redo = QtWidgets.QPushButton("Ulangi")
        self.btn_redo.setToolTip("Ctrl+Y")
        self.btn_redo.clicked.connect(lambda: self._navigate(1))
        bar.addWidget(self.btn_undo)
        bar.addWidget(self.btn_redo)
        bar.addStretch()
        for text, tip, slot in (("−", "Perkecil", lambda: self.canvas.set_zoom(self.canvas.zoom / 1.25)),
                                ("+", "Perbesar", lambda: self.canvas.set_zoom(self.canvas.zoom * 1.25)),
                                ("Pas", "Tampilkan seluruh gambar", self.canvas.reset_view)):
            button = QtWidgets.QPushButton(text)
            button.setProperty("compact", True)
            button.setMinimumWidth(38)
            button.setToolTip(tip)
            button.setAccessibleName(tip)
            button.clicked.connect(slot)
            bar.addWidget(button)
            if text == "−":
                self.lbl_zoom = QtWidgets.QLabel("100%")
                self.lbl_zoom.setObjectName("MutedText")
                self.lbl_zoom.setAlignment(Qt.AlignCenter)
                self.lbl_zoom.setMinimumWidth(52)
                bar.addWidget(self.lbl_zoom)
        self.canvas.zoom_changed.connect(lambda z: self.lbl_zoom.setText("{0}%".format(int(round(z * 100)))))
        lay.addLayout(bar)
        return card

    def _build_panel(self):
        card, panel = _make_card_frame((14, 12, 14, 12), 8)

        def field(label, widget):
            caption = QtWidgets.QLabel(label)
            caption.setObjectName("MutedText")
            caption.setBuddy(widget)
            panel.addWidget(caption)
            panel.addWidget(widget)
            return caption

        self.preview = _ResultPreview()
        field("Pratinjau hasil", self.preview)

        self.cb_mode = QtWidgets.QComboBox()
        self.cb_mode.addItems(["Persegi panjang", "Perspektif · 4 sudut", "Lingkaran"])
        self.cb_mode.currentIndexChanged.connect(self._change_mode)
        field("Bentuk", self.cb_mode)

        self.cb_ratio = QtWidgets.QComboBox()
        self.cb_ratio.addItems([label for label, _ratio in RATIOS])
        self.cb_ratio.currentIndexChanged.connect(self._on_ratio)
        field("Rasio", self.cb_ratio)
        self.ratio_row = QtWidgets.QWidget()
        ratio = QtWidgets.QHBoxLayout(self.ratio_row)
        ratio.setContentsMargins(0, 0, 0, 0)
        ratio.setSpacing(6)
        self.sp_ratio_w, self.sp_ratio_h = QtWidgets.QDoubleSpinBox(), QtWidgets.QDoubleSpinBox()
        for spin, value, name in ((self.sp_ratio_w, 7, "Rasio lebar"), (self.sp_ratio_h, 5, "Rasio tinggi")):
            spin.setRange(0.1, 1000)
            spin.setDecimals(1)
            spin.setValue(value)
            spin.setAccessibleName(name)
            spin.setMinimumWidth(96)
            spin.valueChanged.connect(self._on_custom_ratio)
        ratio.addWidget(self.sp_ratio_w, 1)
        ratio.addWidget(QtWidgets.QLabel(":"))
        ratio.addWidget(self.sp_ratio_h, 1)
        self.ratio_row.hide()
        panel.addWidget(self.ratio_row)

        self.cb_photo = QtWidgets.QComboBox()
        self.cb_photo.addItems([label for label, _w, _h in PHOTO_SIZES])
        self.cb_photo.setToolTip("Hasil disimpan tepat sesuai ukuran cetak pada 300 DPI.")
        self.cb_photo.currentIndexChanged.connect(self._on_photo)
        field("Ukuran pasfoto", self.cb_photo)

        self.cb_format = QtWidgets.QComboBox()
        for label, ext in (("Otomatis", ""), ("PNG", ".png"), ("WEBP", ".webp"), ("JPG", ".jpg")):
            self.cb_format.addItem(label, ext)
        self.cb_format.currentIndexChanged.connect(self._on_output_changed)
        field("Format hasil", self.cb_format)

        self.lbl_background = QtWidgets.QLabel("Latar di luar bentuk")
        self.lbl_background.setObjectName("MutedText")
        panel.addWidget(self.lbl_background)
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(6)
        self.cb_background = QtWidgets.QComboBox()
        self.cb_background.addItems(["Transparan", "Warna solid"])
        self.cb_background.currentIndexChanged.connect(self._on_output_changed)
        self.btn_color = QtWidgets.QPushButton()
        self.btn_color.setFixedSize(40, 34)
        self.btn_color.setToolTip("Pilih warna latar")
        self.btn_color.setAccessibleName("Pilih warna latar")
        self.btn_color.clicked.connect(self._pick_color)
        self.fill_color = QColor("#FFFFFF")
        row.addWidget(self.cb_background, 1)
        row.addWidget(self.btn_color)
        panel.addLayout(row)
        self.lbl_output = QtWidgets.QLabel()
        self.lbl_output.setObjectName("MutedText")
        self.lbl_output.setWordWrap(True)
        panel.addWidget(self.lbl_output)

        self._build_custom_size(panel)
        reset = QtWidgets.QPushButton("Atur ulang")
        reset.clicked.connect(self._reset_crop)
        panel.addWidget(reset)
        panel.addStretch()

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(card)
        scroll.setFixedWidth(max(286, card.minimumSizeHint().width() + 14))
        return scroll

    def _build_custom_size(self, panel):
        caption = QtWidgets.QLabel("Ukuran kustom")
        caption.setObjectName("MutedText")
        panel.addWidget(caption)
        self.cb_units = QtWidgets.QComboBox()
        self.cb_units.addItems(["px", "cm", "mm", "inci"])
        self.cb_units.currentIndexChanged.connect(self._on_size_unit_changed)
        self.sp_crop_w = QtWidgets.QSpinBox()
        self.sp_crop_w.setRange(1, self.pil_img.width)
        self.sp_crop_w.setValue(self.pil_img.width)
        self.sp_crop_h = QtWidgets.QSpinBox()
        self.sp_crop_h.setRange(1, self.pil_img.height)
        self.sp_crop_h.setValue(self.pil_img.height)
        self.sp_cm_w = QtWidgets.QDoubleSpinBox()
        self.sp_cm_h = QtWidgets.QDoubleSpinBox()
        for spin, value in ((self.sp_cm_w, 3), (self.sp_cm_h, 4)):
            spin.setRange(0.01, 200)
            spin.setValue(value)
        self.sp_dpi = QtWidgets.QSpinBox()
        self.sp_dpi.setRange(72, 600)
        self.sp_dpi.setValue(300)
        self.sp_dpi.setSuffix(" DPI")
        for spin, name in ((self.sp_crop_w, "Lebar px"), (self.sp_crop_h, "Tinggi px"),
                           (self.sp_cm_w, "Lebar"), (self.sp_cm_h, "Tinggi"), (self.sp_dpi, "DPI")):
            spin.setAccessibleName(name)
            spin.setMinimumWidth(96)

        self.sp_crop_w.valueChanged.connect(self._mirror_diameter)
        self.sp_cm_w.valueChanged.connect(self._mirror_diameter)
        self.size_fields = QtWidgets.QStackedWidget()
        for first, second in ((self.sp_crop_w, self.sp_crop_h), (self.sp_cm_w, self.sp_cm_h)):
            holder = QtWidgets.QWidget()
            row = QtWidgets.QHBoxLayout(holder)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(6)
            row.addWidget(first, 1)
            row.addWidget(QtWidgets.QLabel("×"))
            row.addWidget(second, 1)
            self.size_fields.addWidget(holder)
        panel.addWidget(self.size_fields)
        units = QtWidgets.QHBoxLayout()
        units.setSpacing(6)
        units.addWidget(self.cb_units, 1)
        units.addWidget(self.sp_dpi, 1)
        self.sp_dpi.hide()
        panel.addLayout(units)
        self.chk_scale = QtWidgets.QCheckBox("Skalakan hasil ke ukuran ini")
        self.chk_scale.setToolTip("Area bebas dipilih; hasilnya selalu disimpan tepat sebesar ukuran ini.")
        self.chk_scale.toggled.connect(self._limit_custom_size)
        panel.addWidget(self.chk_scale)
        self.btn_size = QtWidgets.QPushButton("Terapkan ukuran")
        self.btn_size.setToolTip("Terapkan ukuran kustom. Pada mode perspektif, ukuran ini berlaku untuk hasil lurus.")
        self.btn_size.clicked.connect(self._apply_custom_size)
        panel.addWidget(self.btn_size)

    # --- history ----------------------------------------------------------
    def _snapshot(self):
        return (self.canvas.state(), self.cb_mode.currentIndex(), self.cb_ratio.currentIndex(),
                self.cb_photo.currentIndex(), self.photo_size, self.rect_dpi, self.perspective_dpi,
                self.perspective_size_override, (self.sp_ratio_w.value(), self.sp_ratio_h.value()))

    def _remember(self):
        if self._syncing:
            return
        state = self._snapshot()
        if self._history and self._history[self._history_index] == state:
            return
        self._history = self._history[:self._history_index + 1][-99:]
        self._history.append(state)
        self._history_index = len(self._history) - 1
        self._update_history_buttons()

    def _update_history_buttons(self):
        self.btn_undo.setEnabled(self._history_index > 0)
        self.btn_redo.setEnabled(self._history_index < len(self._history) - 1)

    def _navigate(self, delta):
        target = self._history_index + delta
        if not 0 <= target < len(self._history):
            return
        state, mode, ratio, photo, self.photo_size, self.rect_dpi, self.perspective_dpi, \
            self.perspective_size_override, ratio_sides = self._history[target]
        self._syncing = True
        try:
            self.cb_mode.setCurrentIndex(mode)
            self.sp_ratio_w.setValue(ratio_sides[0])
            self.sp_ratio_h.setValue(ratio_sides[1])
            self.cb_ratio.setCurrentIndex(ratio)
            self.cb_photo.setCurrentIndex(photo)
            self.canvas.restore(state)
        finally:
            self._syncing = False
        self._history_index = target
        self._sync_controls()
        self._sync_selection()
        self._update_history_buttons()

    # --- actions ------------------------------------------------------------
    def _limit_custom_size(self, scaled):
        """An exact cut cannot be larger than the picture; a scaled result can."""
        self.sp_crop_w.setMaximum(20000 if scaled else self.pil_img.width)
        self.sp_crop_h.setMaximum(20000 if scaled else self.pil_img.height)

    def _mirror_diameter(self, *_args):
        """A circle has one size, so the second field repeats the first."""
        if self.canvas.circle:
            self.sp_crop_h.setValue(self.sp_crop_w.value())
            self.sp_cm_h.setValue(self.sp_cm_w.value())

    def _apply_custom_size(self):
        # Retain exact image-space coordinates, independent of preview scaling.
        dpi = None
        if self.cb_units.currentIndex():
            dpi = self.sp_dpi.value()
            unit_in_cm = _UNITS[self.cb_units.currentIndex()][1]
            w = max(1, int(round(self.sp_cm_w.value() * unit_in_cm * dpi / 2.54)))
            h = max(1, int(round(self.sp_cm_h.value() * unit_in_cm * dpi / 2.54)))
        else:
            w, h = self.sp_crop_w.value(), self.sp_crop_h.value()
        if self.canvas.circle:
            h = w  # The first field is the diameter.
        if w * h > 200000000:
            QtWidgets.QMessageBox.warning(self, "Ukuran Crop", "Ukuran hasil terlalu besar. Kecilkan ukuran atau DPI.")
            return
        if self.chk_scale.isChecked() and not self.canvas.perspective:
            self._scale_result(w, h, dpi)
            return
        if w > self.pil_img.width or h > self.pil_img.height:
            QtWidgets.QMessageBox.warning(self, "Ukuran Crop", "Ukuran yang diminta melebihi gambar asli. Kecilkan ukuran atau DPI, atau centang Skalakan hasil.")
            return
        if self.canvas.perspective:
            self.perspective_dpi = dpi
            self.perspective_size_override = (w, h)
            self._sync_selection()
            self._remember()
            return
        self._syncing = True
        try:
            self.cb_photo.setCurrentIndex(0)
            if not self.canvas.circle:
                self.cb_ratio.setCurrentIndex(0)
                self.canvas.aspect_ratio = 0.0
        finally:
            self._syncing = False
        self.photo_size = None
        self.rect_dpi = dpi
        self.canvas.fixed_size = True
        # Keep the size around what is already selected.
        left, top, right, bottom = self.canvas.custom_box or (0, 0) + self.pil_img.size
        self.canvas.custom_box = fit_box((left + right) / 2.0, (top + bottom) / 2.0, w, h, *self.pil_img.size)
        self._sync_controls()
        self.canvas._changed()
        self._remember()

    def _scale_result(self, w, h, dpi):
        """Free placement with the proportions of the wanted size; the result is resized to it."""
        self._syncing = True
        try:
            self.cb_photo.setCurrentIndex(0)
            if not self.canvas.circle:
                self.cb_ratio.setCurrentIndex(0)
        finally:
            self._syncing = False
        self.photo_size = (w, h)
        self.rect_dpi = dpi
        self.canvas.fixed_size = False
        self.canvas.conform_to_ratio(w / float(h))
        self._sync_controls()
        self._sync_selection()
        self._remember()

    def _on_size_unit_changed(self, index):
        self.size_fields.setCurrentIndex(0 if index == 0 else 1)
        self.sp_dpi.setVisible(index > 0)
        if index:
            name, in_cm = _UNITS[index]
            old = getattr(self, "_unit_cm", 1.0)
            for spin in (self.sp_cm_w, self.sp_cm_h):
                length = spin.value() * old
                spin.setSuffix(" " + name)
                spin.setRange(0.1, 200.0 / in_cm)
                spin.setValue(length / in_cm)
            self._unit_cm = in_cm

    def _change_mode(self, index):
        if self._syncing:
            return
        self.canvas.circle = index == MODE_CIRCLE
        self.canvas.perspective = False
        self._syncing = True
        if index == MODE_CIRCLE:
            self._free_ratio_index = self.cb_ratio.currentIndex()
            self.cb_ratio.setCurrentIndex(1)  # A circle is always 1 : 1.
        elif self._free_ratio_index is not None:
            self.cb_ratio.setCurrentIndex(self._free_ratio_index)
            self._free_ratio_index = None
        self._syncing = False
        if index == MODE_CIRCLE:
            self._syncing = True
            self.cb_photo.setCurrentIndex(0)
            self._syncing = False
            self.photo_size = None
            self.rect_dpi = None
            self.canvas.fixed_size = False
            self.canvas.conform_to_ratio(1.0)
        elif index == MODE_RECT:
            self.canvas.conform_to_ratio(self._selected_ratio(), create=False)
        else:
            self.canvas.set_perspective(True)
        self._sync_controls()
        self._sync_selection()
        self._remember()

    def _selected_ratio(self):
        _label, w, h = PHOTO_SIZES[self.cb_photo.currentIndex()]
        return w / float(h) if h else self._ratio_value()

    def _ratio_value(self):
        value = RATIOS[self.cb_ratio.currentIndex()][1]
        return self.sp_ratio_w.value() / self.sp_ratio_h.value() if value is None else value

    def _on_custom_ratio(self, _value):
        if self.cb_ratio.currentIndex() == CUSTOM_RATIO:
            self._on_ratio(CUSTOM_RATIO)

    def _on_ratio(self, idx):
        if self._syncing:
            return
        self._syncing = True
        self.cb_photo.setCurrentIndex(0)
        self._syncing = False
        self.photo_size = None
        self.canvas.fixed_size = False
        self.rect_dpi = None
        self.canvas.conform_to_ratio(self._ratio_value())
        self._sync_controls()
        self._remember()

    def _on_photo(self, index):
        if self._syncing:
            return
        _label, w, h = PHOTO_SIZES[index]
        self.canvas.fixed_size = False
        if h:
            self.photo_size = photo_pixels(w, h)
            self.rect_dpi = PHOTO_DPI
            self._syncing = True
            self.cb_ratio.setCurrentIndex(0)
            self._syncing = False
            self.canvas.conform_to_ratio(self.photo_size[0] / float(self.photo_size[1]))
        else:
            self.photo_size = None
            self.rect_dpi = None
            self.canvas.conform_to_ratio(self._ratio_value(), create=False)
        self._sync_controls()
        self._remember()

    def _reset_crop(self):
        self._syncing = True
        try:
            self.cb_ratio.setCurrentIndex(1 if self.canvas.circle else 0)
            self._free_ratio_index = 0 if self.canvas.circle else None
            self.cb_photo.setCurrentIndex(0)
        finally:
            self._syncing = False
        self.photo_size = None
        self.canvas.fixed_size = False
        self.canvas.custom_box = None
        self.canvas.quad = []
        self.canvas.aspect_ratio = 0.0
        self.perspective_size_override = None
        self.rect_dpi = self.perspective_dpi = None
        self.canvas.reset_view()
        if self.canvas.circle:
            self.canvas.conform_to_ratio(1.0)
        else:
            self.canvas.set_perspective(self.cb_mode.currentIndex() == MODE_PERSPECTIVE)
        self._sync_controls()
        self._remember()

    def _on_output_changed(self, *_args):
        self._sync_controls()
        self._sync_selection()

    def _pick_color(self):
        color = QtWidgets.QColorDialog.getColor(self.fill_color, self, "Pilih warna latar")
        if color.isValid():
            self.fill_color = color
            self._sync_controls()
            self._sync_selection()

    # --- output -------------------------------------------------------------
    def _leaves_transparency(self):
        return self.canvas.circle or _has_alpha(self.pil_img)

    def _is_transparent(self):
        """JPG cannot store transparency, so it always uses the solid color."""
        return self.cb_background.currentIndex() == 0 and self.cb_format.currentData() != ".jpg"

    def _output_ext(self, path=None, has_alpha=None):
        needs = self._is_transparent() and (self.canvas.circle or (
            self._leaves_transparency() if has_alpha is None else has_alpha))
        return output_extension(os.path.splitext(path or self.image_path)[1], self.cb_format.currentData(), needs)

    def _spec(self):
        canvas = self.canvas
        mode = MODE_PERSPECTIVE if canvas.perspective else (MODE_CIRCLE if canvas.circle else MODE_RECT)
        return CropSpec(
            mode=mode, box=canvas.get_image_crop_box(), quad=[QtCore.QPointF(p) for p in canvas.quad],
            source_size=self.pil_img.size, ratio=canvas.aspect_ratio, fixed_size=canvas.fixed_size,
            output_size=self.perspective_size_override if canvas.perspective else self.photo_size,
            dpi=self.perspective_dpi if canvas.perspective else self.rect_dpi,
            transparent=self._is_transparent(),
            fill=(self.fill_color.red(), self.fill_color.green(), self.fill_color.blue()))

    def _has_selection(self):
        return bool(self.canvas.perspective or self.canvas.get_image_crop_box())

    def _sync_controls(self):
        circle, perspective = self.canvas.circle, self.canvas.perspective
        self.cb_ratio.setEnabled(not circle and not perspective)
        self.cb_photo.setEnabled(not circle and not perspective)
        self.ratio_row.setVisible(self.cb_ratio.currentIndex() == CUSTOM_RATIO)
        self.ratio_row.setEnabled(not circle and not perspective)
        self.chk_scale.setEnabled(not perspective)
        self._mirror_diameter()
        self.sp_crop_h.setEnabled(not circle)
        self.sp_cm_h.setEnabled(not circle)
        jpg = self.cb_format.currentData() == ".jpg"
        relevant = self._leaves_transparency()
        self.lbl_background.setVisible(relevant)
        self.cb_background.setVisible(relevant)
        self.cb_background.setEnabled(not jpg)
        self.btn_color.setVisible(relevant and not self._is_transparent())
        self.btn_color.setStyleSheet(
            "QPushButton {{ background-color: {0}; border: 1px solid {1}; border-radius: 9px; padding: 0; min-height: 0; }}"
            "QPushButton:focus {{ border: 2px solid {2}; }}".format(
                self.fill_color.name(), _active_theme_palette()["textSecondary"],
                _active_theme_palette().get("focus", _active_theme_palette()["accent"])))
        self.canvas.transparent = self._is_transparent()
        self.canvas.fill = self.fill_color
        if relevant and jpg:
            note = "Disimpan sebagai JPG. Format ini memakai latar warna solid."
        else:
            note = "Disimpan sebagai {0}.".format(self._output_ext().lstrip(".").upper())
        self.lbl_output.setText(note)

    def _sync_selection(self):
        box = self.canvas.get_image_crop_box()
        if self.canvas.perspective:
            size = self.perspective_size_override or self.canvas.perspective_size()
            suffix = " · {0} DPI".format(self.perspective_dpi) if self.perspective_dpi else ""
            self.lbl_selection.setText("Hasil: {0} × {1} px{2} · Geser empat sudut".format(size[0], size[1], suffix))
        elif box:
            size = self.photo_size or (box[2] - box[0], box[3] - box[1])
            suffix = " · Ukuran terkunci" if self.canvas.fixed_size else ""
            if self.rect_dpi:
                suffix += " · {0} DPI".format(self.rect_dpi)
            if self.photo_size and box[2] - box[0] < self.photo_size[0]:
                suffix += " · Area kecil, hasil bisa kurang tajam"
            self.lbl_selection.setText("Hasil: {0} × {1} px{2}".format(size[0], size[1], suffix))
        else:
            self.lbl_selection.setText("Tarik kotak untuk memilih area.")
        ready = self._has_selection()
        self.btn_save.setEnabled(ready)
        if self.batch_files:
            self.btn_all.setEnabled(ready)
        if not self._history:
            self._sync_controls()
        if hasattr(self, "_preview_timer"):
            self._preview_timer.start()

    def _render_preview(self):
        if not self._has_selection():
            self.preview.set_image(None)
            return
        spec = self._spec()
        scale = self._small.width / float(self.pil_img.width)
        if spec.mode == MODE_PERSPECTIVE:
            size = spec.output_size or quad_size(spec.quad)
        else:
            left, top, right, bottom = spec.box
            size = (right - left, bottom - top)
            w = max(1, min(self._small.width, int(round(size[0] * scale))))
            h = max(1, min(self._small.height, int(round(size[1] * scale))))
            if spec.mode == MODE_CIRCLE:
                w = h = min(w, h)
            spec.box = fit_box((left + right) / 2.0 * scale, (top + bottom) / 2.0 * scale, w, h,
                               self._small.width, self._small.height)
            spec.source_size = self._small.size
        shrink = min(1.0, 240.0 / max(size))
        spec.output_size = (max(1, int(round(size[0] * shrink))), max(1, int(round(size[1] * shrink))))
        try:
            self.preview.set_image(render_crop(self._small, spec))
        except ValueError:
            self.preview.set_image(None)

    def _save(self):
        if not self._has_selection():
            QtWidgets.QMessageBox.warning(self, "Crop", "Tarik area kotak terlebih dahulu pada gambar.")
            return
        spec = self._spec()
        self.btn_save.setEnabled(False)
        try:
            cropped = render_crop(self.pil_img, spec)
        except ValueError as exc:
            QtWidgets.QMessageBox.warning(self, "Crop", str(exc))
            self.btn_save.setEnabled(True)
            return
        suffix = "_circle" if spec.mode == MODE_CIRCLE else "_cropped"
        _save_image_output(self, cropped, self.image_path, suffix, spec.dpi, self._output_ext())
        self.btn_save.setEnabled(True)
        if self.output_path:
            self.output_paths = [self.output_path]

    def _save_all(self):
        if not self._has_selection():
            return
        spec = self._spec()
        suffix = "_circle" if spec.mode == MODE_CIRCLE else "_cropped"
        choice = self.cb_format.currentData()

        def crop_file(path):
            with _open_image_safe(path) as source:
                image = ImageOps.exif_transpose(source)
                image.load()
            result = render_crop(image, spec)
            ext = output_extension(os.path.splitext(path)[1], choice, _has_alpha(result))
            return write_image_output(result, path, suffix, self.cfg, spec.dpi, ext)

        task = run_file_task(self, "Memotong gambar", [self.image_path] + self.batch_files, crop_file)
        self.output_paths = task.created
        self.failed = task.failed
        self.output_path = task.created[0] if task.created else None
        self.applied_to_all = True
        if task.failed:
            lines = ["{0}: {1}".format(os.path.basename(path), error) for path, error in task.failed[:6]]
            if len(task.failed) > 6:
                lines.append("+{0} lainnya".format(len(task.failed) - 6))
            QtWidgets.QMessageBox.warning(
                self, "Crop", "{0} gambar disimpan, {1} gagal.\n\n{2}".format(
                    len(task.created), len(task.failed), "\n".join(lines)))
        if task.created:
            self.accept()
        else:
            self.stop_all = True
            self.reject()

    def _cancel_all(self):
        self.stop_all = True
        self.reject()
