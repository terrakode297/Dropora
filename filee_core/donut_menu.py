# -*- coding: utf-8 -*-
"""
Modern Fluent / Material-You Hierarchical Donut Menu (KnifeLemon/Filee Aesthetic)
- Level 1 (Bab): Rounded glass capsules, one per category, with a large icon
- Level 2 (Sub-Bab): Grouped actions, one text size per ring, icons for tools
- Dynamic QFontMetrics auto-fit: ZERO clipped or overlapping text on any slice or hub
- 80 FPS (12ms) ease-out quintic pop-in, transition & per-slice hover lift
- 100% Windows 7 Aero (WA_TranslucentBackground) & Classic Theme (QRegion) safe
Strictly Python 3.8 compatible.
"""

import functools
import os
import math
import time

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt, QPoint, QPointF, QRectF, QTimer, pyqtSignal
from PyQt5.QtGui import (
    QPainter, QPainterPath, QColor, QPen, QBrush, QFont, QFontMetrics,
    QPixmap, QRegion, QLinearGradient, QPainterPathStroker
)

from .win7_compat import is_dwm_aero_enabled, get_resource_path, readable_color
from .donut_style import (
    arrival, donut_move, eased, hub_color, icon_color, ink, look_of, paint_capsule, paint_rim, shape_of)
from .presets import donut_chapter
from .profiles import classify_files_chapters
from .icons import get_svg_pixmap
from .theme_tokens import mix


def _lerp(a, b, t):
    return a + (b - a) * t


def _lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return QColor(
        int(_lerp(c1.red(), c2.red(), t)),
        int(_lerp(c1.green(), c2.green(), t)),
        int(_lerp(c1.blue(), c2.blue(), t)),
        int(_lerp(c1.alpha(), c2.alpha(), t)),
    )


def _ease_out_quint(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 5


def _fit_font(text, family, start_pt, min_pt, bold, max_width_px):
    for pt in range(start_pt, min_pt - 1, -1):
        f = QFont(family, pt, QFont.Bold if bold else QFont.Normal)
        if QFontMetrics(f).horizontalAdvance(text) <= max_width_px:
            return f
    return QFont(family, min_pt, QFont.Bold if bold else QFont.Normal)


def _slice_gap_degrees(count):
    return 3.2 if count <= 5 else (2.4 if count <= 9 else 1.8)


@functools.lru_cache(maxsize=512)
def capsule_path(count, index, r_in, r_out, gap=None, radius=None):
    """
    Ring segment with rounded corners, centred on (0, 0). The gap to its
    neighbours has the same width along the whole edge. Callers must not
    modify the returned path; use ``translated``.
    """
    crowded = count > 8
    gap = gap or (6.0 if crowded else 9.0)
    radius = radius or (10.0 if crowded else 13.0)
    span = 360.0 / count
    side = math.sin(math.radians(min(90.0, span / 2.0)))
    gap = min(gap, r_in * side)
    radius = min(radius, (r_out - r_in) / 4.0)
    if side < 0.999:
        radius = min(radius, 0.9 * (r_in * side - gap / 2.0) / (1.0 - side))
    radius = max(1.0, radius)
    inner, outer, edge = r_in + radius, r_out - radius, gap / 2.0 + radius
    start = index * span
    cut_in = math.degrees(math.asin(min(1.0, edge / inner)))
    cut_out = math.degrees(math.asin(min(1.0, edge / outer)))
    core = QPainterPath()
    outer_box = QRectF(-outer, -outer, outer * 2, outer * 2)
    core.arcMoveTo(outer_box, 90.0 - start - cut_out)
    core.arcTo(outer_box, 90.0 - start - cut_out, -(span - 2 * cut_out))
    core.arcTo(QRectF(-inner, -inner, inner * 2, inner * 2), 90.0 - (start + span) + cut_in, span - 2 * cut_in)
    core.closeSubpath()
    rounder = QPainterPathStroker()
    rounder.setWidth(2 * radius)
    rounder.setJoinStyle(Qt.RoundJoin)
    return core.united(rounder.createStroke(core)).simplified()


def capsule_center(count, index, r_in, r_out):
    """Where the content of a capsule is centred, relative to the wheel."""
    angle = math.radians((index + 0.5) * 360.0 / count - 90.0)
    # Narrow capsules are wider near the rim, so their content sits further out.
    push = 3.0 + 2.5 * max(0, count - 5) if count > 2 else 0.0
    middle = (r_in + r_out) / 2.0 + min(push, max(0.0, (r_out - r_in - 60.0) * 0.25))
    return middle * math.cos(angle), middle * math.sin(angle)


@functools.lru_cache(maxsize=2048)
def capsule_width(count, index, r_in, r_out, top, height, gap=None, radius=None):
    """Widest box of ``height`` that fits in the capsule, ``top`` px below its centre."""
    path = capsule_path(count, index, r_in, r_out, gap, radius)
    x, y = capsule_center(count, index, r_in, r_out)
    for width in range(128, 11, -2):
        if path.contains(QRectF(x - width / 2.0, y + top, width, height)):
            return max(0, width - 4)
    return 0


@functools.lru_cache(maxsize=512)
def capsule_layout(count, index, r_in, r_out, with_icon, with_caption, gap=None, radius=None):
    """
    Largest arrangement that stays inside the capsule:
    (icon size, icon top, label top, label width, caption top, caption width).
    """
    label_h, caption_h = 18, 14
    captions = (True, False) if with_caption else (False,)
    best = None
    for caption in captions:
        for icon in ((28, 24, 20, 16, 0) if with_icon else (0,)):
            total = (icon + 3 if icon else 0) + label_h + (caption_h if caption else 0)
            icon_top = -total / 2.0
            label_top = icon_top + (icon + 3 if icon else 0)
            caption_top = label_top + label_h - 1
            label_w = capsule_width(count, index, r_in, r_out, label_top + 2, label_h - 4, gap, radius)
            caption_w = capsule_width(count, index, r_in, r_out, caption_top + 2, caption_h - 4, gap, radius) if caption else 0
            fits_icon = not icon or capsule_width(count, index, r_in, r_out, icon_top, icon, gap, radius) >= icon - 4
            found = (icon, icon_top, label_top, label_w, caption_top, caption_w)
            if fits_icon and label_w >= 62 and (not caption or caption_w >= 44):
                return found
            if fits_icon and (best is None or label_w > best[3]):
                best = found
    return best


# Icons of the second ring. Plain formats are not listed; their name says it all.
_ACTION_ICONS = {
    "annotate": "img_annotate", "text": "img_watermark pdf_watermark img_ocr_txt pdf_ocr_txt", "crop": "tool_crop tool_pdf_crop tool_clip",
    "tune": "tool_image_edit", "hide": "tool_hide", "alert": "img_hide_private", "zap": "img_upscale_2x img_upscale_4x",
    "compress": "img_half_size img_compress_custom img_compress_smart img_jpg_comp pdf_compress pdf_compress_custom "
                "pdf_compress_strong media_comp media_mp3_128 media_mp4_720",
    "theme_dark": "img_grayscale", "scan": "img_remove_bg img_ocr_pdf pdf_ocr pdf_clean_scan", "image": "img_white_bg pdf_raster "
    "pdf_extract_images pdf_long_image img_merge_vertical img_merge_jpg", "delete": "strip_metadata media_strip_meta pdf_clean",
    "qr": "filee_connect", "archive": "zip_pack sevenz_pack rar_pack tar_gz_pack tar_pack pdf_to_pdfa",
    "edit": "batch_rename tool_pdf_pages tool_pdf_sign", "info": "tool_metadata", "check": "file_sha256", "unlock": "pdf_unlock",
    "pdf": "img_pdf", "merge": "img_merge_pdf_order pdf_merge_order media_merge_video media_merge_audio",
    "extract": "archive_extract", "files": "pdf_split", "undo": "pdf_rotate_left", "refresh": "pdf_rotate_right",
    "lock": "pdf_protect", "queue": "pdf_page_numbers", "table": "pdf_2up pdf_4up", "tools": "pdf_repair",
    "vector": "pdf_to_eps", "close": "media_mute",
}
_ICON_OF = {action: icon for icon, actions in _ACTION_ICONS.items() for action in actions.split()}


@functools.lru_cache(maxsize=256)
def ring_layout(labels, captions, r_in, r_out, with_icons, gap=None, radius=None):
    """
    One look for a whole ring: (point size, icon size, [(name lines, caption)]).
    Long names wrap to two lines instead of shrinking or being cut.
    """
    count = len(labels)
    start = 12 if count <= 6 else (11 if count <= 9 else 10)
    if with_icons:
        start = min(start, 11)
    show = bool(captions) and not with_icons
    icon = 0 if not with_icons else (22 if count <= 8 else 18)
    attempts = [(pt, True, icon) for pt in range(start, 8, -1)] if show else []
    attempts += [(pt, False, icon) for pt in range(start, 7, -1)]
    if icon:
        attempts += [(8, False, 14), (7, False, 14), (7, False, 0)]
    for attempt in attempts:
        pt, with_caption, icon = attempt
        metrics = QFontMetrics(QFont("Segoe UI", pt, QFont.Bold))
        small = QFontMetrics(QFont("Segoe UI", 8))
        line_h, cap_h = metrics.height() - 2, small.height() - 1
        found = []
        for i, label in enumerate(labels):
            options = [(label,)]
            words = label.split(" ")
            if len(words) > 1:
                options.append(min(((" ".join(words[:k]), " ".join(words[k:])) for k in range(1, len(words))),
                                   key=lambda pair: max(metrics.horizontalAdvance(part) for part in pair)))
            caption = captions[i] if with_caption else ""
            for lines in options:
                total = (icon + 3 if icon else 0) + line_h * len(lines) + (cap_h if caption else 0)
                top = -total / 2.0 + (icon + 3 if icon else 0)
                room = capsule_width(count, i, r_in, r_out, top + 2, line_h * len(lines) - 4, gap, radius)
                cap_room = capsule_width(count, i, r_in, r_out, top + line_h * len(lines) + 1, cap_h - 3, gap, radius) if caption else 999
                if (max(metrics.horizontalAdvance(part) for part in lines) <= room - 4
                        and (not caption or small.horizontalAdvance(caption) <= cap_room)):
                    found.append((lines, caption))
                    break
            else:
                if attempt != attempts[-1]:
                    break
                # Smallest size and still too long (tiny menu): only now cut the name.
                found.append((tuple(metrics.elidedText(part, Qt.ElideRight, max(24, room)) for part in lines), ""))
        if len(found) == count:
            break
    return pt, icon, found


class DonutMenuWidget(QtWidgets.QWidget):
    action_selected = pyqtSignal(list, str)  # files, action_id
    menu_closed = pyqtSignal()

    def __init__(self, palette):
        super(DonutMenuWidget, self).__init__(None)
        self.palette = palette
        self.files = []
        self.category_label = ""
        self.chapters = []
        self.disabled_actions = []
        self.menu_order = {}
        self._popup_disabled_actions = []
        self.active_chapter_idx = -1  # -1 = Bab level, >=0 = Sub-Bab index
        self.hovered_index = -1
        self.aero_enabled = is_dwm_aero_enabled()

        self.outer_radius = 190
        self.inner_radius = 68
        self.slice_opacity = 0.99
        self.show_captions = True
        self.reduce_animations = False
        self.flip_with_wheel = True
        self.direct = False
        self._lang = "id"
        self.shadow_pad = 24
        self.win_size = (self.outer_radius + self.shadow_pad) * 2

        # Smooth animation state (~80 FPS)
        self._open_progress = 1.0
        self._trans_progress = 1.0
        self._hover_weights = []
        self._hub_hover = False
        self._dwell_idx = -1
        self._dwell_start = 0.0
        self._shadow_key = None
        self._shadow = None

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(12)
        self._anim_clock = QtCore.QElapsedTimer()
        self._anim_timer.timeout.connect(self._tick_animation)

        icon_file = get_resource_path(os.path.join("assets", "filee.png"))
        self.logo_pix = QPixmap(icon_file) if os.path.exists(icon_file) else QPixmap()

        self.setFixedSize(self.win_size, self.win_size)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Menu Donut Dropora")
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
        )
        self._apply_window_transparency_mode()

    @property
    def in_sub_bab(self):
        return 0 <= self.active_chapter_idx < len(self.chapters)

    @property
    def showing_back(self):
        return self.in_sub_bab

    @property
    def actions(self):
        if self.in_sub_bab:
            return self.chapters[self.active_chapter_idx].get("children", [])
        return self.chapters

    def _apply_window_transparency_mode(self):
        self.aero_enabled = is_dwm_aero_enabled()
        if self.aero_enabled:
            self.setAttribute(Qt.WA_TranslucentBackground, True)
            self.clearMask()
        else:
            self.setAttribute(Qt.WA_TranslucentBackground, False)
            cx = self.win_size // 2
            cy = self.win_size // 2
            r = self.outer_radius + 4
            self.setMask(QRegion(cx - r, cy - r, r * 2, r * 2, QRegion.Ellipse))

    def _ensure_hover_weights(self):
        n = len(self.actions)
        if len(self._hover_weights) != n:
            self._hover_weights = [0.0] * n

    def _start_anim(self):
        if not self._anim_timer.isActive():
            self._anim_clock.start()
            self._anim_timer.start()

    def _tick_animation(self):
        still_running = False
        move = donut_move(self.palette)
        # By the clock, so a slow computer drops frames instead of slowing down.
        elapsed = float(max(1, min(48, self._anim_clock.restart())))
        if self._open_progress < 1.0:
            self._open_progress = min(1.0, self._open_progress + elapsed / move.ms)
            still_running = True
        if self._trans_progress < 1.0:
            self._trans_progress = min(1.0, self._trans_progress + elapsed / (move.ms * 0.8))
            still_running = True

        self._ensure_hover_weights()
        for i in range(len(self._hover_weights)):
            target = 1.0 if i == self.hovered_index else 0.0
            cur = self._hover_weights[i]
            if not self.reduce_animations and cur != target:
                share = elapsed / move.hover_ms
                self._hover_weights[i] = min(1.0, cur + share) if target else max(0.0, cur - share)
                still_running = True
            else:
                self._hover_weights[i] = target

        self.update()
        if not still_running:
            self._anim_timer.stop()

    def update_palette(self, palette):
        self.palette = palette
        self.update()

    def apply_look(self, cfg):
        r_out = max(130, min(240, int(cfg.get("donut_outer_radius", 190))))
        hole_pct = max(25, min(60, int(cfg.get("donut_hole_ratio", 36))))
        op_pct = max(40, min(100, int(cfg.get("donut_slice_opacity", 99))))
        self.outer_radius = r_out
        self.inner_radius = int(round(r_out * (hole_pct / 100.0)))
        self.slice_opacity = op_pct / 100.0
        self.show_captions = bool(cfg.get("donut_show_captions", True))
        self.reduce_animations = bool(cfg.get("reduce_animations", False))
        self.flip_with_wheel = bool(cfg.get("flip_with_wheel", True))
        self.direct = bool(cfg.get("donut_direct", False))
        self._lang = str(cfg.get("language", "id") or "id")
        self.win_size = (self.outer_radius + self.shadow_pad) * 2
        self.setFixedSize(self.win_size, self.win_size)
        self._apply_window_transparency_mode()
        self.update()

    def enter_chapter(self, idx):
        if 0 <= idx < len(self.chapters):
            self.active_chapter_idx = idx
            self.hovered_index = -1
            self._dwell_idx = -1
            self._hover_weights = [0.0] * len(self.actions)
            self._trans_progress = 1.0 if self.reduce_animations else 0.0
            self._start_anim()

    def go_back_to_chapters(self):
        if self.in_sub_bab:
            self.active_chapter_idx = -1
            self.hovered_index = -1
            self._dwell_idx = -1
            self._hover_weights = [0.0] * len(self.actions)
            self._trans_progress = 1.0 if self.reduce_animations else 0.0
            self._start_anim()

    def flip_side(self):
        """Tab / Mouse wheel: cycles between Bab and Sub-Bab cleanly."""
        if not self.chapters:
            return
        if not self.in_sub_bab:
            target_idx = self.hovered_index if 0 <= self.hovered_index < len(self.chapters) else 0
            self.enter_chapter(target_idx)
        else:
            nxt = self.active_chapter_idx + 1
            if nxt < len(self.chapters):
                self.enter_chapter(nxt)
            else:
                self.go_back_to_chapters()

    def popup_at(self, files, global_x, global_y, disabled_actions=None, open_face="front"):
        self.files = list(files)
        self._popup_disabled_actions = list(self.disabled_actions if disabled_actions is None else disabled_actions)
        self.category_label, self.chapters = classify_files_chapters(
            self.files, disabled_actions=self._popup_disabled_actions, language=self._lang,
            order=self.menu_order)
        preset_chapter = donut_chapter(self.files, self._lang) if self.chapters else None
        if preset_chapter:
            self.chapters.append(preset_chapter)
        if not self.chapters:
            self.active_chapter_idx = -1
            self._anim_timer.stop()
            self.hide()
            return
        if str(open_face or "front").lower() == "back":
            self.active_chapter_idx = 1 if len(self.chapters) > 1 else 0
        elif self.direct:
            # Formats first; the hub, Tab or the wheel lead to the other categories.
            self.active_chapter_idx = next(
                (i for i, chapter in enumerate(self.chapters) if chapter["id"] == "chap_convert"), 0)
        else:
            self.active_chapter_idx = -1
        self.hovered_index = -1
        self._hub_hover = False
        self._dwell_idx = -1
        self._hover_weights = [0.0] * len(self.actions)
        self._open_progress = 1.0 if (self.reduce_animations or not self.aero_enabled) else 0.0
        self._trans_progress = 1.0
        self._apply_window_transparency_mode()

        screen = QtWidgets.QApplication.desktop().availableGeometry(QPoint(global_x, global_y))
        x = max(screen.left() + 6, min(global_x - self.win_size // 2, screen.right() - self.win_size - 6))
        y = max(screen.top() + 6, min(global_y - self.win_size // 2, screen.bottom() - self.win_size - 6))
        self.move(x, y)
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus(Qt.PopupFocusReason)
        self._start_anim()

    def _hit_test_slice(self, pos):
        cx = self.win_size / 2.0
        cy = self.win_size / 2.0
        dx = pos.x() - cx
        dy = pos.y() - cy
        dist = math.hypot(dx, dy)
        if dist < self.inner_radius or dist > self.outer_radius + 10:
            return -1
        acts = self.actions
        n = len(acts)
        if n == 0:
            return -1
        angle = (math.degrees(math.atan2(dy, dx)) + 90.0) % 360.0
        span = 360.0 / n
        offset = angle % span
        half_gap = _slice_gap_degrees(n) / 2.0
        if offset < half_gap or offset > span - half_gap:
            return -1
        return int(angle // span) % n

    def _activate_slice(self, idx):
        acts = self.actions
        if not (0 <= idx < len(acts)):
            return
        item = acts[idx]
        if item.get("is_chapter") and not self.in_sub_bab:
            self.enter_chapter(idx)
            return
        action_id = item["id"]
        files_copy = list(self.files)
        self._anim_timer.stop()
        self._chosen_at = time.monotonic(), self.frameGeometry().center()
        self.hide()
        self.action_selected.emit(files_copy, action_id)

    def recent_center(self):
        """Middle of the wheel if an action was chosen from it a moment ago, else None."""
        chosen = getattr(self, "_chosen_at", None)
        return chosen[1] if chosen and time.monotonic() - chosen[0] < 1.5 else None

    def update_external_hover(self, global_x, global_y):
        if not self.isVisible():
            return
        local_pos = self.mapFromGlobal(QPoint(global_x, global_y))
        idx = self._hit_test_slice(local_pos)
        if idx != self.hovered_index:
            self.hovered_index = idx
            self._dwell_idx = idx
            self._dwell_start = time.time()
            self._start_anim()
        elif not self.in_sub_bab and 0 <= idx < len(self.chapters):
            if self._dwell_idx == idx and (time.time() - self._dwell_start) >= 0.36:
                self.enter_chapter(idx)

    def handle_external_release(self, global_x, global_y):
        if not self.isVisible():
            return
        local_pos = self.mapFromGlobal(QPoint(global_x, global_y))
        idx = self._hit_test_slice(local_pos)
        acts = self.actions
        if 0 <= idx < len(acts):
            item = acts[idx]
            if item.get("is_chapter") and not self.in_sub_bab:
                self.enter_chapter(idx)
                return
            self._activate_slice(idx)
        else:
            cx = self.win_size / 2.0
            cy = self.win_size / 2.0
            if math.hypot(local_pos.x() - cx, local_pos.y() - cy) < self.inner_radius:
                self._anim_timer.stop()
                self.hide()
                self.menu_closed.emit()
            else:
                self.update()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        idx = self._hit_test_slice(event.pos())
        if idx != self.hovered_index:
            self.hovered_index = idx
            self._dwell_idx = idx
            self._dwell_start = time.time()
            self._start_anim()
        elif not self.in_sub_bab and 0 <= idx < len(self.chapters):
            if self._dwell_idx == idx and (time.time() - self._dwell_start) >= 0.36:
                self.enter_chapter(idx)
        event.acceptProposedAction()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        dropped = [u.toLocalFile() for u in urls if u.isLocalFile()]
        if not dropped:
            event.ignore()
            return
        if dropped != self.files:
            # The pointer targeted an action for the previous selection.
            # Show the new categories before letting the user choose an action.
            position = self.mapToGlobal(event.pos())
            self.popup_at(dropped, position.x(), position.y(), self._popup_disabled_actions)
            event.acceptProposedAction()
            return
        idx = self._hit_test_slice(event.pos())
        if 0 <= idx < len(self.actions):
            self._activate_slice(idx)
        event.acceptProposedAction()

    def wheelEvent(self, event):
        if self.flip_with_wheel:
            self.flip_side()
        event.accept()

    def _display_label(self, item):
        if self._lang != "en":
            names = {"Convert": "Konversi", "Tools": "Alat", "PDF Tools": "Alat PDF",
                     "Kompres & Clean": "Kompres PDF", "Combine PDF": "Gabung PDF"}
            return names.get(item["label"], item["label"])
        return item["label"]

    def event(self, event):
        if event.type() == QtCore.QEvent.ToolTip:
            idx = self._hit_test_slice(event.pos())
            if 0 <= idx < len(self.actions):
                item = self.actions[idx]
                label = self._display_label(item)
                if item.get("sub"):
                    label += " · " + item["sub"]
                QtWidgets.QToolTip.showText(event.globalPos(), label, self)
            else:
                QtWidgets.QToolTip.hideText()
            return True
        return super(DonutMenuWidget, self).event(event)

    def mouseMoveEvent(self, event):
        cx = self.win_size / 2.0
        cy = self.win_size / 2.0
        dist = math.hypot(event.pos().x() - cx, event.pos().y() - cy)
        hub_h = dist < self.inner_radius
        idx = self._hit_test_slice(event.pos())
        if idx != self.hovered_index or hub_h != self._hub_hover:
            self.hovered_index = idx
            self._hub_hover = hub_h
            self._start_anim()

    def leaveEvent(self, event):
        if self.hovered_index != -1 or self._hub_hover:
            self.hovered_index = -1
            self._hub_hover = False
            self._start_anim()

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            if self.in_sub_bab:
                self.go_back_to_chapters()
            else:
                self._anim_timer.stop()
                self.hide()
                self.menu_closed.emit()
            return
        if event.button() == Qt.MiddleButton:
            self.flip_side()
            return
        if event.button() == Qt.LeftButton:
            cx = self.win_size / 2.0
            cy = self.win_size / 2.0
            dist = math.hypot(event.pos().x() - cx, event.pos().y() - cy)
            if dist < self.inner_radius:
                if self.in_sub_bab:
                    self.go_back_to_chapters()
                else:
                    self._anim_timer.stop()
                    self.hide()
                    self.menu_closed.emit()
                return
            idx = self._hit_test_slice(event.pos())
            if 0 <= idx < len(self.actions):
                self._activate_slice(idx)

    def changeEvent(self, event):
        if event.type() == QtCore.QEvent.WindowDeactivate and self.isVisible():
            self._anim_timer.stop()
            self.hide()
            self.menu_closed.emit()
        super(DonutMenuWidget, self).changeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self._anim_timer.stop()
            self.hide()
            self.menu_closed.emit()
        elif event.key() == Qt.Key_Backspace:
            if self.in_sub_bab:
                self.go_back_to_chapters()
        elif event.key() in (Qt.Key_Left, Qt.Key_Up, Qt.Key_Right, Qt.Key_Down):
            count = len(self.actions)
            if count:
                forward = event.key() in (Qt.Key_Right, Qt.Key_Down)
                if self.hovered_index < 0:
                    self.hovered_index = 0 if forward else count - 1
                else:
                    self.hovered_index = (self.hovered_index + (1 if forward else -1)) % count
                self._hub_hover = False
                self._start_anim()
        elif event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if self.hovered_index >= 0 and not event.isAutoRepeat():
                self._activate_slice(self.hovered_index)
        elif event.key() in (Qt.Key_Tab, Qt.Key_Space):
            self.flip_side()
        else:
            super().keyPressEvent(event)

    def _paint_action(self, painter, act, ring, index, x, y, fills, hover):
        size, icon, items = ring
        lines, caption = items[index]
        font = QFont("Segoe UI", size, QFont.Bold)
        metrics = QFontMetrics(font)
        small = QFont("Segoe UI", 8)
        line_h, cap_h = metrics.height() - 2, QFontMetrics(small).height() - 1
        top = y - ((icon + 3 if icon else 0) + line_h * len(lines) + (cap_h if caption else 0)) / 2.0

        def tone(color):
            return ink(mix(self.palette["onAccent"], color, hover), *fills)
        if icon:
            painter.drawPixmap(QPointF(x - icon / 2.0, top), get_svg_pixmap(
                _ICON_OF[act["id"]], ink(icon_color(self.palette, act.get("color", self.palette["accent"]), hover), *fills).name(), icon))
            top += icon + 3
        painter.setFont(font)
        painter.setPen(tone(self.palette["text"]))
        for line in lines:
            painter.drawText(QRectF(x - 90, top - 2, 180, line_h + 4), Qt.AlignCenter, line)
            top += line_h
        if caption:
            painter.setFont(small)
            painter.setPen(tone(self.palette["textSecondary"]))
            painter.drawText(QRectF(x - 90, top - 1, 180, cap_h + 2), Qt.AlignCenter, caption)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        cx = self.win_size / 2.0
        cy = self.win_size / 2.0

        e_open = _ease_out_quint(self._open_progress)
        move = donut_move(self.palette)
        entering = self._open_progress if self._open_progress < 1.0 else self._trans_progress

        if self.aero_enabled:
            painter.setOpacity(e_open)

        painter.translate(cx, cy)
        # Themes open the wheel differently: a spin, a flicker, or a plain zoom.
        style = (self.palette.get("motion") or {}).get("transition", "rise")
        if not self.reduce_animations and e_open < 1.0 and move.enter in ("zoom", "fade", "fan"):
            painter.rotate({"slide": -38.0, "wipe": 38.0, "zoom": -90.0}.get(style, 0.0) * (1.0 - e_open))
            if style == "glitch":
                painter.translate(9.0 * (1.0 - e_open) * (1 if int(self._open_progress * 20) % 2 else -1), 0)
        painter.translate(-cx, -cy)

        bg_col = QColor(self.palette["page"])
        surf_col = QColor(self.palette["surface"])
        alt_col = QColor(self.palette["surfaceAlt"])
        border_col = QColor(self.palette["border"])
        text_col = QColor(self.palette["text"])
        sub_col = QColor(self.palette["textSecondary"])
        accent_col = QColor(self.palette["accent"])

        acts = self.actions
        n = len(acts)
        r_out = float(self.outer_radius)
        r_in = self.inner_radius + 6.0
        if self.aero_enabled:
            # Almost invisible, but it keeps clicks between the capsules from
            # reaching the window below.
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(0, 0, 0, 2))
            painter.drawEllipse(QPointF(cx, cy), r_out, r_out)
            shadow = self._shadow_pixmap(n, r_in, r_out)
            painter.setOpacity(entering ** 3 if move.stagger else _ease_out_quint(entering) ** 2)
            painter.drawPixmap(QPointF(0, 0), shadow)
            painter.setOpacity(1.0)
        else:
            painter.fillRect(self.rect(), bg_col)

        self._ensure_hover_weights()
        gap, corner = shape_of(look_of(self.palette), n) if n else (None, None)
        base_a = int(round(255 * max(0.35, min(1.0, self.slice_opacity)))) if self.aero_enabled else 255
        ring = None
        if acts and not acts[0].get("is_chapter"):
            icons = all(act["id"] in _ICON_OF for act in acts)
            ring = ring_layout(tuple(self._display_label(act) for act in acts),
                               tuple(act.get("sub") or "" for act in acts) if self.show_captions else (), r_in, r_out, icons, gap, corner)
        for i, act in enumerate(acts):
            raw = eased(move, self._hover_weights[i]) if i < len(self._hover_weights) else 0.0
            hw = max(0.0, min(1.0, raw))
            mid_rad = math.radians((i + 0.5) * 360.0 / n - 90.0)
            opacity, outwards, below, scale = (1.0, 0.0, 0.0, 1.0) if entering >= 1.0 else arrival(move, entering, i, n)
            scx = cx + (raw * move.lift + outwards) * math.cos(mid_rad)
            scy = cy + (raw * move.lift + outwards) * math.sin(mid_rad) + below
            painter.save()
            painter.setOpacity(opacity)
            if scale != 1.0:
                ox, oy = capsule_center(n, i, r_in, r_out)
                painter.translate(cx + ox, cy + oy)
                painter.scale(scale, scale)
                painter.translate(-cx - ox, -cy - oy)
            path = capsule_path(n, i, r_in, r_out, gap, corner).translated(scx, scy)

            if hw > 0.02:
                # Soft halo around the capsule under the pointer.
                painter.setBrush(Qt.NoBrush)
                for halo_w, halo_a in ((9.0, 34), (5.0, 60)):
                    halo = QColor(accent_col)
                    halo.setAlpha(int(halo_a * hw))
                    painter.setPen(QPen(halo, halo_w))
                    painter.drawPath(path)
            fills = paint_capsule(painter, path, self.palette, hw, int(_lerp(base_a, min(255, base_a + 12), hw)))

            dx, dy = capsule_center(n, i, r_in, r_out)
            tx, ty = scx + dx, scy + dy
            if not act.get("is_chapter"):
                self._paint_action(painter, act, ring, i, tx, ty, fills, hw)
                painter.restore()
                continue
            icon, icon_top, label_top, label_w, caption_top, caption_w = capsule_layout(
                n, i, r_in, r_out, True, self.show_captions, gap, corner)
            if icon:
                own = icon_color(self.palette, act.get("color", self.palette["accent"]), hw)
                painter.drawPixmap(QPointF(tx - icon / 2.0, ty + icon_top),
                                   get_svg_pixmap(act.get("icon", "file"), ink(own, *fills).name(), icon))

            label = self._display_label(act)
            lbl_font = _fit_font(label, "Segoe UI", 10 if n <= 9 else 9, 6, True, label_w)
            painter.setFont(lbl_font)
            painter.setPen(ink(mix(self.palette["onAccent"], self.palette["text"], hw), *fills))
            label = QFontMetrics(lbl_font).elidedText(label, Qt.ElideRight, label_w)
            painter.drawText(QRectF(tx - 70, ty + label_top - 2, 140, 22), Qt.AlignCenter, label)

            if caption_w:
                sub_txt = act.get("sub", "")
                sub_font = _fit_font(sub_txt, "Segoe UI", 8, 6, False, caption_w)
                painter.setFont(sub_font)
                painter.setPen(ink(mix(self.palette["onAccent"], self.palette["textSecondary"], hw), *fills))
                caption = QFontMetrics(sub_font).elidedText(sub_txt, Qt.ElideRight, caption_w)
                painter.drawText(QRectF(tx - 70, ty + caption_top, 140, 14), Qt.AlignCenter, caption)
            painter.restore()

        painter.setOpacity(_ease_out_quint(self._open_progress) if self.aero_enabled else 1.0)
        # Center hub: danger tint when a click on it would close the menu
        hub_r = self.inner_radius - 5.0
        danger_col = QColor(self.palette.get("danger", "#C73A39"))
        closing = self._hub_hover and not self.in_sub_bab
        if closing:
            hub_bg = _lerp_color(surf_col, danger_col, 0.16)
            hub_border = danger_col
        else:
            hub_bg = QColor(hub_color(self.palette))
            if self._hub_hover:
                hub_bg = _lerp_color(hub_bg, alt_col, 0.5)
            hub_border = accent_col if self.in_sub_bab or look_of(self.palette).edge > 0.6 else border_col
        if self.aero_enabled:
            hub_bg.setAlpha(248)
        painter.setPen(QPen(hub_border, 1.2 if not self._hub_hover else 2.0))
        painter.setBrush(QBrush(hub_bg))
        painter.drawEllipse(QPointF(cx, cy), hub_r, hub_r)
        paint_rim(painter, QPointF(cx, cy), hub_r - 4.0, r_out + 5.0, self.palette)

        cnt = len(self.files)
        main_ext = ""
        if self.files:
            ext0 = os.path.splitext(self.files[0])[1].lstrip(".").upper()
            main_ext = ext0 if ext0 else "FOLDER"

        en = self._lang == "en"
        count_txt = "{0} × {1}".format(cnt, main_ext) if main_ext else "{0} File".format(cnt)
        if self.in_sub_bab:
            icon, title = "undo", self._display_label(self.chapters[self.active_chapter_idx])
            back = ("Categories" if en else "Kategori") if self.direct else ("Back" if en else "Kembali")
            lines = (back, count_txt)
        elif closing:
            icon, title, lines = "close", "Close" if en else "Tutup", ("Esc",)
        else:
            icon, title = None, count_txt
            lines = ("Choose a category" if en else "Pilih kategori", "↑ ↓ · Enter")
        if not closing and look_of(self.palette).hub == "accent":
            text_col = sub_col = accent_col = QColor(self.palette["onAccent"])
        rows = [(title, 11, True, QColor(readable_color(text_col.name(), hub_bg.name())))]
        muted = QColor(readable_color(sub_col.name(), hub_bg.name()))
        rows += [(line, 8, False, muted) for line in lines]
        if hub_r < 48:
            rows = rows[:2]
        icon_h = 20 if icon and hub_r >= 48 else 0
        heights = [18] + [14] * (len(rows) - 1)
        y = cy - (sum(heights) + (icon_h + 2 if icon_h else 0)) / 2.0
        if icon_h:
            tint = readable_color((danger_col if closing else accent_col).name(), hub_bg.name())
            painter.drawPixmap(QPointF(cx - 9, y), get_svg_pixmap(icon, QColor(tint).name(), 18))
            y += icon_h + 2
        for (line, size, bold, color), height in zip(rows, heights):
            # The circle is narrower away from its middle.
            far = max(abs(y - cy), abs(y + height - cy))
            room = 2.0 * math.sqrt(max(0.0, (hub_r - 5.0) ** 2 - far ** 2))
            font = _fit_font(line, "Segoe UI", size, 6, bold, room)
            painter.setFont(font)
            painter.setPen(color)
            line = QFontMetrics(font).elidedText(line, Qt.ElideRight, int(room))
            painter.drawText(QRectF(cx - hub_r, y, hub_r * 2, height), Qt.AlignCenter, line)
            y += height

    def _shadow_pixmap(self, count, r_in, r_out):
        """Drop shadow of the resting wheel; drawn once, then reused every frame."""
        ratio = self.devicePixelRatioF()
        dark = QColor(self.palette["page"]).lightness() < 128
        look = look_of(self.palette)
        light = QColor(self.palette["accent"]) if look.glow else QColor(0, 0, 0)
        key = (count, r_in, r_out, self.win_size, self.inner_radius, dark, ratio, look, light.name())
        if self._shadow_key != key:
            pixmap = QPixmap(int(math.ceil(self.win_size * ratio)), int(math.ceil(self.win_size * ratio)))
            pixmap.setDevicePixelRatio(ratio)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing, True)
            center = self.win_size / 2.0
            painter.translate(center, center + (0.0 if look.glow else 3.0))
            hub = QPainterPath()
            hub.addEllipse(QPointF(0, 0), self.inner_radius - 5.0, self.inner_radius - 5.0)
            shapes = [capsule_path(count, i, r_in, r_out, *shape_of(look, count)) for i in range(count)] + [hub]
            painter.setBrush(Qt.NoBrush)
            for width in (18, 15, 12, 9, 6, 3):
                light.setAlpha(16 if dark else 6)
                painter.setPen(QPen(light, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                for shape in shapes:
                    painter.drawPath(shape)
            painter.end()
            self._shadow_key, self._shadow = key, pixmap
        return self._shadow


class FloatingBadgeWidget(QtWidgets.QWidget):
    files_dropped = pyqtSignal(list, int, int)
    open_home_requested = pyqtSignal()
    position_changed = pyqtSignal(int, int)

    def __init__(self, palette):
        super(FloatingBadgeWidget, self).__init__(None)
        self.palette = palette
        self.busy = False
        self.pct = 0
        self.completed = False
        self.success = False
        self.ring_style = "arc"
        self.drag_offset = None
        self.size_px = 68

        self.setFixedSize(self.size_px, self.size_px)
        self.setAcceptDrops(True)
        self.setToolTip("Progres File")
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
        )
        icon_file = get_resource_path(os.path.join("assets", "filee.png"))
        self.logo_pix = QPixmap(icon_file) if os.path.exists(icon_file) else QPixmap()
        self._apply_window_transparency_mode()

    def _apply_window_transparency_mode(self):
        if is_dwm_aero_enabled():
            self.setAttribute(Qt.WA_TranslucentBackground, True)
            self.clearMask()
        else:
            self.setAttribute(Qt.WA_TranslucentBackground, False)
            self.setMask(QRegion(2, 2, self.size_px - 4, self.size_px - 4, QRegion.Ellipse))

    def update_palette(self, palette):
        self.palette = palette
        self.update()

    def set_progress(self, busy, pct=0):
        self.busy = busy
        self.pct = pct
        self.completed = False
        self.success = False
        self.update()

    def set_result(self, success):
        self.busy = False
        self.completed = True
        self.success = bool(success)
        if self.success:
            self.pct = 100
        self.update()

    def set_ring_style(self, style):
        self.ring_style = "ticks" if str(style).lower() == "ticks" else "arc"
        self.update()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        paths = [u.toLocalFile() for u in urls if u.isLocalFile() and os.path.exists(u.toLocalFile())]
        if paths:
            gpos = self.mapToGlobal(event.pos())
            self.files_dropped.emit(paths, gpos.x(), gpos.y())
        event.acceptProposedAction()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_offset = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self.drag_offset is not None and (event.buttons() & Qt.LeftButton):
            self.move(event.globalPos() - self.drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event):
        if self.drag_offset is not None:
            self.drag_offset = None
            self.position_changed.emit(self.x(), self.y())

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.open_home_requested.emit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        bg = QColor(self.palette["surface"])
        if is_dwm_aero_enabled():
            bg.setAlpha(240)
        accent = QColor(self.palette["accent"])
        border = QColor(self.palette["border"])
        rect = QRectF(4, 4, self.size_px - 8, self.size_px - 8)

        p.setPen(QPen(accent if self.busy else border, 2.2))
        p.setBrush(QBrush(bg))
        p.drawEllipse(rect)

        if self.busy or self.completed:
            ring_color = QColor(
                self.palette.get("success", "#2ECC71") if self.success else
                self.palette.get("danger", "#EF4444") if self.completed else
                self.palette.get("accent", "#7F77DD")
            )
            if self.ring_style == "ticks":
                cx = self.size_px / 2.0
                cy = self.size_px / 2.0
                r_o = self.size_px / 2.0 - 7.0
                r_i = r_o - 5.5
                total_ticks = 32
                lit = int(round(total_ticks * max(0, min(100, self.pct)) / 100.0))
                dim_col = QColor(self.palette.get("border", "#454542"))
                for ti in range(total_ticks):
                    ang = math.radians(ti * (360.0 / total_ticks) - 90.0)
                    p.setPen(QPen(ring_color if ti < lit else dim_col, 1.8, Qt.SolidLine, Qt.RoundCap))
                    p.drawLine(
                        QPointF(cx + r_i * math.cos(ang), cy + r_i * math.sin(ang)),
                        QPointF(cx + r_o * math.cos(ang), cy + r_o * math.sin(ang)),
                    )
            else:
                pen_arc = QPen(ring_color, 4.5)
                pen_arc.setCapStyle(Qt.RoundCap)
                p.setPen(pen_arc)
                p.drawArc(rect.adjusted(2, 2, -2, -2), 90 * 16, int(-3.6 * self.pct * 16))
            p.setPen(ring_color if self.completed else QColor(self.palette["text"]))
            if self.completed:
                p.setFont(QFont("Segoe UI", 17, QFont.Bold))
                p.drawText(rect, Qt.AlignCenter, "✓" if self.success else "×")
            else:
                p.setFont(QFont("Segoe UI", 9, QFont.Bold))
                p.drawText(rect, Qt.AlignCenter, "{0}%".format(self.pct))
        elif not self.logo_pix.isNull():
            scaled = self.logo_pix.scaled(38, 38, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            p.drawPixmap((self.size_px - scaled.width()) // 2, (self.size_px - scaled.height()) // 2, scaled)
        else:
            p.setPen(accent)
            p.setFont(QFont("Segoe UI", 14, QFont.Bold))
            p.drawText(rect, Qt.AlignCenter, "F")
