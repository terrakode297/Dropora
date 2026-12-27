# -*- coding: utf-8 -*-
"""
Fluent Main Window matched to KnifeLemon/Filee (Filee-main/src/Filee.App).
- Soft cream/charcoal surfaces (#F6F5F1 / #1B1B19), elevated rounded cards (16px),
  signature #7F77DD violet accent, filled Material SVG icons, and collapsible 64/230px nav rail.
- 8 Pages mirroring MainWindowViewModel:
  Beranda, Umum, Pemicu, Toolbar Donut, Watch Folders, Tema, Mesin, Tentang.
Strictly Python 3.8 compatible.
"""

import os
import json
import math

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QIcon, QFont, QPixmap

from .win7_compat import (
    is_autostart_enabled,
    set_autostart_enabled,
    get_resource_path,
    is_context_menu_installed,
    install_context_menu,
    uninstall_context_menu,
    export_portable_reg_files,
    validate_and_sanitize_config,
    get_storage_status,
    open_path,
    contrast_text,
    readable_color,
    APP_DIR,
    DATA_DIR,
)
from .converters import get_engine_status, get_unique_output_path
from .donut_menu import capsule_center, capsule_path, capsule_width
from .donut_page import DonutPage
from .donut_style import hub_color, hub_text, ink, look_of, paint_capsule, paint_rim, shape_of
from .glass import AmbientWidget, install_ambient
from .nav_bars import LAYOUTS, DockBar, TopBar, layout_of, layout_preview
from .motion import ActionTile, NavPill, TransitionOverlay
from .presets import PREFIX as PRESET_PREFIX
from .queue_panel import QueuePage
from .theme_tokens import GROUPS, build_app_stylesheet, list_themes, theme_preview
from .widgets import SectionTabs, ElidedLabel, ThumbnailLoader, rounded_thumb
from .icons import get_svg_icon, get_svg_pixmap
from .logging_utils import get_logger
from .i18n import tr
from .i18n import ui_text
from . import engine_setup, features, system_check
from .update_checker import APP_VERSION, GITHUB_REPOSITORY
from .update_ui import UpdateManager
from .about_page import AboutPage
from .profiles import (
    ALL_PRESET_ACTIONS,
    preset_actions_for_language,
    ALL_IMAGE_EXTS,
    PDF_EXTS,
    DOC_EXTS,
    SHEET_EXTS,
    PRES_EXTS,
    TEXT_EXTS,
    DATA_EXTS,
    SUBTITLE_EXTS,
    SVG_EXTS,
    VIDEO_EXTS,
    AUDIO_EXTS,
    ARCHIVE_EXTS,
    classify_files_chapters,
)


_ENGINE_NOTES = {
    "Pillow (Gambar)": "JPG, PNG, WEBP, TIFF, BMP, ICO, ICNS, GIF, Upscale 2x/4x HD",
    "PyMuPDF (PDF Lossless)": "Merge, Split, Rotate, PDF <-> Gambar 300 DPI, XLSX/PPTX/MD",
    "pdf2docx (PDF -> Word HQ)": "Rekonstruksi layout, tabel & gambar PDF ke .docx offline",
    "pillow-heif (HEIC/HEIF)": "Foto iPhone / Apple HEIC & HEIF",
    "psd-tools (PSD/PSB)": "Adobe Photoshop PSD / PSB ke PNG/JPG/PDF",
    "PyQt5.QtSvg (Vektor SVG)": "Render SVG 4x Ultra Anti-Aliasing",
    "QtPrintSupport (Vector PDF)": "Ekspor SVG & Teks ke PDF Vektor",
    "AI (Hapus Latar)": "Pisahkan objek dari latar foto, tanpa internet",
    "Ghostscript (EPS dan PDF/A)": "EPS, PS, dan Illustrator lama ke PDF atau PNG. PDF ke EPS dan PDF/A",
    "Pandoc (LaTeX, EPUB, ODT)": "Markdown, HTML, LaTeX, Word, ODT, dan EPUB saling diubah",
    "ExifTool (Metadata)": "Lihat dan edit data tersembunyi di foto, PDF, dan video",
    "OCR (Teks di Gambar)": "Baca teks Indonesia & Inggris dari foto dan scan, tanpa internet",
    "FFmpeg (Video/Audio)": "MP4, MKV, MOV, GIF, MP3, WAV, FLAC, Trim",
    "7-Zip (Arsip .7z)": "Buat & Ekstrak arsip .7z dan ekstrak .iso (bawaan / 7z.exe)",
    "WinRAR (Buat & Ekstrak RAR)": "Buat & Ekstrak arsip .rar via WinRAR",
    "MS Office / WPS (COM)": "Word, Excel, PowerPoint & WPS (Layout Asli 100% Utuh)",
    "LibreOffice (Office HQ)": "Opsional untuk konversi layout Office penuh (DOCX/XLSX/PPTX -> PDF)",
}

_ENGINE_KEYS = {
    "FFmpeg (Video/Audio)": "ffmpeg", "Ghostscript (EPS dan PDF/A)": "ghostscript",
    "Pandoc (LaTeX, EPUB, ODT)": "pandoc", "ExifTool (Metadata)": "exiftool",
}

_ENGINE_DISPLAY_EN = {
    "AI (Hapus Latar)": "AI (Remove Background)",
    "Ghostscript (EPS dan PDF/A)": "Ghostscript (EPS and PDF/A)",
    "Pillow (Gambar)": "Pillow (Images)",
    "PyMuPDF (PDF Lossless)": "PyMuPDF (Lossless PDF)",
    "pdf2docx (PDF -> Word HQ)": "pdf2docx (PDF -> Word HQ)",
    "pillow-heif (HEIC/HEIF)": "pillow-heif (HEIC/HEIF)",
    "psd-tools (PSD/PSB)": "psd-tools (PSD/PSB)",
    "PyQt5.QtSvg (Vektor SVG)": "PyQt5.QtSvg (Vector SVG)",
    "QtPrintSupport (Vector PDF)": "QtPrintSupport (Vector PDF)",
    "OCR (Teks di Gambar)": "OCR (Text in Images)",
    "FFmpeg (Video/Audio)": "FFmpeg (Video/Audio)",
    "7-Zip (Arsip .7z)": "7-Zip (.7z Archives)",
    "WinRAR (Buat & Ekstrak RAR)": "WinRAR (Create & Extract RAR)",
    "MS Office / WPS (COM)": "MS Office / WPS (COM)",
    "LibreOffice (Office HQ)": "LibreOffice (Office HQ)",
}

_ENGINE_NOTES_EN = {
    "Pillow (Gambar)": "JPG, PNG, WEBP, TIFF, BMP, ICO, ICNS, GIF, HD 2x/4x Upscale",
    "PyMuPDF (PDF Lossless)": "Merge, Split, Rotate, PDF <-> Images 300 DPI, XLSX/PPTX/MD",
    "pdf2docx (PDF -> Word HQ)": "Reconstructs PDF layout, tables & images into offline .docx",
    "pillow-heif (HEIC/HEIF)": "Apple iPhone HEIC & HEIF photos",
    "psd-tools (PSD/PSB)": "Adobe Photoshop PSD / PSB to PNG/JPG/PDF",
    "PyQt5.QtSvg (Vektor SVG)": "4x Ultra Anti-Aliased SVG rasterization",
    "QtPrintSupport (Vector PDF)": "Direct SVG & Text export to crisp Vector PDF",
    "AI (Hapus Latar)": "Separates the subject from the photo background, offline",
    "Ghostscript (EPS dan PDF/A)": "EPS, PS and older Illustrator files to PDF or PNG. PDF to EPS and PDF/A",
    "Pandoc (LaTeX, EPUB, ODT)": "Markdown, HTML, LaTeX, Word, ODT and EPUB into each other",
    "ExifTool (Metadata)": "View and edit hidden data in photos, PDFs and videos",
    "OCR (Teks di Gambar)": "Reads Indonesian & English text in photos and scans, offline",
    "FFmpeg (Video/Audio)": "MP4, MKV, MOV, GIF, MP3, WAV, FLAC, Clip Trim",
    "7-Zip (Arsip .7z)": "Create & extract .7z archives and extract .iso (built-in / 7z.exe)",
    "WinRAR (Buat & Ekstrak RAR)": "Create & extract .rar archives via WinRAR",
    "MS Office / WPS (COM)": "Word, Excel, PowerPoint & WPS (100% original layout)",
    "LibreOffice (Office HQ)": "Optional full Office layout converter (DOCX/XLSX/PPTX -> PDF)",
}

def _contrast_text_for(hex_color):
    return contrast_text(hex_color)


def _render_keycaps_into(layout, hotkey_str, pal, powertoys_blue=False):
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.hide()
            w.setParent(None)
            w.deleteLater()
    parts = [p.strip() for p in (hotkey_str or "Ctrl").split("+") if p.strip()]
    if not parts:
        parts = ["Ctrl"]
    bg_col = pal.get("accent", "#7F77DD")
    fg_col = _contrast_text_for(bg_col)
    for p in parts:
        low = p.lower()
        cap = QtWidgets.QLabel()
        cap.setAlignment(QtCore.Qt.AlignCenter)
        cap.setMinimumSize(36, 32)
        cap.setFixedHeight(32)
        cap.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        if low in ("win", "meta", "windows"):
            cap.setPixmap(get_svg_pixmap("windows", fg_col, 14))
            cap.setStyleSheet(
                "background-color: {bg}; border-radius: 7px; padding: 0px 10px;".format(bg=bg_col)
            )
        else:
            cap.setText(p)
            cap.setStyleSheet(
                "background-color: {bg}; color: {fg}; border-radius: 7px; "
                "padding: 0px 12px; font-weight: bold; font-size: 9.5pt;".format(bg=bg_col, fg=fg_col)
            )
        layout.addWidget(cap)


class ShortcutRecorderDialog(QtWidgets.QDialog):
    """Dialog perekam pintasan bergaya Microsoft PowerToys (mendukung Ctrl, Win, atau kombinasi bebas)."""
    def __init__(self, initial_hotkey, palette, lang="id", parent=None, modifiers_only=False):
        super(ShortcutRecorderDialog, self).__init__(parent)
        self.palette = palette
        self._lang = lang
        self._modifiers_only = bool(modifiers_only)
        self._hotkey = (initial_hotkey or "Ctrl").strip()
        self._peak_mods = []
        self._has_main_key = False
        self.setWindowTitle(tr("trig_drag_title" if self._modifiers_only else "trig_act_title", lang))
        self.setModal(True)
        self.setMinimumWidth(440)

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(14)

        lbl_title = QtWidgets.QLabel(tr("trig_rec_mod_title" if self._modifiers_only else "trig_rec_title", lang))
        lbl_title.setStyleSheet("font-size: 12.5pt; font-weight: bold; background: transparent;")
        lay.addWidget(lbl_title)

        lbl_sub = QtWidgets.QLabel(tr("trig_rec_mod_sub" if self._modifiers_only else "trig_rec_sub", lang))
        lbl_sub.setWordWrap(True)
        lbl_sub.setStyleSheet("color: {textSecondary}; font-size: 9pt; background: transparent;".format(**palette))
        lay.addWidget(lbl_sub)

        box = QtWidgets.QFrame()
        box.setStyleSheet(
            "background-color: {surfaceAlt}; border: 1.5px solid {accent}; "
            "border-radius: 12px; padding: 14px;".format(**palette)
        )
        self.cap_row = QtWidgets.QHBoxLayout(box)
        self.cap_row.setContentsMargins(12, 12, 12, 12)
        self.cap_row.setSpacing(8)
        self.cap_row.setAlignment(QtCore.Qt.AlignCenter)
        _render_keycaps_into(self.cap_row, self._hotkey, self.palette, powertoys_blue=True)
        lay.addWidget(box)

        btn_row = QtWidgets.QHBoxLayout()
        btn_reset = QtWidgets.QPushButton(ui_text("Reset (Ctrl)", self._lang))
        btn_reset.setAutoDefault(False)
        btn_reset.setFocusPolicy(QtCore.Qt.NoFocus)
        btn_reset.clicked.connect(self._reset_ctrl)
        btn_cancel = QtWidgets.QPushButton(tr("th_cancel", lang))
        btn_cancel.setAutoDefault(False)
        btn_cancel.setFocusPolicy(QtCore.Qt.NoFocus)
        btn_cancel.clicked.connect(self.reject)
        btn_save = QtWidgets.QPushButton(tr("th_save", lang))
        btn_save.setObjectName("PrimaryBtn")
        btn_save.setAutoDefault(False)
        btn_save.setFocusPolicy(QtCore.Qt.NoFocus)
        btn_save.clicked.connect(self.accept)
        btn_row.addWidget(btn_reset)
        btn_row.addStretch()
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_save)
        lay.addLayout(btn_row)

    def _reset_ctrl(self):
        self._hotkey = "Ctrl"
        _render_keycaps_into(self.cap_row, self._hotkey, self.palette, powertoys_blue=True)

    def hotkey_text(self):
        return self._hotkey or "Ctrl"

    def _mods_from_event(self, event):
        mods = event.modifiers()
        parts = []
        if mods & QtCore.Qt.MetaModifier or event.key() == QtCore.Qt.Key_Meta:
            parts.append("Win")
        if mods & QtCore.Qt.ControlModifier or event.key() == QtCore.Qt.Key_Control:
            parts.append("Ctrl")
        if mods & QtCore.Qt.AltModifier or event.key() in (QtCore.Qt.Key_Alt, QtCore.Qt.Key_AltGr):
            parts.append("Alt")
        if mods & QtCore.Qt.ShiftModifier or event.key() == QtCore.Qt.Key_Shift:
            parts.append("Shift")
        return parts

    def keyPressEvent(self, event):
        key = event.key()
        if key == QtCore.Qt.Key_unknown:
            return
        mods_list = self._mods_from_event(event)
        is_mod_only = key in (
            QtCore.Qt.Key_Control,
            QtCore.Qt.Key_Shift,
            QtCore.Qt.Key_Alt,
            QtCore.Qt.Key_Meta,
            QtCore.Qt.Key_AltGr,
        )
        if is_mod_only:
            self._has_main_key = False
            if len(mods_list) >= len(self._peak_mods):
                self._peak_mods = mods_list
            if mods_list:
                self._hotkey = "+".join(mods_list)
                _render_keycaps_into(self.cap_row, self._hotkey, self.palette, powertoys_blue=True)
            event.accept()
            return

        if key == QtCore.Qt.Key_Escape and not mods_list:
            self.reject()
            return

        if self._modifiers_only:
            if mods_list:
                self._hotkey = "+".join(mods_list)
                _render_keycaps_into(self.cap_row, self._hotkey, self.palette, powertoys_blue=True)
            event.accept()
            return

        if key == QtCore.Qt.Key_Space:
            key_name = "Space"
        else:
            key_name = QtGui.QKeySequence(key).toString()
        if not key_name:
            return
        self._has_main_key = True
        self._peak_mods = []
        parts = list(mods_list) + [key_name]
        self._hotkey = "+".join(parts)
        _render_keycaps_into(self.cap_row, self._hotkey, self.palette, powertoys_blue=True)
        event.accept()

    def keyReleaseEvent(self, event):
        if not self._has_main_key and self._peak_mods:
            self._hotkey = "+".join(self._peak_mods)
            _render_keycaps_into(self.cap_row, self._hotkey, self.palette, powertoys_blue=True)
            self._peak_mods = []
        super(ShortcutRecorderDialog, self).keyReleaseEvent(event)


class ActivationShortcutField(QtWidgets.QFrame):
    """Tampilan keycap badge + tombol edit pensil bergaya Microsoft PowerToys."""
    hotkey_changed = pyqtSignal(str)

    def __init__(self, initial="Ctrl", palette=None, lang="id", parent=None, modifiers_only=False, suffix_badge=""):
        super(ActivationShortcutField, self).__init__(parent)
        self.palette = palette or {}
        self._lang = lang
        self._modifiers_only = bool(modifiers_only)
        self._suffix_badge = (suffix_badge or "").strip()
        self._hotkey = (initial or "Ctrl").strip()
        self.setObjectName("ShortcutBox")
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        self._apply_box_style()
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(8)

        self.cap_lay = QtWidgets.QHBoxLayout()
        self.cap_lay.setContentsMargins(0, 0, 0, 0)
        self.cap_lay.setSpacing(6)
        lay.addLayout(self.cap_lay)

        self.btn_edit = QtWidgets.QPushButton()
        self.btn_edit.setToolTip(tr("trig_drag_title" if self._modifiers_only else "trig_act_title", lang))
        self.btn_edit.setFixedSize(30, 30)
        self.btn_edit.setAutoDefault(False)
        self.btn_edit.setFocusPolicy(QtCore.Qt.NoFocus)
        self.btn_edit.setIcon(get_svg_icon("edit", self.palette.get("text", "#F1EFE8"), 15))
        self.btn_edit.setStyleSheet(
            "QPushButton { background: transparent; border: none; border-radius: 6px; padding: 0px; }"
            "QPushButton:hover { background-color: rgba(255,255,255,0.10); }"
        )
        self.btn_edit.clicked.connect(self.open_recorder)
        lay.addWidget(self.btn_edit)
        self._refresh_caps()

    def _apply_box_style(self):
        self.setStyleSheet(
            "QFrame#ShortcutBox {{ background-color: {surfaceAlt}; "
            "border: 1px solid {border}; border-radius: 11px; }}".format(**self.palette)
        )

    def update_palette(self, palette):
        self.palette = palette
        self._apply_box_style()
        self.btn_edit.setIcon(get_svg_icon("edit", self.palette.get("text", "#F1EFE8"), 15))
        self._refresh_caps()

    def set_suffix_badge(self, text):
        self._suffix_badge = (text or "").strip()
        self._refresh_caps()

    def _refresh_caps(self):
        disp = self._hotkey
        if self._suffix_badge:
            disp = disp + "+" + self._suffix_badge
        _render_keycaps_into(self.cap_lay, disp, self.palette, powertoys_blue=True)

    def hotkey_text(self):
        return self._hotkey or "Ctrl"

    def set_hotkey_text(self, text):
        self._hotkey = (text or "Ctrl").strip()
        self._refresh_caps()

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.open_recorder()
        super(ActivationShortcutField, self).mousePressEvent(event)

    def open_recorder(self):
        dlg = ShortcutRecorderDialog(self._hotkey, self.palette, self._lang, self, modifiers_only=self._modifiers_only)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.set_hotkey_text(dlg.hotkey_text())
            self.hotkey_changed.emit(self._hotkey)


class _SmoothScrollArea(QtWidgets.QScrollArea):
    """QScrollArea with silky 60fps eased wheel scrolling matching Dropora's Avalonia ScrollViewer."""
    def __init__(self, cfg_owner=None, parent=None):
        super(_SmoothScrollArea, self).__init__(parent)
        self._cfg_owner = cfg_owner
        self._target_y = None
        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._step_scroll)
        self.setWidgetResizable(True)
        self.setFrameShape(QtWidgets.QFrame.NoFrame)

    def wheelEvent(self, event):
        sb = self.verticalScrollBar()
        if sb is None or sb.maximum() <= 0:
            super(_SmoothScrollArea, self).wheelEvent(event)
            return
        delta = event.angleDelta().y()
        if delta == 0:
            super(_SmoothScrollArea, self).wheelEvent(event)
            return
        reduce_anim = False
        if self._cfg_owner is not None and hasattr(self._cfg_owner, "cfg"):
            reduce_anim = bool(self._cfg_owner.cfg.get("reduce_animations", False))
        step = int(round(-delta * 0.72))
        if reduce_anim:
            sb.setValue(max(sb.minimum(), min(sb.maximum(), sb.value() + step)))
            event.accept()
            return
        if self._target_y is None or not self._timer.isActive():
            self._target_y = float(sb.value())
        self._target_y = max(float(sb.minimum()), min(float(sb.maximum()), self._target_y + step))
        if not self._timer.isActive():
            self._timer.start()
        event.accept()

    def _step_scroll(self):
        sb = self.verticalScrollBar()
        if sb is None or self._target_y is None:
            self._timer.stop()
            return
        cur = float(sb.value())
        diff = self._target_y - cur
        if abs(diff) < 0.8:
            sb.setValue(int(round(self._target_y)))
            self._target_y = None
            self._timer.stop()
            return
        nxt = cur + diff * 0.24
        if int(round(nxt)) == int(cur):
            nxt = cur + (1.0 if diff > 0 else -1.0)
        sb.setValue(int(round(nxt)))


class ToggleSwitch(QtWidgets.QWidget):
    """Pill toggle switch with animated knob + optional On/Off label matching original Dropora."""
    toggled = pyqtSignal(bool)

    def __init__(self, checked=False, palette=None, parent=None, show_label=True):
        super(ToggleSwitch, self).__init__(parent)
        self._checked = bool(checked)
        self._pos = 1.0 if self._checked else 0.0
        self._show_label = bool(show_label)
        self.palette = palette or {}
        self._anim = None
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setFocusPolicy(QtCore.Qt.TabFocus)
        self.setFixedSize(76 if self._show_label else 44, 24)
        self.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)

    def isChecked(self):
        return self._checked

    def setChecked(self, val):
        new_val = bool(val)
        if new_val == self._checked:
            return
        self._checked = new_val
        self._animate_to(1.0 if new_val else 0.0)
        self.toggled.emit(self._checked)

    def update_palette(self, pal):
        self.palette = pal or {}
        self.update()

    def _animate_to(self, target):
        if self._anim is not None:
            try:
                self._anim.stop()
            except Exception:
                pass
        anim = QtCore.QVariantAnimation(self)
        anim.setDuration(140)
        anim.setStartValue(float(self._pos))
        anim.setEndValue(float(target))
        anim.setEasingCurve(QtCore.QEasingCurve.OutCubic)
        anim.valueChanged.connect(self._on_anim_val)
        self._anim = anim
        anim.start()

    def _on_anim_val(self, val):
        self._pos = float(val)
        self.update()

    def keyPressEvent(self, event):
        if event.key() in (QtCore.Qt.Key_Space, QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
            self.setChecked(not self._checked)
        else:
            super(ToggleSwitch, self).keyPressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton and self.rect().contains(event.pos()):
            self.setChecked(not self._checked)
        super(ToggleSwitch, self).mouseReleaseEvent(event)

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        tw, th = 40.0, 20.0
        ty = (self.height() - th) / 2.0
        track_rect = QtCore.QRectF(1.0, ty, tw, th)
        if self.hasFocus():
            p.setPen(QtGui.QPen(QtGui.QColor(self.palette.get("text", "#F1EFE8")), 1.6))
            p.setBrush(QtCore.Qt.NoBrush)
            p.drawRoundedRect(track_rect.adjusted(-0.2, -1.2, 1.6, 1.2), 11, 11)

        accent = QtGui.QColor(self.palette.get("accent", "#7F77DD"))
        text_col = QtGui.QColor(self.palette.get("text", "#F1EFE8"))
        muted_col = QtGui.QColor(self.palette.get("textSecondary", "#AEACA4"))
        page_col = QtGui.QColor(self.palette.get("page", "#1B1B19"))

        if self._pos > 0.5:
            p.setPen(QtCore.Qt.NoPen)
            p.setBrush(accent)
            p.drawRoundedRect(track_rect, th / 2.0, th / 2.0)
            knob_col = page_col
        else:
            p.setPen(QtGui.QPen(muted_col, 1.3))
            p.setBrush(QtCore.Qt.NoBrush)
            p.drawRoundedRect(track_rect, th / 2.0, th / 2.0)
            knob_col = text_col

        kr = 6.0
        kx = 1.0 + 4.0 + kr + self._pos * (tw - 8.0 - 2.0 * kr)
        ky = ty + th / 2.0
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(knob_col)
        p.drawEllipse(QtCore.QPointF(kx, ky), kr, kr)

        if self._show_label:
            p.setPen(text_col)
            p.setFont(QtGui.QFont("Segoe UI", 9.5))
            lbl = "On" if self._checked else "Off"
            p.drawText(QtCore.QRectF(tw + 11.0, 0.0, self.width() - tw - 11.0, self.height()),
                       QtCore.Qt.AlignVCenter | QtCore.Qt.AlignLeft, lbl)
        p.end()


class _ThemeDonutPreviewCard(QtWidgets.QWidget):
    """Live animated gradient backdrop + interactive Donut preview matching Dropora's ThemePage."""
    def __init__(self, palette=None, opacity_pct=95, parent=None):
        super(_ThemeDonutPreviewCard, self).__init__(parent)
        self.palette = palette or {}
        self.opacity_pct = int(opacity_pct)
        self._slices = ["PNG", "PDF", "WEBP", "GIF", "JPG 98%", "TIFF"]
        self._hover_idx = -1
        self._phase = 0.0
        self._pulse_ticks = 0
        self._anim_enabled = True
        self._reduce_anim = False
        self.setMouseTracking(True)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setMinimumSize(220, 210)
        self.setFixedHeight(214)

        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(33)  # smooth 30fps, zero CPU when hidden
        self._timer.timeout.connect(self._tick)

    def set_animations_enabled(self, enabled, reduce_anim=False):
        self._anim_enabled = bool(enabled)
        self._reduce_anim = bool(reduce_anim)
        self._sync_timer()
        self.update()

    def trigger_pulse(self):
        self._pulse_ticks = 26
        self._sync_timer()
        self.update()

    def _sync_timer(self):
        should_run = self.isVisible() and (not self._reduce_anim) and (self._anim_enabled or self._pulse_ticks > 0)
        if should_run:
            if not self._timer.isActive():
                self._timer.start()
        else:
            if self._timer.isActive():
                self._timer.stop()

    def showEvent(self, event):
        super(_ThemeDonutPreviewCard, self).showEvent(event)
        self._sync_timer()

    def hideEvent(self, event):
        if self._timer.isActive():
            self._timer.stop()
        super(_ThemeDonutPreviewCard, self).hideEvent(event)

    def _tick(self):
        self._phase = (self._phase + 0.032) % (len(self._slices) * 2.0)
        if self._pulse_ticks > 0:
            self._pulse_ticks -= 1
            if self._pulse_ticks == 0 and not self._anim_enabled:
                self._sync_timer()
        self.update()

    def update_state(self, pal, opacity_pct=95):
        self.palette = pal or {}
        self.opacity_pct = max(40, min(100, int(opacity_pct)))
        self.update()

    def _slice_at_pos(self, pos):
        cx, cy = self.width() / 2.0, self.height() / 2.0
        dx, dy = pos.x() - cx, pos.y() - cy
        dist = math.hypot(dx, dy)
        r_out = min(self.width(), self.height()) / 2.0 - 16.0
        r_in = r_out * 0.42
        if dist < r_in or dist > r_out + 6:
            return -1
        ang = (math.degrees(math.atan2(dy, dx)) + 90.0) % 360.0
        return int(ang // (360.0 / len(self._slices))) % len(self._slices)

    def mouseMoveEvent(self, event):
        idx = self._slice_at_pos(event.pos())
        if idx != self._hover_idx:
            self._hover_idx = idx
            self.update()
        super(_ThemeDonutPreviewCard, self).mouseMoveEvent(event)

    def leaveEvent(self, event):
        if self._hover_idx != -1:
            self._hover_idx = -1
            self.update()
        super(_ThemeDonutPreviewCard, self).leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.trigger_pulse()
        super(_ThemeDonutPreviewCard, self).mouseReleaseEvent(event)

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        p.setRenderHint(QtGui.QPainter.TextAntialiasing, True)

        accent = QtGui.QColor(self.palette.get("accent", "#7F77DD"))
        accent_s = QtGui.QColor(self.palette.get("accentStrong", "#6A60D4"))
        border = QtGui.QColor(self.palette.get("border", "#454542"))

        # Soft animated gradient rounded backdrop
        bg_rect = QtCore.QRectF(0, 0, self.width(), self.height())
        shift = math.sin(self._phase * 0.65) * 18.0 if (self._anim_enabled and not self._reduce_anim) else 0.0
        grad = QtGui.QLinearGradient(shift, 0, self.width() - shift, self.height())
        c1 = QtGui.QColor(accent)
        c1.setAlpha(185)
        c2 = QtGui.QColor(accent_s)
        c2.setAlpha(235)
        grad.setColorAt(0.0, c1.lighter(128))
        grad.setColorAt(0.55, c1)
        grad.setColorAt(1.0, c2.darker(125))
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(grad)
        p.drawRoundedRect(bg_rect, 16, 16)

        cx, cy = self.width() / 2.0, self.height() / 2.0
        r_out = min(self.width(), self.height()) / 2.0 - 18.0
        r_in = r_out * 0.42
        slices = self._slices
        n = len(slices)
        alpha_val = int(round(255 * self.opacity_pct / 100.0))
        gap, corner = (size * 0.67 for size in shape_of(look_of(self.palette), n))

        # Determine active highlighted slice (mouse hover overrides gentle auto-spotlight)
        if self._hover_idx >= 0:
            active_idx = self._hover_idx
            active_strength = 1.0
        elif self._anim_enabled and not self._reduce_anim:
            active_idx = int(self._phase * 0.5) % n
            frac = (self._phase * 0.5) - int(self._phase * 0.5)
            active_strength = math.sin(frac * math.pi)
        else:
            active_idx = -1
            active_strength = 0.0

        for i, lbl in enumerate(slices):
            is_hi = (i == active_idx and active_strength > 0.05)
            pop = 4.5 * active_strength if is_hi else 0.0
            mid_rad = math.radians((i + 0.5) * 360.0 / n - 90.0)
            ox = cx + pop * math.cos(mid_rad)
            oy = cy + pop * math.sin(mid_rad)

            path = capsule_path(n, i, r_in + 3.0, r_out, gap, corner).translated(ox, oy)
            fills = paint_capsule(p, path, self.palette, 0.72 * active_strength if is_hi else 0.0, alpha_val)

            dx, dy = capsule_center(n, i, r_in + 3.0, r_out)
            tx, ty = ox + dx, oy + dy
            p.setPen(ink(self.palette["text"], *fills))
            p.setFont(QtGui.QFont("Segoe UI", 8, QtGui.QFont.Bold))
            room = capsule_width(n, i, r_in + 3.0, r_out, -6.0, 12.0, gap, corner)
            font = p.font()
            while p.fontMetrics().horizontalAdvance(lbl) > room and font.pointSize() > 6:
                font.setPointSize(font.pointSize() - 1)
                p.setFont(font)
            p.drawText(QtCore.QRectF(tx - 40, ty - 10, 80, 20), Qt.AlignCenter,
                       p.fontMetrics().elidedText(lbl, Qt.ElideRight, room))

        # Center hub + animated progress ring arc
        p.setPen(QtGui.QPen(border, 1.2))
        hub = hub_color(self.palette)
        p.setBrush(QtGui.QColor(hub))
        p.drawEllipse(QtCore.QPointF(cx, cy), r_in - 2.5, r_in - 2.5)
        paint_rim(p, QtCore.QPointF(cx, cy), r_in - 4.0, r_out + 4.0, self.palette)
        text_c = QtGui.QColor(hub_text(self.palette))
        if look_of(self.palette).hub == "accent":
            accent = text_c

        if self._pulse_ticks > 0:
            prog = 1.0 - (self._pulse_ticks / 26.0)
            ring_pen = QtGui.QPen(QtGui.QColor("#2ECC71") if prog > 0.75 else accent.lighter(125), 2.6)
            ring_pen.setCapStyle(Qt.RoundCap)
            p.setPen(ring_pen)
            p.setBrush(Qt.NoBrush)
            hr = r_in - 4.5
            p.drawArc(QtCore.QRectF(cx - hr, cy - hr, hr * 2, hr * 2), 90 * 16, int(-360 * prog * 16))
        elif self._anim_enabled and not self._reduce_anim:
            ring_pen = QtGui.QPen(accent.lighter(120), 2.0)
            ring_pen.setCapStyle(Qt.RoundCap)
            p.setPen(ring_pen)
            p.setBrush(Qt.NoBrush)
            hr = r_in - 4.5
            start_a = int((90.0 - self._phase * 58.0) * 16)
            p.drawArc(QtCore.QRectF(cx - hr, cy - hr, hr * 2, hr * 2), start_a, -95 * 16)

        hub_txt = "✓ OK" if (self._pulse_ticks > 0 and self._pulse_ticks < 9) else (
            slices[self._hover_idx] if self._hover_idx >= 0 else "JPG × 3"
        )
        p.setPen(QtGui.QColor("#2ECC71") if hub_txt == "✓ OK" else text_c)
        p.setFont(QtGui.QFont("Segoe UI", 8.5, QtGui.QFont.Bold))
        p.drawText(QtCore.QRectF(cx - r_in, cy - 10, r_in * 2, 20), Qt.AlignCenter, hub_txt)
        p.end()


class _ProgressRingPreviewCard(QtWidgets.QWidget):
    """Clickable animated visual selector card for Arc vs Ticks progress ring (ThemePage)."""
    clicked = pyqtSignal(str)

    def __init__(self, style_key, label, palette=None, selected=False, parent=None):
        super(_ProgressRingPreviewCard, self).__init__(parent)
        self.style_key = style_key
        self.label = label
        self.palette = palette or {}
        self.selected = bool(selected)
        self._pct = 72
        self._anim_t = 0.0
        self._reduce_anim = False
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setMinimumSize(145, 138)
        self.setFixedHeight(140)
        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(45)
        self._timer.timeout.connect(self._tick)

    def set_reduce_anim(self, reduce_anim):
        self._reduce_anim = bool(reduce_anim)
        if self._reduce_anim:
            self._timer.stop()
            self._pct = 72
            self.update()
        elif self.isVisible():
            self._timer.start()

    def showEvent(self, event):
        super(_ProgressRingPreviewCard, self).showEvent(event)
        if not self._reduce_anim and not self._timer.isActive():
            self._timer.start()

    def hideEvent(self, event):
        if self._timer.isActive():
            self._timer.stop()
        super(_ProgressRingPreviewCard, self).hideEvent(event)

    def _tick(self):
        self._anim_t = (self._anim_t + 0.04) % (2.0 * math.pi)
        self._pct = int(round(58 + 30 * (0.5 + 0.5 * math.sin(self._anim_t))))
        self.update()

    def update_state(self, pal, selected):
        self.palette = pal or {}
        self.selected = bool(selected)
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit(self.style_key)
        super(_ProgressRingPreviewCard, self).mouseReleaseEvent(event)

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        p.setRenderHint(QtGui.QPainter.TextAntialiasing, True)

        accent = QtGui.QColor(self.palette.get("accent", "#7F77DD"))
        acc_soft = QtGui.QColor(self.palette.get("accentSoft", "#2D2A42"))
        surf_alt = QtGui.QColor(self.palette.get("surfaceAlt", "#31312E"))
        border = QtGui.QColor(self.palette.get("border", "#454542"))
        text_c = QtGui.QColor(self.palette.get("text", "#F1EFE8"))

        rect = QtCore.QRectF(1.5, 1.5, self.width() - 3.0, self.height() - 3.0)
        p.setPen(QtGui.QPen(accent if self.selected else border, 1.8 if self.selected else 1.0))
        p.setBrush(acc_soft if self.selected else surf_alt)
        p.drawRoundedRect(rect, 14, 14)

        cx, cy = self.width() / 2.0, 56.0
        r = 34.0
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(QtGui.QColor(self.palette.get("page", "#1B1B19")))
        p.drawEllipse(QtCore.QPointF(cx, cy), r + 4, r + 4)

        pct = self._pct
        if self.style_key == "ticks":
            total = 36
            lit = int(round(total * (pct / 100.0)))
            for ti in range(total):
                ang = math.radians(ti * (360.0 / total) - 90.0)
                p.setPen(QtGui.QPen(accent if ti < lit else border, 1.6, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(
                    QtCore.QPointF(cx + (r - 6) * math.cos(ang), cy + (r - 6) * math.sin(ang)),
                    QtCore.QPointF(cx + r * math.cos(ang), cy + r * math.sin(ang)),
                )
        else:
            p.setPen(QtGui.QPen(border, 4.5))
            p.setBrush(QtCore.Qt.NoBrush)
            p.drawEllipse(QtCore.QPointF(cx, cy), r - 2, r - 2)
            pen_a = QtGui.QPen(accent, 4.5)
            pen_a.setCapStyle(Qt.RoundCap)
            p.setPen(pen_a)
            ar = QtCore.QRectF(cx - (r - 2), cy - (r - 2), (r - 2) * 2, (r - 2) * 2)
            p.drawArc(ar, 90 * 16, int(-3.6 * pct * 16))

        p.setPen(text_c)
        p.setFont(QtGui.QFont("Segoe UI", 10, QtGui.QFont.Bold))
        p.drawText(QtCore.QRectF(cx - 28, cy - 11, 56, 22), Qt.AlignCenter, "{0}%".format(pct))

        p.setPen(accent if self.selected else text_c)
        p.setFont(QtGui.QFont("Segoe UI", 9.5, QtGui.QFont.Bold))
        p.drawText(QtCore.QRectF(0, self.height() - 32, self.width(), 22), Qt.AlignCenter, self.label)
        p.end()


class _DropZoneWidget(QtWidgets.QFrame):
    files_dropped = pyqtSignal(list)
    link_dropped = pyqtSignal()
    clicked = pyqtSignal()

    def __init__(self, palette, lang="id", parent=None):
        super(_DropZoneWidget, self).__init__(parent)
        self.palette = palette
        self.setObjectName("DropZone")
        self.setAcceptDrops(True)
        self.setMinimumHeight(136)
        self.setMaximumHeight(200)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.setAccessibleName(tr("home_drop_title", lang))

        lay = QtWidgets.QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(4)

        self.badge = QtWidgets.QLabel()
        self.badge.setFixedSize(48, 48)
        self.badge.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.badge, 0, Qt.AlignCenter)

        t = QtWidgets.QLabel(tr("home_drop_title", lang))
        t.setAlignment(Qt.AlignCenter)
        t.setObjectName("SectionTitle")
        lay.addWidget(t)
        for key in ("home_drop_sub", "home_paste"):
            s = QtWidgets.QLabel(tr(key, lang))
            s.setObjectName("MutedText")
            s.setWordWrap(True)
            s.ensurePolished()
            s.setMinimumWidth(min(430, s.fontMetrics().horizontalAdvance(s.text()) + 12))
            s.setMaximumWidth(520)
            s.setAlignment(Qt.AlignCenter)
            lay.addWidget(s, 0, Qt.AlignCenter)
        self.update_palette(palette)

    def set_short(self, short):
        """Without the badge, for a low window."""
        self.badge.setVisible(not short)
        self.setMinimumHeight(84 if short else 136)

    def update_palette(self, pal):
        self.palette = pal
        self.badge.setStyleSheet(
            "background-color: {accentSoft}; border-radius: 24px;".format(**pal)
        )
        self.badge.setPixmap(get_svg_pixmap("upload", pal.get("accentStrong", pal["accent"]), 24))

    def _set_drag_active(self, active):
        self.setProperty("dragActive", "true" if active else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit()
        super(_DropZoneWidget, self).mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self.clicked.emit()
        else:
            super(_DropZoneWidget, self).keyPressEvent(event)

    def dragEnterEvent(self, event):
        mime = event.mimeData()
        if mime.hasUrls() or mime.hasImage():
            self._set_drag_active(True)
            event.setDropAction(Qt.CopyAction)
            event.accept()

    def dragLeaveEvent(self, event):
        self._set_drag_active(False)

    def dropEvent(self, event):
        self._set_drag_active(False)
        self.take_mime(event.mimeData())
        event.setDropAction(Qt.CopyAction)
        event.accept()

    def take_mime(self, mime):
        """Accept local files, or picture data dragged/copied from a browser."""
        paths = [u.toLocalFile() for u in mime.urls() if u.isLocalFile() and os.path.exists(u.toLocalFile())]
        if not paths and mime.hasImage():
            saved = self._save_image(mime.imageData())
            paths = [saved] if saved else []
        if paths:
            self.files_dropped.emit(paths)
            return True
        if mime.hasUrls():
            self.link_dropped.emit()
        return False

    @staticmethod
    def _save_image(data):
        image = data if isinstance(data, QtGui.QImage) else QtGui.QImage(data)
        if image.isNull():
            return ""
        base = QtCore.QStandardPaths.writableLocation(QtCore.QStandardPaths.PicturesLocation)
        folder = os.path.join(base or os.path.expanduser("~"), "Dropora")
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError:
            return ""
        stem = QtCore.QDateTime.currentDateTime().toString("'Gambar'_yyyy-MM-dd_HH-mm-ss")
        path = get_unique_output_path(folder, stem, ".png")
        return path if image.save(path, "PNG") else ""


WATCH_ACTIONS = ("img_png", "img_jpg", "img_pdf", "pdf_to_png", "office_pdf", "media_mp4", "media_mp3")


class MainDashboardWindow(QtWidgets.QMainWindow):
    files_submitted = pyqtSignal(list)
    settings_saved = pyqtSignal(dict)
    browse_requested = pyqtSignal()
    history_cleared = pyqtSignal()
    preset_requested = pyqtSignal(list, str)
    quick_action_requested = pyqtSignal(str, list)   # action id, files ([] = ask)
    cancel_job_requested = pyqtSignal()
    move_job_requested = pyqtSignal(int, int)
    remove_job_requested = pyqtSignal(int)
    clear_jobs_requested = pyqtSignal()

    def __init__(self, cfg, history, palette, parent=None):
        super(MainDashboardWindow, self).__init__(parent)
        self.cfg = dict(cfg)
        self.history = list(history)
        self.palette = palette
        self._lang = str(self.cfg.get("language", "id") or "id")
        self._nav_collapsed = False
        self._search_query = ""
        self._engine_cards = []
        self._theme_cards = {}
        self._mode_cards = {}
        self._accent_swatches = {}
        self._pastel_btns = {}
        self._ring_cards = {}
        self._toggle_switches = []
        self._lib_btns = []
        self._custom_accent = str(self.cfg.get("custom_accent", "") or "")
        self._progress_ring_style = str(self.cfg.get("progress_ring_style", "arc") or "arc")
        self._ui_scale = int(self.cfg.get("ui_scale", 100))
        self._nav_anim_group = None
        self._page_fade_anim = None
        self._syncing_widgets = False
        self._action_tiles = []
        self._tab_pages = []
        self._tinted_icons = []
        self._layout_cards = {}
        self._layout_choice = "auto"
        self._engine_rows = []
        self._engine_button_rows = []
        self._preview_todo = []
        self._preview_timer = QtCore.QTimer(self)
        self._preview_timer.timeout.connect(self._draw_next_previews)
        self._last_autostart = None
        self._thumb_labels = {}
        self._thumbs = ThumbnailLoader(parent=self)
        self._thumbs.ready.connect(self._on_thumb_ready)

        self.setWindowTitle("Dropora")
        icon_p = get_resource_path(os.path.join("assets", "filee.ico"))
        if os.path.exists(icon_p):
            self.setWindowIcon(QIcon(icon_p))
        self.resize(1040, 720)
        self.setMinimumSize(800, 560)

        central = self._ambient = AmbientWidget()
        frame_lay = QtWidgets.QVBoxLayout(central)
        frame_lay.setContentsMargins(0, 0, 0, 0)
        frame_lay.setSpacing(0)
        root_lay = QtWidgets.QHBoxLayout()
        root_lay.setSpacing(0)

        # --- LEFT COLLAPSIBLE FLUENT NAVIGATION RAIL (MainWindow.axaml) ---
        self.sidebar = QtWidgets.QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setMinimumWidth(230)
        self.sidebar.setMaximumWidth(230)
        self._sidebar_lay = QtWidgets.QVBoxLayout(self.sidebar)
        slay = self._sidebar_lay
        slay.setContentsMargins(14, 18, 14, 14)
        slay.setSpacing(4)

        brand_row = QtWidgets.QHBoxLayout()
        brand_row.setSpacing(10)
        logo_lbl = QtWidgets.QLabel()
        png_p = get_resource_path(os.path.join("assets", "filee.png"))
        if os.path.exists(png_p):
            logo_lbl.setPixmap(QPixmap(png_p).scaled(32, 32, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        brand_row.addWidget(logo_lbl)

        self.title_box = QtWidgets.QWidget()
        title_col = QtWidgets.QVBoxLayout(self.title_box)
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(0)
        lbl_app = QtWidgets.QLabel("Dropora")
        lbl_app.setFont(QFont("Segoe UI", 13, QFont.Bold))
        lbl_ver = QtWidgets.QLabel(tr("tagline", self._lang))
        lbl_ver.setObjectName("MutedText")
        title_col.addWidget(lbl_app)
        title_col.addWidget(lbl_ver)
        brand_row.addWidget(self.title_box)
        brand_row.addStretch()
        slay.addLayout(brand_row)
        slay.addSpacing(14)

        self._nav_btns = []
        self._nav_captions = []
        self._nav_items = [
            (tr("nav_home", self._lang), 0, "home"),
            (tr("nav_queue", self._lang), 8, "queue"),
            (tr("nav_watch", self._lang), 4, "folder"),
            (tr("nav_toolbar", self._lang), 3, "donut"),
            (tr("nav_triggers", self._lang), 2, "keyboard"),
            (tr("nav_theme", self._lang), 5, "palette"),
            (tr("nav_general", self._lang), 1, "settings"),
            (tr("nav_engines", self._lang), 6, "cpu"),
            (tr("nav_about", self._lang), 7, "info"),
        ]
        for label, idx, icon_name in self._nav_items:
            b = QtWidgets.QPushButton("  " + label)
            b.setObjectName("NavBtn")
            b.setToolTip(label)
            b.setAutoDefault(False)
            b.setDefault(False)
            b.setFocusPolicy(Qt.TabFocus)
            b.setAccessibleName(label)
            b.setIconSize(QtCore.QSize(17, 17))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _chk=False, i=idx: self._switch_page(i))
            if idx in (0, 3, 1):
                caption = QtWidgets.QLabel(tr({0: "nav_g_work", 3: "nav_g_menu", 1: "nav_g_app"}[idx], self._lang))
                caption.setObjectName("NavCaption")
                caption.setAccessibleName(caption.text())
                slay.addWidget(caption)
                self._nav_captions.append(caption)
            slay.addWidget(b)
            self._nav_btns.append(b)

        slay.addStretch()

        self.btn_nav_toggle = QtWidgets.QPushButton("")
        self.btn_nav_toggle.setObjectName("NavBtn")
        self.btn_nav_toggle.setToolTip(tr("collapse_tip", self._lang))
        self.btn_nav_toggle.setAccessibleName(tr("collapse_tip", self._lang))
        self.btn_nav_toggle.setFixedSize(36, 36)
        self.btn_nav_toggle.setAutoDefault(False)
        self.btn_nav_toggle.setFocusPolicy(Qt.TabFocus)
        self.btn_nav_toggle.setIconSize(QtCore.QSize(18, 18))
        self.btn_nav_toggle.setCursor(Qt.PointingHandCursor)
        self.btn_nav_toggle.clicked.connect(self._toggle_nav)
        slay.addWidget(self.btn_nav_toggle, 0, Qt.AlignLeft)

        self.btn_nav_update = QtWidgets.QPushButton()
        self.btn_nav_update.setObjectName("PrimaryBtn")
        self.btn_nav_update.setCursor(Qt.PointingHandCursor)
        self.btn_nav_update.clicked.connect(lambda: self.updates.show_card())
        self.btn_nav_update.hide()
        slay.addWidget(self.btn_nav_update)
        self._nav_footer = QtWidgets.QWidget()
        foot = QtWidgets.QHBoxLayout(self._nav_footer)
        foot.setContentsMargins(4, 0, 0, 0)
        foot.setSpacing(8)
        version = QtWidgets.QLabel(tr("nav_version", self._lang).format(APP_VERSION))
        version.setObjectName("MutedText")
        foot.addWidget(version)
        foot.addStretch()
        self.btn_github = QtWidgets.QPushButton(" " + tr("nav_github", self._lang))
        self.btn_github.setProperty("compact", True)
        self.btn_github.setCursor(Qt.PointingHandCursor)
        self.btn_github.setToolTip("https://github.com/" + GITHUB_REPOSITORY)
        self.btn_github.clicked.connect(
            lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl("https://github.com/" + GITHUB_REPOSITORY)))
        foot.addWidget(self.btn_github)
        slay.addWidget(self._nav_footer)
        self._nav_pill = NavPill(self.sidebar)

        root_lay.addWidget(self.sidebar)

        # --- RIGHT CONTENT AREA ---
        right_wrap = QtWidgets.QWidget()
        rlay = QtWidgets.QVBoxLayout(right_wrap)
        rlay.setContentsMargins(28, 22, 28, 22)
        rlay.setSpacing(12)

        # Explicit non-blocking warning banner when portable.flag is present but folder is read-only
        storage_st = get_storage_status()
        if storage_st.get("warning"):
            warn_banner = QtWidgets.QFrame()
            warn_banner.setObjectName("StorageWarnBanner")
            warn_banner.setStyleSheet(
                "QFrame#StorageWarnBanner {{ background-color: {surface}; "
                "border: 1.5px solid {danger}; border-radius: 10px; }}".format(**self.palette)
            )
            wbl = QtWidgets.QHBoxLayout(warn_banner)
            wbl.setContentsMargins(14, 10, 14, 10)
            wbl.setSpacing(10)
            w_title = QtWidgets.QLabel(
                "<b>{0}:</b> {1}".format(self._t("storage_warn_title"), storage_st["warning"])
            )
            w_title.setWordWrap(True)
            wbl.addWidget(w_title, 1)
            rlay.addWidget(warn_banner)

        self.stack = QtWidgets.QStackedWidget()
        rlay.addWidget(self.stack, 1)
        root_lay.addWidget(right_wrap, 1)
        self._page_margins = rlay
        self.nav_top = TopBar(self._nav_items, self.palette)
        self.nav_dock = DockBar(self._nav_items, self.palette)
        for bar in (self.nav_top, self.nav_dock):
            bar.chosen.connect(self._switch_page)
            bar.update_button.setCursor(Qt.PointingHandCursor)
            bar.update_button.clicked.connect(lambda: self.updates.show_card())
        frame_lay.addWidget(self.nav_top)
        frame_lay.addLayout(root_lay, 1)
        frame_lay.addWidget(self.nav_dock)
        self.setCentralWidget(central)
        # Start without a focused control, so no focus ring shows before Tab is used.
        central.setFocusPolicy(Qt.ClickFocus)
        central.setFocus()

        # Hidden backward-compatible table kept synced for tests/audits
        self.tbl_eng = QtWidgets.QTableWidget(0, 3)
        self.tbl_eng.setVisible(False)

        self._page_overlay = TransitionOverlay(central, central.paint_backdrop)
        self._theme_overlay = TransitionOverlay(central)
        self._build_home_tab()       # 0
        self._build_general_page()   # 1
        self._build_triggers_page()  # 2
        self._build_toolbar_page()   # 3
        self._build_watch_tab()      # 4
        self._build_theme_page()     # 5
        self._build_engines_tab()    # 6
        self._build_about_page()     # 7
        self._build_queue_page()     # 8
        self.stack.installEventFilter(self)

        # Subtle floating micro-notification pill when settings are saved/changed
        self._saved_pill = QtWidgets.QFrame(self)
        self._saved_pill.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        sp_lay = QtWidgets.QHBoxLayout(self._saved_pill)
        sp_lay.setContentsMargins(12, 7, 14, 7)
        sp_lay.setSpacing(7)
        self._saved_pill_ic = QtWidgets.QLabel()
        self._saved_pill_ic.setFixedSize(16, 16)
        self._saved_pill_lbl = QtWidgets.QLabel(self._t("saved_pill"))
        self._saved_pill_lbl.setFont(QFont("Segoe UI", 8.8, QFont.Bold))
        sp_lay.addWidget(self._saved_pill_ic)
        sp_lay.addWidget(self._saved_pill_lbl)
        self._saved_pill.hide()
        self._saved_pill_timer = QtCore.QTimer(self)
        self._saved_pill_timer.setSingleShot(True)
        self._saved_pill_timer.timeout.connect(self._saved_pill.hide)

        # Debounce timers for theme sliders so dragging never flickers or stutters
        self._softness_timer = QtCore.QTimer(self)
        self._softness_timer.setSingleShot(True)
        self._softness_timer.setInterval(120)
        self._softness_timer.timeout.connect(lambda: self._save_settings(silent=True))

        self._opacity_timer = QtCore.QTimer(self)
        self._opacity_timer.setSingleShot(True)
        self._opacity_timer.setInterval(120)
        self._opacity_timer.timeout.connect(lambda: self._save_settings(silent=True))

        self._hold_timer = QtCore.QTimer(self)
        self._hold_timer.setSingleShot(True)
        self._hold_timer.setInterval(120)
        self._hold_timer.timeout.connect(lambda: self._save_settings(silent=True))

        self._updates = None
        self._engines_loaded = False
        self._engine_bar = self._engine_label = None
        self._engine_bar = self._engine_label = None
        engine_setup.manager().changed.connect(self.refresh_engines)
        engine_setup.manager().progressed.connect(self._show_engine_progress)
        self._initializing = True
        self._update_shortcut_pill()
        self._switch_page(0)
        self.apply_palette(palette)
        self.refresh_engines()
        self._engines_loaded = True
        if bool(self.cfg.get("nav_collapsed", False)):
            self._apply_nav_collapsed_state(True, animate=False)
        self._apply_layout(self.cfg.get("layout", "auto"))
        self._initializing = False

    def _style_saved_pill(self):
        if not hasattr(self, "_saved_pill"):
            return
        pal = self.palette
        surf = pal.get("surface", "#262624")
        bd = pal.get("accent", "#7F77DD")
        fg = pal.get("text", "#F1EFE8")
        ok_col = pal.get("success", "#2ECC71")
        self._saved_pill.setStyleSheet(
            "QFrame {{ background-color: {surf}; border: 1.2px solid {bd}; border-radius: 16px; }}".format(
                surf=surf, bd=bd
            )
        )
        self._saved_pill_ic.setPixmap(get_svg_pixmap("check", ok_col, 14))
        self._saved_pill_ic.setStyleSheet("background: transparent; border: none;")
        self._saved_pill_lbl.setStyleSheet("background: transparent; border: none; color: {0};".format(fg))

    def _position_saved_pill(self):
        if not hasattr(self, "_saved_pill") or not self._saved_pill.isVisible():
            return
        self._saved_pill.adjustSize()
        x = self.width() - self._saved_pill.width() - 24
        y = self.height() - self._saved_pill.height() - 18
        self._saved_pill.move(max(12, x), max(12, y))
        self._saved_pill.raise_()

    def _show_saved_pill(self, text=None):
        if getattr(self, "_initializing", False) or not self.isVisible():
            return
        if not hasattr(self, "_saved_pill"):
            return
        self._saved_pill_lbl.setText(text or self._t("saved_pill"))
        self._style_saved_pill()
        self._saved_pill.show()
        self._position_saved_pill()
        self._saved_pill_timer.start(1500)

    def resizeEvent(self, event):
        super(MainDashboardWindow, self).resizeEvent(event)
        self._position_saved_pill()

    def eventFilter(self, watched, event):
        # The stack's own resize carries its final width; the window's comes too early.
        if watched is self.stack and event.type() == QtCore.QEvent.Resize:
            self._reflow_theme_page()
            short = self.stack.height() < 480
            self.drop_zone.set_short(short)
            for tile in self._action_tiles:
                tile.set_short(short)
            wide = self.stack.width() >= 680
            for row in self._engine_rows:
                row.setDirection(self._engine_direction())
            for row in self._engine_button_rows:
                row.setDirection(self._engine_direction())
            self._layout_row.setDirection(QtWidgets.QBoxLayout.LeftToRight if self.stack.width() >= 700
                                          else QtWidgets.QBoxLayout.TopToBottom)
            # The trigger page's two cards need about 850 px combined.
            self._trigger_columns.setDirection(
                QtWidgets.QBoxLayout.LeftToRight if self.stack.width() >= 900
                else QtWidgets.QBoxLayout.TopToBottom)
            for columns in (self._donut_look_columns, self._accent_columns):
                columns.setDirection(QtWidgets.QBoxLayout.LeftToRight if wide else QtWidgets.QBoxLayout.TopToBottom)
            self._layout_tiles(6 if self.stack.width() >= 1200 else 3)
        return super(MainDashboardWindow, self).eventFilter(watched, event)

    def _apply_nav_collapsed_state(self, collapsed, animate=True):
        self._nav_collapsed = bool(collapsed)
        target_w = 64 if self._nav_collapsed else 230
        if self._nav_collapsed:
            self._sidebar_lay.setContentsMargins(8, 18, 8, 14)
        else:
            self._sidebar_lay.setContentsMargins(14, 18, 14, 14)
        self.title_box.setVisible(not self._nav_collapsed)
        for caption in self._nav_captions:
            caption.setText("" if self._nav_collapsed else caption.accessibleName())
        self._nav_footer.setVisible(not self._nav_collapsed)
        self.btn_nav_update.setVisible(not self._nav_collapsed and self._updates is not None
                                       and self._updates.release is not None)
        for btn, (label, _idx, _ic) in zip(self._nav_btns, self._nav_items):
            btn.setText("" if self._nav_collapsed else ("  " + label))
            btn.setProperty("collapsed", "true" if self._nav_collapsed else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.btn_nav_toggle.setProperty("collapsed", "true")
        self.btn_nav_toggle.style().unpolish(self.btn_nav_toggle)
        self.btn_nav_toggle.style().polish(self.btn_nav_toggle)

        if self._nav_anim_group is not None:
            try:
                self._nav_anim_group.stop()
            except Exception:
                pass
            self._nav_anim_group = None

        if not animate or self.cfg.get("reduce_animations", False):
            self.sidebar.setMinimumWidth(target_w)
            self.sidebar.setMaximumWidth(target_w)
            return

        cur_w = self.sidebar.width()
        grp = QtCore.QParallelAnimationGroup(self)
        for prop in (b"minimumWidth", b"maximumWidth"):
            anim = QtCore.QPropertyAnimation(self.sidebar, prop, grp)
            anim.setDuration(200)
            anim.setStartValue(cur_w)
            anim.setEndValue(target_w)
            anim.setEasingCurve(QtCore.QEasingCurve.OutCubic)
            grp.addAnimation(anim)
        self._nav_anim_group = grp
        grp.start()

    def _apply_layout(self, name):
        """Move the main menu: sidebar, dock or top bar. "auto" is what suits the theme."""
        self._layout_choice = name if name in LAYOUTS else "auto"
        name = self._layout_choice if self._layout_choice in LAYOUTS else layout_of(self.palette)
        self.chk_layout_auto.blockSignals(True)
        self.chk_layout_auto.setChecked(self._layout_choice == "auto")
        self.chk_layout_auto.blockSignals(False)
        self.chk_layout_auto.update()
        self.sidebar.setVisible(name == "side")
        self.nav_top.setVisible(name == "top")
        self.nav_dock.setVisible(name == "dock")
        self._page_margins.setContentsMargins(28, 22, 28, 4 if name == "dock" else 22)
        for key, card in self._layout_cards.items():
            card.setProperty("selected", "true" if key == name else "false")
            card.style().unpolish(card)
            card.style().polish(card)
        if name == "side":
            for button, (_label, page, _icon) in zip(self._nav_btns, self._nav_items):
                if page == self.stack.currentIndex():
                    QtCore.QTimer.singleShot(0, lambda b=button: self._nav_pill.move_to(b, False))

    def _select_layout(self, name):
        self._apply_layout(name)
        self._save_settings(silent=True)

    def _toggle_nav(self):
        self._apply_nav_collapsed_state(not self._nav_collapsed, animate=True)
        self.cfg["nav_collapsed"] = self._nav_collapsed
        self._save_settings(silent=True)

    def _motion_allowed(self):
        return not (self.cfg.get("reduce_animations", False) or self.cfg.get("performance_mode", False))

    def _switch_page(self, idx):
        animate = self.isVisible() and self._motion_allowed() and idx != self.stack.currentIndex()
        if animate:
            self._page_overlay.hide()
            old = self.stack.grab()
        self.stack.setCurrentIndex(idx)
        if animate:
            self._page_overlay.play(
                old, self.stack.grab(), QtCore.QRect(self.stack.mapTo(self._ambient, QtCore.QPoint(0, 0)), self.stack.size()),
                self.palette["motion"]["transition"])
        for btn, (_label, page, icon_name) in zip(self._nav_btns, self._nav_items):
            active = page == idx
            btn.setProperty("active", "true" if active else "false")
            btn.setIcon(get_svg_icon(icon_name, self._nav_icon_color(active), 17))
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            if active:
                self._nav_pill.move_to(btn, self._motion_allowed())
        for bar in (self.nav_top, self.nav_dock):
            bar.set_current(idx)
        if idx == 5 and self._preview_todo:
            self._preview_timer.start(0)
        if idx == 3 and getattr(self, "_toolbar_dirty", False):
            self._toolbar_dirty = False
            if hasattr(self, "_refresh_toolbar_page"):
                self._refresh_toolbar_page()
        if idx == 6 and not getattr(self, "_engines_loaded", False):
            self.refresh_engines()
            self._engines_loaded = True
        self._position_saved_pill()

    def _nav_icon_color(self, active):
        return readable_color(self.palette["accentStrong"], self.palette["accentSoft"]) if active else self.palette["text"]

    def _update_shortcut_pill(self):
        pass

    def _t(self, key):
        return tr(key, self._lang)

    def apply_palette(self, pal):
        self.palette = pal
        qss = build_app_stylesheet(
            pal,
            radius=int(self.cfg.get("corner_radius", 14)),
            scale_pct=int(self.cfg.get("ui_scale", 100)),
        )
        crossfade = self.isVisible() and self._motion_allowed()
        before = self._ambient.grab() if crossfade else None
        radius = int(self.cfg.get("corner_radius", 14))
        self._ambient.set_theme(pal, self._motion_allowed() and self.cfg.get("ambient_motion", True))
        self._nav_pill.set_look(pal, max(0, min(14, radius - 5)))
        for tile in self._action_tiles:
            tile.set_look(pal, max(0, min(14, radius - 2)), self._motion_allowed())
        self.setUpdatesEnabled(False)
        try:
            app = QtWidgets.QApplication.instance()
            if app is not None:
                app.setStyleSheet(qss)
            else:
                self.setStyleSheet(qss)
            cur = self.stack.currentIndex()
            for btn, (_label, page, icon_name) in zip(self._nav_btns, self._nav_items):
                btn.setIcon(get_svg_icon(icon_name, self._nav_icon_color(page == cur), 17))
            self.btn_nav_toggle.setIcon(get_svg_icon("sidebar", pal.get("textSecondary", "#AEACA4"), 18))
            self.btn_github.setIcon(get_svg_icon("github", pal["text"], 14))
            self.btn_nav_update.setIcon(get_svg_icon("download", pal["onAccent"], 15))
            self.drop_zone.update_palette(pal)
            self.queue_page.update_palette(pal)
            self._refresh_watch_list()
            self.ed_hotkey.update_palette(pal)
            if hasattr(self, "ed_drag_hotkey"):
                self.ed_drag_hotkey.update_palette(pal)
            for bar in (self.nav_top, self.nav_dock):
                bar.set_look(pal, self._motion_allowed())
            self._apply_layout(self._layout_choice)
            for name, card in self._layout_cards.items():
                card.setIcon(QIcon(layout_preview(name, pal, ratio=max(1.0, self.devicePixelRatioF()))))
            for label, icon, size in self._tinted_icons:
                label.setPixmap(get_svg_pixmap(icon, pal["accentStrong"], size))
            self.donut_page.update_palette(pal)
            self.btn_recheck_eng.setIcon(get_svg_icon("refresh", pal.get("text", "#F1EFE8"), 14))
            self.about_page.update_palette(pal)
            for page in self._tab_pages:
                page.update_palette(pal)
            self._engines_loaded = False  # its cards hold theme colors; rebuilt when the page opens
            for sw in self._toggle_switches:
                sw.update_palette(pal)
            for btn, ic_name in self._lib_btns:
                btn.setIcon(get_svg_icon(ic_name, pal.get("text", "#F1EFE8"), 15))
            self._style_saved_pill()
            self._refresh_theme_cards()
            self._refresh_trigger_pills()
            if cur == 3 and hasattr(self, "_refresh_toolbar_page"):
                self._toolbar_dirty = False
                self._refresh_toolbar_page()
            else:
                self._toolbar_dirty = True
            if cur == 0:
                self.refresh_history()
        finally:
            self.setUpdatesEnabled(True)
            self.update()
        if crossfade:
            self._theme_overlay.play(before, self._ambient.grab(), self._ambient.rect(), pal["motion"]["transition"], 280)

    def _make_page_header(self, title_str, subtitle_str=""):
        box = QtWidgets.QVBoxLayout()
        box.setSpacing(3)
        t = QtWidgets.QLabel(title_str)
        t.setObjectName("PageTitle")
        box.addWidget(t)
        if subtitle_str:
            s = QtWidgets.QLabel(subtitle_str)
            s.setObjectName("MutedText")
            s.setWordWrap(True)
            box.addWidget(s)
        return box

    def _make_setting_card(self, title, subtitle, right_widget):
        card = QtWidgets.QFrame()
        card.setObjectName("Card")
        row = QtWidgets.QHBoxLayout(card)
        row.setContentsMargins(18, 14, 18, 14)
        row.setSpacing(14)
        col = QtWidgets.QVBoxLayout()
        col.setSpacing(3)
        t_lbl = QtWidgets.QLabel(title)
        t_lbl.setFont(QFont("Segoe UI", 10, QFont.Bold))
        s_lbl = QtWidgets.QLabel(subtitle)
        s_lbl.setObjectName("MutedText")
        s_lbl.setWordWrap(True)
        col.addWidget(t_lbl)
        col.addWidget(s_lbl)
        row.addLayout(col, 1)
        if right_widget is not None:
            row.addWidget(right_widget, 0, Qt.AlignVCenter)
        return card

    def _setting_row(self, title, desc, control):
        """Text on the left, control on the right: the one layout for every setting."""
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(16)
        text = QtWidgets.QVBoxLayout()
        text.setSpacing(2)
        t_lbl = QtWidgets.QLabel(title)
        t_lbl.setObjectName("FieldTitle")
        t_lbl.setWordWrap(True)
        text.addWidget(t_lbl)
        if desc:
            d_lbl = QtWidgets.QLabel(desc)
            d_lbl.setObjectName("MutedText")
            d_lbl.setWordWrap(True)
            text.addWidget(d_lbl)
        row.addLayout(text, 1)
        row.addWidget(control, 0, Qt.AlignVCenter)
        return row

    def _make_toggle_block(self, title, checked, desc="", on_toggle=None):
        sw = ToggleSwitch(checked, self.palette, show_label=False)
        sw.setAccessibleName(title)
        self._toggle_switches.append(sw)
        if on_toggle is not None:
            sw.toggled.connect(on_toggle)
        return self._setting_row(title, desc, sw), sw

    def _make_field_block(self, label_text, widget):
        widget.setAccessibleName(label_text)
        return self._setting_row(label_text, "", widget)

    def _scroll_section(self, items):
        """Cards (or layouts) below each other, scrolling only when they do not fit."""
        scroll = _SmoothScrollArea(self)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QtWidgets.QWidget()
        column = QtWidgets.QVBoxLayout(body)
        column.setContentsMargins(0, 2, 8, 10)
        column.setSpacing(14)
        for item in items:
            (column.addWidget if isinstance(item, QtWidgets.QWidget) else column.addLayout)(item)
        column.addStretch()
        scroll.setWidget(body)
        return scroll

    def _add_tabbed_page(self, header, sections):
        page = SectionTabs(header, [
            (self._t(key), icon, content if isinstance(content, QtWidgets.QWidget) else self._scroll_section(content))
            for key, icon, content in sections], self.palette)
        self._tab_pages.append(page)
        self.stack.addWidget(page)
        return page

    def _card(self, title=""):
        card = QtWidgets.QFrame()
        card.setObjectName("Card")
        box = QtWidgets.QVBoxLayout(card)
        box.setContentsMargins(18, 16, 18, 16)
        box.setSpacing(12)
        if title:
            head = QtWidgets.QLabel(title)
            head.setObjectName("SectionTitle")
            box.addWidget(head)
        return card, box

    @staticmethod
    def _divider():
        line = QtWidgets.QFrame()
        line.setObjectName("Divider")
        return line

    # ------------------------------------------------------------------
    # PAGE 0: BERANDA (HomePage.axaml)
    # ------------------------------------------------------------------
    def _build_home_tab(self):
        tab = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(tab)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        lay.addLayout(self._make_page_header(self._t("nav_home"), self._t("hd_home")))

        self.drop_zone = _DropZoneWidget(self.palette, lang=self._lang)
        self.drop_zone.files_dropped.connect(self.files_submitted.emit)
        self.drop_zone.link_dropped.connect(self._on_link_dropped)
        self.drop_zone.clicked.connect(self.browse_requested.emit)
        paste = QtWidgets.QShortcut(QtGui.QKeySequence.Paste, tab)
        paste.setContext(Qt.WidgetWithChildrenShortcut)
        paste.activated.connect(self._paste_files)
        lay.addWidget(self.drop_zone, 1)

        self._tile_grid = QtWidgets.QGridLayout()
        self._tile_grid.setSpacing(10)
        self._action_tiles = []
        for key, action, icon in (("qa_crop", "tool_crop", "crop"), ("qa_compress", "img_compress_custom", "compress"),
                                  ("qa_merge", "pdf_merge_order", "merge"), ("qa_hide", "tool_hide", "hide"),
                                  ("qa_edit", "tool_image_edit", "tune"), ("qa_qr", "filee_connect", "qr")):
            tile = ActionTile(icon, self._t(key), self.palette, note=self._t(key + "_sub"))
            tile.clicked.connect(lambda _c=False, a=action: self.quick_action_requested.emit(a, []))
            tile.files_dropped.connect(lambda files, a=action: self.quick_action_requested.emit(a, files))
            self._action_tiles.append(tile)
        self._tile_columns = 0
        self._layout_tiles(3)
        lay.addLayout(self._tile_grid)

        bar = QtWidgets.QHBoxLayout()
        bar.setSpacing(10)
        lbl_hist = QtWidgets.QLabel(self._t("home_recent"))
        lbl_hist.setObjectName("SectionTitle")
        self.ed_hist_search = QtWidgets.QLineEdit()
        self.ed_hist_search.setPlaceholderText(self._t("home_search"))
        self.ed_hist_search.setAccessibleName(self._t("home_search"))
        self.ed_hist_search.setClearButtonEnabled(True)
        self.ed_hist_search.setMinimumWidth(90)
        self.ed_hist_search.setMaximumWidth(280)
        self.ed_hist_search.textChanged.connect(self._on_history_search)
        self.btn_clear_history = QtWidgets.QPushButton(self._t("home_clear"))
        self.btn_clear_history.setObjectName("GhostDangerBtn")
        self.btn_clear_history.clicked.connect(self._clear_history)
        bar.addWidget(lbl_hist)
        bar.addStretch(1)
        bar.addWidget(self.ed_hist_search, 2)
        bar.addWidget(self.btn_clear_history)
        lay.addLayout(bar)

        self.hist_scroll = _SmoothScrollArea(self)
        self.hist_scroll.setWidgetResizable(True)
        self.hist_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.hist_scroll.setMinimumHeight(90)
        self.hist_container = QtWidgets.QWidget()
        self.hist_list_lay = QtWidgets.QVBoxLayout(self.hist_container)
        self.hist_list_lay.setContentsMargins(0, 2, 6, 4)
        self.hist_list_lay.setSpacing(8)
        self.hist_scroll.setWidget(self.hist_container)
        lay.addWidget(self.hist_scroll, 1)

        self.stack.addWidget(tab)
        self.refresh_history()

    def _layout_tiles(self, columns):
        if columns == self._tile_columns:
            return
        self._tile_columns = columns
        while self._tile_grid.count():
            self._tile_grid.takeAt(0)
        for index, tile in enumerate(self._action_tiles):
            self._tile_grid.addWidget(tile, index // columns, index % columns)

    def _on_link_dropped(self):
        QtWidgets.QMessageBox.information(self, "Dropora", self._t("home_drop_link"))

    def _paste_files(self):
        self.drop_zone.take_mime(QtWidgets.QApplication.clipboard().mimeData())

    def _on_history_search(self, txt):
        self._search_query = (txt or "").strip().lower()
        self.refresh_history()

    def add_history_entry(self, entry):
        self.history.insert(0, entry)
        self.history = self.history[:80]
        self.refresh_history()

    def refresh_history(self, history=None):
        if history is not None:
            self.history = list(history)
        while self.hist_list_lay.count():
            it = self.hist_list_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()  # deleteLater alone would leave the old row visible for a moment.
                w.deleteLater()

        if hasattr(self, "lbl_hist_count"):
            self.lbl_hist_count.setText(self._t("gen_hist_count").format(len(self.history)))
        self.ed_hist_search.setVisible(bool(self.history))
        self.btn_clear_history.setVisible(bool(self.history))
        q = self._search_query
        items = [
            h for h in self.history
            if not q or q in (h.get("action", "") + " " + h.get("output", "")).lower()
        ]
        if not items:
            empty = QtWidgets.QLabel(
                self._t("home_empty") if not self.history else self._t("home_no_match")
            )
            empty.setObjectName("MutedText")
            empty.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            empty.setContentsMargins(2, 6, 0, 12)
            self.hist_list_lay.addWidget(empty)
            self.hist_list_lay.addStretch()
            return

        self._thumb_labels = {}
        for h in items[:30]:
            out_path = h.get("output", "")
            exists = bool(out_path) and os.path.exists(out_path)
            ext = os.path.splitext(out_path)[1].lstrip(".").upper()[:5] or "OK"
            card = QtWidgets.QFrame()
            card.setObjectName("Card")
            row = QtWidgets.QHBoxLayout(card)
            row.setContentsMargins(12, 9, 12, 9)
            row.setSpacing(12)

            badge = QtWidgets.QLabel(ext)
            badge.setFixedSize(44, 44)
            badge.setAlignment(Qt.AlignCenter)
            badge.setStyleSheet(
                "background-color: {accentSoft}; color: {accentText}; "
                "border-radius: 9px; font-weight: bold; font-size: 8pt;".format(
                    accentSoft=self.palette["accentSoft"],
                    accentText=readable_color(self.palette["accentStrong"], self.palette["accentSoft"]))
            )
            row.addWidget(badge)
            if exists:
                thumb = self._thumbs.request(out_path)
                if thumb is not None:
                    self._set_thumb(badge, thumb)
                else:
                    self._thumb_labels.setdefault(out_path, []).append(badge)

            info = QtWidgets.QVBoxLayout()
            info.setSpacing(2)
            lbl_name = ElidedLabel(os.path.basename(out_path) or out_path)
            lbl_name.setFont(QFont("Segoe UI", 9.5, QFont.Bold))
            lbl_name.setToolTip(out_path)
            when = " ".join(x for x in (self._short_date(h.get("date", "")), h.get("time", "")) if x)
            lbl_sub = ElidedLabel("  ·  ".join(x for x in (
                self._action_label(h.get("action", "")), when,
                "" if exists else self._t("home_missing")) if x), Qt.ElideRight)
            lbl_sub.setObjectName("MutedText")
            info.addWidget(lbl_name)
            info.addWidget(lbl_sub)
            row.addLayout(info, 1)

            btn_open = QtWidgets.QPushButton(" " + self._t("open_file"))
            btn_open.setIcon(get_svg_icon("file", self.palette.get("text", "#1F1E1D"), 13))
            btn_open.clicked.connect(lambda _c=False, p=out_path: self._open_path(p))
            btn_open.setEnabled(exists)
            btn_dir = QtWidgets.QPushButton()
            btn_dir.setIcon(get_svg_icon("folder", self.palette["text"], 16))
            btn_dir.setToolTip(self._t("open_folder"))
            btn_dir.setAccessibleName(self._t("open_folder"))
            btn_dir.setProperty("compact", True)
            btn_dir.setMinimumWidth(38)
            btn_dir.clicked.connect(lambda _c=False, p=out_path: self._open_folder_for(p))
            btn_dir.setEnabled(os.path.isdir(os.path.dirname(out_path)))
            row.addWidget(btn_open)
            row.addWidget(btn_dir)
            self.hist_list_lay.addWidget(card)

        self.hist_list_lay.addStretch()

    @staticmethod
    def _short_date(iso):
        date = QtCore.QDate.fromString(str(iso), "yyyy-MM-dd")
        return date.toString("dd/MM/yyyy") if date.isValid() else ""

    def _action_label(self, action):
        if action.startswith(PRESET_PREFIX):
            return "Preset"
        if not hasattr(self, "_action_names"):
            self._action_names = {aid: name for aid, name, _cat in preset_actions_for_language(self._lang)}
            for alias, aid in (("media_clip", "tool_clip"), ("zip_extract", "archive_extract"),
                               ("pdf_merge", "pdf_merge_order")):
                self._action_names.setdefault(alias, self._action_names.get(aid, alias))
        return self._action_names.get(action, action.replace("_", " "))

    def _set_thumb(self, badge, pixmap):
        badge.setText("")
        badge.setStyleSheet("background: transparent;")
        badge.setPixmap(rounded_thumb(pixmap, 44, 9, self.devicePixelRatioF()))

    def _on_thumb_ready(self, path, pixmap):
        for badge in self._thumb_labels.pop(path, []):
            try:
                self._set_thumb(badge, pixmap)
            except RuntimeError:
                pass  # The list was rebuilt while the thumbnail was loading.

    def _open_path(self, p):
        if not open_path(p):
            QtWidgets.QMessageBox.information(self, "Dropora", self._t("msg_file_missing"))

    def _open_folder_for(self, p):
        if p:
            open_path(p if os.path.isdir(p) else os.path.dirname(p))

    def _build_queue_page(self):
        self.queue_page = QueuePage(self._t, self.palette, self._make_page_header(self._t("nav_queue"), self._t("hd_queue")))
        self.queue_page.run_requested.connect(self.files_submitted.emit)
        self.queue_page.preset_requested.connect(self.preset_requested.emit)
        self.queue_page.cancel_requested.connect(self.cancel_job_requested.emit)
        self.queue_page.move_job_requested.connect(self.move_job_requested.emit)
        self.queue_page.remove_job_requested.connect(self.remove_job_requested.emit)
        self.queue_page.clear_jobs_requested.connect(self.clear_jobs_requested.emit)
        self.stack.addWidget(self.queue_page)

    def _clear_history(self):
        self.history = []
        self.refresh_history()
        self.history_cleared.emit()

    # ------------------------------------------------------------------
    # PAGE 1: UMUM (GeneralPage.axaml — exact Dropora layout & toggles)
    # ------------------------------------------------------------------
    def _build_general_page(self):
        # --- CARD 1: Startup, Tray, Close Behavior, Explorer Context Menu ---
        card_sys = QtWidgets.QFrame()
        card_sys.setObjectName("Card")
        cs_lay = QtWidgets.QVBoxLayout(card_sys)
        cs_lay.setContentsMargins(20, 18, 20, 18)
        cs_lay.setSpacing(14)

        self.cb_lang = QtWidgets.QComboBox()
        self.cb_lang.setFixedWidth(250)
        self.cb_lang.addItem("Bahasa Indonesia", "id")
        self.cb_lang.addItem("English", "en")
        li = self.cb_lang.findData(self._lang)
        if li >= 0:
            self.cb_lang.setCurrentIndex(li)
        self.cb_lang.currentIndexChanged.connect(lambda _i: self._save_settings(silent=True))
        cs_lay.addLayout(self._make_field_block(self._t("gen_lang"), self.cb_lang))

        blk_auto, self.chk_autostart = self._make_toggle_block(
            self._t("gen_autostart"),
            bool(self.cfg.get("auto_start", False)) or is_autostart_enabled(),
            on_toggle=lambda _v: self._save_settings(silent=True),
        )
        cs_lay.addLayout(blk_auto)

        blk_tray, self.chk_show_tray = self._make_toggle_block(
            self._t("gen_tray"),
            bool(self.cfg.get("show_tray_icon", True)),
            on_toggle=lambda _v: self._save_settings(silent=True),
        )
        cs_lay.addLayout(blk_tray)

        self.cb_close_action = QtWidgets.QComboBox()
        self.cb_close_action.setFixedWidth(250)
        self.cb_close_action.addItem(self._t("gen_close_tray"), "tray")
        self.cb_close_action.addItem(self._t("gen_close_exit"), "exit")
        ca_idx = self.cb_close_action.findData(self.cfg.get("close_action", "tray"))
        if ca_idx >= 0:
            self.cb_close_action.setCurrentIndex(ca_idx)
        self.cb_close_action.currentIndexChanged.connect(lambda _i: self._save_settings(silent=True))
        cs_lay.addLayout(self._make_field_block(self._t("gen_close"), self.cb_close_action))

        ctx_on = is_context_menu_installed()
        btn_exp = QtWidgets.QPushButton(self._t("gen_export_reg"))
        btn_exp.clicked.connect(self._export_reg)
        self.chk_ctx_menu = ToggleSwitch(ctx_on, self.palette, show_label=False)
        self.chk_ctx_menu.setAccessibleName(self._t("gen_ctx"))
        self.chk_ctx_menu.toggled.connect(self._on_ctx_switch_toggled)
        self._toggle_switches.append(self.chk_ctx_menu)
        ctx_box = QtWidgets.QWidget()
        ctx_row = QtWidgets.QHBoxLayout(ctx_box)
        ctx_row.setContentsMargins(0, 0, 0, 0)
        ctx_row.setSpacing(12)
        ctx_row.addWidget(btn_exp)
        ctx_row.addWidget(self.chk_ctx_menu)
        cs_lay.addWidget(self._divider())
        cs_lay.addLayout(self._setting_row(self._t("gen_ctx"), self._t("gen_ctx_sub"), ctx_box))

        # --- CARD 2: Default Save Location ---
        card_out = QtWidgets.QFrame()
        card_out.setObjectName("Card")
        co_lay = QtWidgets.QVBoxLayout(card_out)
        co_lay.setContentsMargins(20, 18, 20, 18)
        co_lay.setSpacing(14)

        self.cb_outmode = QtWidgets.QComboBox()
        self.cb_outmode.setFixedWidth(250)
        self.cb_outmode.addItem(self._t("gen_same_dir"), "same_folder")
        self.cb_outmode.addItem(self._t("gen_custom_dir"), "custom_folder")
        om_idx = self.cb_outmode.findData(self.cfg.get("output_mode", "same_folder"))
        if om_idx >= 0:
            self.cb_outmode.setCurrentIndex(om_idx)
        self.cb_outmode.currentIndexChanged.connect(self._on_outmode_changed)
        self.cb_outmode.setAccessibleName(self._t("gen_save_loc"))
        co_lay.addLayout(self._setting_row(self._t("gen_save_loc"), self._t("gen_save_loc_sub"), self.cb_outmode))

        self._custom_dir_wrap = QtWidgets.QWidget()
        od_row = QtWidgets.QHBoxLayout(self._custom_dir_wrap)
        od_row.setContentsMargins(0, 0, 0, 0)
        od_row.setSpacing(8)
        self.ed_outdir = QtWidgets.QLineEdit(self.cfg.get("custom_output_dir", ""))
        self.ed_outdir.setPlaceholderText(self._t("gen_outdir_ph"))
        self.ed_outdir.editingFinished.connect(lambda: self._save_settings(silent=True))
        btn_od = QtWidgets.QPushButton(self._t("gen_browse"))
        btn_od.clicked.connect(self._browse_out_dir)
        od_row.addWidget(self.ed_outdir, 1)
        od_row.addWidget(btn_od)
        self._custom_dir_wrap.setVisible(self.cfg.get("output_mode", "same_folder") == "custom_folder")
        co_lay.addWidget(self._custom_dir_wrap)
        co_lay.addWidget(self._divider())

        blk_dates, self.chk_keep_dates = self._make_toggle_block(
            self._t("gen_keep_dates"),
            bool(self.cfg.get("keep_file_dates", False)),
            self._t("gen_keep_dates_sub"),
            on_toggle=lambda _v: self._save_settings(silent=True),
        )
        co_lay.addLayout(blk_dates)

        blk_over, self.chk_over = self._make_toggle_block(
            self._t("gen_overwrite"),
            bool(self.cfg.get("overwrite_existing", False)),
            self._t("gen_overwrite_sub"),
            on_toggle=lambda _v: self._save_settings(silent=True),
        )
        co_lay.addLayout(blk_over)

        blk_open, self.chk_open = self._make_toggle_block(
            self._t("gen_open_after"),
            bool(self.cfg.get("open_folder_after", False)),
            self._t("gen_open_after_sub"),
            on_toggle=lambda _v: self._save_settings(silent=True),
        )
        co_lay.addLayout(blk_open)

        # --- CARD 3: Conversion History ---
        card_hist = QtWidgets.QFrame()
        card_hist.setObjectName("Card")
        ch_lay = QtWidgets.QVBoxLayout(card_hist)
        ch_lay.setContentsMargins(20, 18, 20, 18)
        ch_lay.setSpacing(12)
        lbl_hh = QtWidgets.QLabel(self._t("gen_hist_title"))
        lbl_hh.setObjectName("SectionTitle")
        ch_lay.addWidget(lbl_hh)

        blk_nh, self.chk_no_history = self._make_toggle_block(
            self._t("gen_no_hist"),
            bool(self.cfg.get("no_history", False)),
            on_toggle=lambda _v: self._save_settings(silent=True),
        )
        ch_lay.addLayout(blk_nh)

        self.sp_history_limit = QtWidgets.QSpinBox()
        self.sp_history_limit.setFixedWidth(140)
        self.sp_history_limit.setRange(50, 2000)
        self.sp_history_limit.setSingleStep(50)
        self.sp_history_limit.setValue(int(self.cfg.get("history_limit", 100)))
        self.sp_history_limit.valueChanged.connect(lambda _v: self._save_settings(silent=True))
        ch_lay.addLayout(self._make_field_block(self._t("gen_hist_limit"), self.sp_history_limit))

        hr_btns = QtWidgets.QHBoxLayout()
        hr_btns.setSpacing(12)
        btn_clr_g = QtWidgets.QPushButton(self._t("gen_clear_hist"))
        btn_clr_g.clicked.connect(self._clear_history)
        self.lbl_hist_count = QtWidgets.QLabel(self._t("gen_hist_count").format(len(self.history)))
        self.lbl_hist_count.setObjectName("MutedText")
        hr_btns.addWidget(btn_clr_g)
        hr_btns.addWidget(self.lbl_hist_count)
        hr_btns.addStretch()
        ch_lay.addLayout(hr_btns)

        # --- CARD 4: Presets & Settings (3 columns with vertical dividers, matching screenshot 4) ---
        card_lib = QtWidgets.QFrame()
        card_lib.setObjectName("Card")
        cl_lay = QtWidgets.QVBoxLayout(card_lib)
        cl_lay.setContentsMargins(20, 18, 20, 18)
        cl_lay.setSpacing(14)
        lbl_lib = QtWidgets.QLabel(self._t("gen_lib_title"))
        lbl_lib.setObjectName("SectionTitle")
        cl_lay.addWidget(lbl_lib)

        cols_spec = [
            (self._t("gen_export"), self._t("gen_export_sub"), "upload", self._export_settings_json),
            (self._t("gen_import"), self._t("gen_import_sub"), "download", self._import_settings_json),
            (self._t("gen_reset"), self._t("gen_reset_sub"), "undo", self._reset_settings_default),
        ]
        for col_title, col_desc, ic_name, handler in cols_spec:
            b = QtWidgets.QPushButton("  " + col_title)
            b.setIcon(get_svg_icon(ic_name, self.palette["text"], 15))
            b.setIconSize(QtCore.QSize(15, 15))
            b.setMinimumWidth(140)
            b.clicked.connect(handler)
            self._lib_btns.append((b, ic_name))
            cl_lay.addLayout(self._setting_row(col_desc, "", b))

        # --- CARD 5: Settings Folder (matching screenshot 4) ---
        card_dir = QtWidgets.QFrame()
        card_dir.setObjectName("Card")
        cd_row = QtWidgets.QHBoxLayout(card_dir)
        cd_row.setContentsMargins(20, 18, 20, 18)
        cd_row.setSpacing(14)
        cd_col = QtWidgets.QVBoxLayout()
        cd_col.setSpacing(4)
        lbl_df = QtWidgets.QLabel(self._t("gen_folder_title"))
        lbl_df.setObjectName("SectionTitle")
        lbl_dp = QtWidgets.QLabel(DATA_DIR)
        lbl_dp.setFont(QFont("Segoe UI", 9.5, QFont.Bold))
        lbl_dp.setWordWrap(True)
        lbl_dp.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
        lbl_dd = QtWidgets.QLabel(self._t("gen_folder_sub"))
        lbl_dd.setObjectName("MutedText")
        lbl_dd.setWordWrap(True)
        cd_col.addWidget(lbl_df)
        cd_col.addWidget(lbl_dp)
        cd_col.addWidget(lbl_dd)
        cd_row.addLayout(cd_col, 1)
        btn_open_data = QtWidgets.QPushButton(self._t("gen_open"))
        btn_open_data.clicked.connect(self._open_data_folder)
        cd_row.addWidget(btn_open_data, 0, Qt.AlignVCenter)
        self._add_tabbed_page(self._make_page_header(self._t("nav_general"), self._t("hd_general")), (
            ("tab_system", "windows", [card_sys]), ("tab_output", "folder", [card_out]),
            ("tab_backup", "archive", [card_hist, card_lib, card_dir])))

    def _on_outmode_changed(self, _idx):
        is_custom = (self.cb_outmode.currentData() == "custom_folder")
        self._custom_dir_wrap.setVisible(is_custom)
        self._save_settings(silent=True)

    def _on_ctx_switch_toggled(self, checked):
        try:
            if checked and not is_context_menu_installed():
                install_context_menu()
            elif not checked and is_context_menu_installed():
                uninstall_context_menu()
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "Registry", str(e))
        # Show what is really in the registry, also after a failure.
        self.chk_ctx_menu.blockSignals(True)
        self.chk_ctx_menu.setChecked(is_context_menu_installed())
        self.chk_ctx_menu.blockSignals(False)

    def _browse_out_dir(self):
        d = QtWidgets.QFileDialog.getExistingDirectory(self, "Pilih Folder Output Kustom")
        if d:
            self.ed_outdir.setText(d)
            self._save_settings(silent=True)

    # ------------------------------------------------------------------
    # PAGE 2: PEMICU (Clean 3-Card Zero-Collision Shortcuts Layout)
    # ------------------------------------------------------------------
    def _build_triggers_page(self):
        hdr_row = QtWidgets.QHBoxLayout()
        hdr_row.addLayout(self._make_page_header(
            self._t("nav_triggers"),
            self._t("trig_sub")
        ), 1)
        btn_retry = QtWidgets.QPushButton(self._t("trig_retry"))
        btn_retry.setAutoDefault(False)
        btn_retry.setFocusPolicy(Qt.TabFocus)
        btn_retry.setCursor(Qt.PointingHandCursor)
        btn_retry.clicked.connect(lambda: self._save_settings(silent=True))
        hdr_row.addWidget(btn_retry, 0, Qt.AlignTop)
        # Hidden backward-compatible widgets kept synced for _save_settings & audits
        self.cb_trigger = QtWidgets.QComboBox()
        for label, key in [("Tahan Ctrl (Asli Dropora)", "ctrl"), ("Custom shortcut", "custom")]:
            self.cb_trigger.addItem(label, key)
        cur_trig = str(self.cfg.get("trigger_modifier", "ctrl"))
        if cur_trig not in ("ctrl", "custom"):
            cur_trig = "custom" if self.cfg.get("custom_hotkey", "Ctrl") != "Ctrl" else "ctrl"
        idx = self.cb_trigger.findData(cur_trig)
        if idx >= 0:
            self.cb_trigger.setCurrentIndex(idx)
        self.cb_trigger.setVisible(False)

        cur_hk = str(self.cfg.get("custom_hotkey", "Ctrl"))
        if cur_trig == "ctrl":
            cur_hk = "Ctrl"
        self.ed_hotkey = ActivationShortcutField(cur_hk, self.palette, self._lang)
        self.ed_hotkey.hotkey_changed.connect(self._on_powertoys_hotkey_changed)

        self.sp_hold_ms = QtWidgets.QSpinBox()
        self.sp_hold_ms.setRange(250, 1500)
        self.sp_hold_ms.setSingleStep(50)
        init_hold = int(round(int(self.cfg.get("ctrl_hold_ms", 500)) / 50.0) * 50)
        init_hold = max(250, min(1500, init_hold))
        self.sp_hold_ms.setValue(init_hold)
        self.sp_hold_ms.setVisible(False)

        self.chk_hold = ToggleSwitch(bool(self.cfg.get("ctrl_hold_enabled", False)), self.palette)
        self.chk_hold.setVisible(False)

        # --- CARD 1: POWERTOYS-STYLE CUSTOM ACTIVATION SHORTCUT ---
        card_pt = QtWidgets.QFrame()
        card_pt.setObjectName("Card")
        pt_lay = QtWidgets.QVBoxLayout(card_pt)
        pt_lay.setContentsMargins(20, 18, 20, 18)
        pt_lay.setSpacing(14)

        self.chk_chord = ToggleSwitch(bool(self.cfg.get("key_chord_enabled", True)), self.palette, show_label=False)
        self._toggle_switches.append(self.chk_chord)
        self.chk_chord.toggled.connect(lambda _v: (self._refresh_trigger_pills(), self._save_settings(silent=True)))
        pt_lay.addLayout(self._trigger_head("keyboard", "trig_act_title", "trig_act_sub", self.chk_chord))
        pt_lay.addLayout(self._keys_row(self.ed_hotkey, self._clear_kb_hotkey))

        cb_act_pt = QtWidgets.QComboBox()
        cb_act_pt.addItem(self._t("trig_scope_exp"), "explorer")
        cb_act_pt.addItem(self._t("trig_scope_any"), "anywhere")
        si = cb_act_pt.findData(str(self.cfg.get("chord_scope", "explorer")).lower())
        if si >= 0:
            cb_act_pt.setCurrentIndex(si)
        cb_act_pt.currentIndexChanged.connect(lambda _i: self._save_settings(silent=True))
        self._cb_act_pt = cb_act_pt
        pt_lay.addLayout(self._make_stretch_field(self._t("trig_active_in"), cb_act_pt))

        cb_face_pt = QtWidgets.QComboBox()
        cb_face_pt.addItem(self._t("trig_face_front"), "front")
        cb_face_pt.addItem(self._t("trig_face_back"), "back")
        fi = cb_face_pt.findData(str(self.cfg.get("chord_open_face", "front")).lower())
        if fi >= 0:
            cb_face_pt.setCurrentIndex(fi)
        cb_face_pt.currentIndexChanged.connect(lambda _i: self._save_settings(silent=True))
        self._cb_face_pt = cb_face_pt
        pt_lay.addLayout(self._make_stretch_field(self._t("trig_opens_on"), cb_face_pt))

        self._lbl_conflict_warn = QtWidgets.QLabel(self._t("trig_conflict_warn"))
        self._lbl_conflict_warn.setWordWrap(True)
        self._lbl_conflict_warn.setStyleSheet(
            ("background-color: rgba(239, 159, 39, 0.14); color: {0}; "
             "border: 1px solid rgba(239, 159, 39, 0.35); border-radius: 8px; "
             "padding: 6px 10px; font-size: 8.5pt;").format(self.palette["warning"])
        )
        self._lbl_conflict_warn.setVisible(False)
        pt_lay.addWidget(self._lbl_conflict_warn)

        # --- CARD 2: EXPLORER DRAG & HOLD GESTURE (Unified PowerToys Keycap Style) ---
        card_drag = QtWidgets.QFrame()
        card_drag.setObjectName("Card")
        cd_lay = QtWidgets.QVBoxLayout(card_drag)
        cd_lay.setContentsMargins(20, 18, 20, 18)
        cd_lay.setSpacing(14)

        saved_dm = [str(x).strip() for x in self.cfg.get("drag_modifiers", ["Ctrl"]) if str(x).strip()]
        if not saved_dm:
            saved_dm = ["Ctrl"]
        init_drag_mods = "+".join(saved_dm)
        mouse_disp_map = {
            "left": "Left" if self._lang == "en" else "Kiri",
            "middle": "Middle" if self._lang == "en" else "Tengah",
            "right": "Right" if self._lang == "en" else "Kanan",
        }
        init_mouse_key = str(self.cfg.get("drag_mouse_button", "left")).lower()
        init_is_hold = bool(self.cfg.get("ctrl_hold_enabled", False)) and not bool(self.cfg.get("ctrl_drag_enabled", True))

        self.chk_ctrl = ToggleSwitch(bool(self.cfg.get("ctrl_drag_enabled", True)), self.palette, show_label=False)
        self._toggle_switches.append(self.chk_ctrl)
        self.chk_ctrl.toggled.connect(lambda _v: (self._refresh_trigger_pills(), self._save_settings(silent=True)))

        self.ed_drag_hotkey = ActivationShortcutField(
            init_drag_mods,
            self.palette,
            self._lang,
            modifiers_only=True,
            suffix_badge="" if init_is_hold else mouse_disp_map.get(init_mouse_key, mouse_disp_map["left"]),
        )
        self.ed_drag_hotkey.hotkey_changed.connect(self._on_drag_hotkey_recorded)

        cd_lay.addLayout(self._trigger_head("mouse", "trig_drag_title", "trig_drag_sub", self.chk_ctrl))
        cd_lay.addLayout(self._keys_row(self.ed_drag_hotkey, self._reset_drag_gesture))

        # Hidden backward-compatible modifier buttons kept synced for _save_settings & audits
        self._drag_mod_btns = {}
        saved_dm_low = [x.lower() for x in saved_dm]
        for m_name in ("Ctrl", "Alt", "Shift", "Win"):
            mb = QtWidgets.QPushButton(m_name)
            mb.setCheckable(True)
            mb.setChecked(m_name.lower() in saved_dm_low)
            mb.setVisible(False)
            self._drag_mod_btns[m_name] = mb

        cb_gest1 = QtWidgets.QComboBox()
        cb_gest1.addItem(self._t("trig_drag_opt"), "drag")
        cb_gest1.addItem(self._t("trig_hold_opt"), "hold")
        cb_gest1.setCurrentIndex(1 if init_is_hold else 0)
        cb_gest1.currentIndexChanged.connect(self._on_drag_mode_changed)
        self._cb_gest1 = cb_gest1
        cd_lay.addLayout(self._make_stretch_field(self._t("trig_gesture"), cb_gest1))

        cb_mouse1 = QtWidgets.QComboBox()
        cb_mouse1.addItem("Left" if self._lang == "en" else "Kiri", "left")
        cb_mouse1.addItem("Middle" if self._lang == "en" else "Tengah", "middle")
        cb_mouse1.addItem("Right" if self._lang == "en" else "Kanan", "right")
        mi = cb_mouse1.findData(init_mouse_key)
        if mi >= 0:
            cb_mouse1.setCurrentIndex(mi)
        cb_mouse1.currentIndexChanged.connect(lambda _i: (self._refresh_trigger_pills(), self._save_settings(silent=True)))
        self._cb_mouse1 = cb_mouse1
        self._drag_only = QtWidgets.QWidget()
        drag_box = QtWidgets.QVBoxLayout(self._drag_only)
        drag_box.setContentsMargins(0, 0, 0, 0)
        drag_box.setSpacing(14)
        drag_box.addLayout(self._make_stretch_field(self._t("trig_mouse_btn"), cb_mouse1))
        cd_lay.addWidget(self._drag_only)

        cb_act_d = QtWidgets.QComboBox()
        cb_act_d.addItem(self._t("trig_scope_exp"), "explorer")
        cb_act_d.addItem(self._t("trig_scope_any"), "anywhere")
        di = cb_act_d.findData(str(self.cfg.get("drag_scope", "explorer")).lower())
        if di >= 0:
            cb_act_d.setCurrentIndex(di)
        cb_act_d.currentIndexChanged.connect(lambda _i: self._save_settings(silent=True))
        self._cb_act_d = cb_act_d
        cd_lay.addLayout(self._make_stretch_field(self._t("trig_active_in"), cb_act_d))

        cb_face1 = QtWidgets.QComboBox()
        cb_face1.addItem(self._t("trig_face_front"), "front")
        cb_face1.addItem(self._t("trig_face_back"), "back")
        dfi = cb_face1.findData(str(self.cfg.get("drag_open_face", "front")).lower())
        if dfi >= 0:
            cb_face1.setCurrentIndex(dfi)
        cb_face1.currentIndexChanged.connect(lambda _i: self._save_settings(silent=True))
        self._cb_face1 = cb_face1
        cd_lay.addLayout(self._make_stretch_field(self._t("trig_opens_on"), cb_face1))

        late, self.chk_late_modifier = self._make_toggle_block(
            self._t("trig_late_title"), bool(self.cfg.get("allow_late_modifier", True)), self._t("trig_late_sub"),
            on_toggle=lambda _v: self._save_settings(silent=True))
        drag_box.addLayout(late)

        # Hold duration slider (snapped cleanly to 50 ms steps: 250..1500 ms)
        self._hold_only = QtWidgets.QWidget()
        hold_box = QtWidgets.QVBoxLayout(self._hold_only)
        hold_box.setContentsMargins(0, 0, 0, 0)
        sl_hdr = QtWidgets.QHBoxLayout()
        lbl_hd = QtWidgets.QLabel(self._t("trig_hold_dur"))
        lbl_hd.setObjectName("MutedText")
        self._lbl_hold_val = QtWidgets.QLabel("{0} ms".format(self.sp_hold_ms.value()))
        self._lbl_hold_val.setFont(QFont("Segoe UI", 9.5, QFont.Bold))
        sl_hdr.addWidget(lbl_hd)
        sl_hdr.addStretch()
        sl_hdr.addWidget(self._lbl_hold_val)
        hold_box.addLayout(sl_hdr)

        self._sl_hold = QtWidgets.QSlider(Qt.Horizontal)
        self._sl_hold.setRange(5, 30)  # steps of 50ms -> 250ms to 1500ms
        self._sl_hold.setSingleStep(1)
        self._sl_hold.setPageStep(2)
        self._sl_hold.setValue(max(5, min(30, self.sp_hold_ms.value() // 50)))
        self._sl_hold.valueChanged.connect(self._on_hold_slider_changed)
        hold_box.addWidget(self._sl_hold)
        cd_lay.addWidget(self._hold_only)

        # --- CARD 3: FLIP THE DONUT ---
        card_flip, fl_lay = self._card(self._t("trig_flip_title"))
        lbl_fl_d = QtWidgets.QLabel(self._t("trig_flip_sub"))
        lbl_fl_d.setObjectName("MutedText")
        lbl_fl_d.setWordWrap(True)
        fl_lay.addWidget(lbl_fl_d)

        fk_row = QtWidgets.QHBoxLayout()
        fk_row.setSpacing(8)
        lbl_fk = QtWidgets.QLabel(self._t("trig_flip_key_lbl"))
        lbl_fk.setObjectName("FieldTitle")
        fk_row.addWidget(lbl_fk)
        fk_row.addStretch()
        self._flip_key = str(self.cfg.get("flip_key", "tab")).lower()
        self._flip_key_btns = {}
        for fkey, flbl in [("tab", "Tab"), ("space", "Space")]:
            fb = QtWidgets.QPushButton(flbl)
            fb.setCheckable(True)
            fb.setAutoDefault(False)
            fb.setFocusPolicy(Qt.TabFocus)
            fb.setCursor(Qt.PointingHandCursor)
            fb.setFixedHeight(32)
            fb.setMinimumWidth(70)
            fb.setChecked(self._flip_key == fkey)
            fb.clicked.connect(lambda _c=False, k=fkey: self._select_flip_key(k))
            self._flip_key_btns[fkey] = fb
            fk_row.addWidget(fb)
        fl_lay.addLayout(fk_row)

        wheel, self.chk_flip_wheel = self._make_toggle_block(
            self._t("trig_wheel_flip"), bool(self.cfg.get("flip_with_wheel", True)),
            on_toggle=lambda _v: self._save_settings(silent=True))
        fl_lay.addLayout(wheel)

        # --- CARD 4: NEVER TRIGGER IN THESE APPS ---
        card_excl, ex_lay = self._card(self._t("trig_excl_title"))
        lbl_ex_d = QtWidgets.QLabel(self._t("trig_excl_sub"))
        lbl_ex_d.setObjectName("MutedText")
        lbl_ex_d.setWordWrap(True)
        ex_lay.addWidget(lbl_ex_d)
        self.ed_excl_app = QtWidgets.QLineEdit()
        self.ed_excl_app.setPlaceholderText(self._t("trig_excl_ph"))
        self.ed_excl_app.returnPressed.connect(self._add_excluded_app)
        add_row = QtWidgets.QHBoxLayout()
        add_row.setSpacing(8)
        btn_ex_add = QtWidgets.QPushButton(self._t("trig_excl_add"))
        btn_ex_add.setAutoDefault(False)
        btn_ex_add.clicked.connect(self._add_excluded_app)
        add_row.addWidget(self.ed_excl_app, 1)
        add_row.addWidget(btn_ex_add)
        ex_lay.addLayout(add_row)

        self.lst_excluded = QtWidgets.QListWidget()
        self.lst_excluded.setAccessibleName(self._t("trig_excl_title"))
        self.lst_excluded.setMinimumHeight(180)
        for app_nm in self.cfg.get("excluded_apps", []):
            self.lst_excluded.addItem(app_nm)
        self.lst_excluded.setVisible(self.lst_excluded.count() > 0)
        ex_lay.addWidget(self.lst_excluded)
        self._btn_excl_del = QtWidgets.QPushButton(self._t("trig_excl_del"))
        self._btn_excl_del.setObjectName("GhostDangerBtn")
        self._btn_excl_del.setAutoDefault(False)
        self._btn_excl_del.clicked.connect(self._del_excluded_app)
        self._btn_excl_del.setVisible(self.lst_excluded.count() > 0)
        ex_lay.addWidget(self._btn_excl_del, 0, Qt.AlignLeft)

        # Two columns when there is room, one below the other otherwise (see eventFilter).
        self._trigger_columns = QtWidgets.QBoxLayout(QtWidgets.QBoxLayout.LeftToRight)
        self._trigger_columns.setSpacing(14)
        for cards in ((card_pt, card_flip), (card_drag,)):
            column = QtWidgets.QVBoxLayout()
            column.setSpacing(14)
            for card in cards:
                column.addWidget(card)
            column.addStretch()
            self._trigger_columns.addLayout(column, 1)
        self._add_tabbed_page(hdr_row, (
            ("tab_open", "keyboard", [self._trigger_columns]), ("tab_except", "hide", [card_excl])))
        self._refresh_trigger_pills()

    def _trigger_head(self, icon, title, sub, switch):
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(12)
        mark = QtWidgets.QLabel()
        mark.setFixedSize(26, 26)
        self._tinted_icons.append((mark, icon, 22))
        mark.setPixmap(get_svg_pixmap(icon, self.palette["accentStrong"], 22))
        row.addWidget(mark, 0, Qt.AlignTop)
        text = QtWidgets.QVBoxLayout()
        text.setSpacing(2)
        for key, name in ((title, "SectionTitle"), (sub, "MutedText")):
            label = QtWidgets.QLabel(self._t(key))
            label.setObjectName(name)
            label.setWordWrap(True)
            text.addWidget(label)
        row.addLayout(text, 1)
        switch.setAccessibleName(self._t(title))
        row.addWidget(switch, 0, Qt.AlignTop)
        return row

    def _keys_row(self, field, reset):
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(field)
        row.addStretch()
        button = QtWidgets.QPushButton(self._t("trig_default"))
        button.setObjectName("LinkBtn")
        button.setAutoDefault(False)
        button.setCursor(Qt.PointingHandCursor)
        button.setToolTip(self._t("trig_reset_tip"))
        button.clicked.connect(lambda _c=False: reset())
        row.addWidget(button)
        return row

    def _make_stretch_field(self, label_text, widget):
        box = QtWidgets.QVBoxLayout()
        box.setSpacing(5)
        lbl = QtWidgets.QLabel(label_text)
        lbl.setObjectName("MutedText")
        box.addWidget(lbl)
        box.addWidget(widget)
        return box

    def _extract_main_key(self, hk_str):
        mods = {"ctrl", "alt", "shift", "win", "meta", "windows"}
        parts = [p.strip() for p in (hk_str or "").split("+") if p.strip()]
        non_mods = [p for p in parts if p.lower() not in mods]
        return non_mods[-1] if non_mods else ""

    def _refresh_trigger_pills(self):
        if not hasattr(self, "_drag_mod_btns"):
            return
        pal = self.palette
        on_acc = _contrast_text_for(pal.get("accent", "#7F77DD"))
        active_css = (
            "QPushButton {{ background-color: {accent}; color: {oa}; border: none; "
            "border-radius: 9px; font-weight: bold; padding: 4px 12px; }}"
        ).format(accent=pal["accent"], oa=on_acc)
        idle_css = (
            "QPushButton {{ background-color: {surfaceAlt}; color: {text}; border: none; "
            "border-radius: 9px; font-weight: 600; padding: 4px 12px; }}"
        ).format(**pal)
        drag_active = [nm for nm, btn in self._drag_mod_btns.items() if btn.isChecked()] or ["Ctrl"]
        mouse_txt = self._cb_mouse1.currentText() if hasattr(self, "_cb_mouse1") else ("Left" if self._lang == "en" else "Kiri")
        is_hold_mode = hasattr(self, "_cb_gest1") and self._cb_gest1.currentData() == "hold"
        if hasattr(self, "ed_drag_hotkey"):
            self.ed_drag_hotkey.set_hotkey_text("+".join(drag_active))
            self.ed_drag_hotkey.set_suffix_badge("" if is_hold_mode else mouse_txt)
        if hasattr(self, "_cb_mouse1"):
            # Show only what the chosen gesture uses.
            self._drag_only.setVisible(not is_hold_mode)
            self._hold_only.setVisible(is_hold_mode)
        if hasattr(self, "_flip_key_btns"):
            for fk, fb in self._flip_key_btns.items():
                fb.setStyleSheet(active_css if fk == self._flip_key else idle_css)

        # Smart collision detection between PowerToys keyboard shortcut & drag/hold modifier
        if hasattr(self, "_lbl_conflict_warn"):
            hk_norm = "+".join(sorted(p.strip().lower() for p in (self.ed_hotkey.hotkey_text() or "").split("+") if p.strip()))
            drag_norm = "+".join(sorted(m.lower() for m in drag_active))
            has_conflict = (
                self.chk_chord.isChecked()
                and self.chk_ctrl.isChecked()
                and is_hold_mode
                and hk_norm == drag_norm
            )
            self._lbl_conflict_warn.setVisible(has_conflict)

    def _on_drag_hotkey_recorded(self, new_mods_str):
        parts_l = [p.strip().lower() for p in (new_mods_str or "Ctrl").split("+") if p.strip()]
        valid = [nm for nm in ("Ctrl", "Alt", "Shift", "Win") if nm.lower() in parts_l] or ["Ctrl"]
        for nm, btn in self._drag_mod_btns.items():
            btn.blockSignals(True)
            btn.setChecked(nm in valid)
            btn.blockSignals(False)
        self._refresh_trigger_pills()
        self._save_settings(silent=True)

    def _on_drag_mode_changed(self, _idx):
        is_hold = hasattr(self, "_cb_gest1") and self._cb_gest1.currentData() == "hold"
        self.chk_hold.setChecked(is_hold)
        self._refresh_trigger_pills()
        self._save_settings(silent=True)

    def _select_flip_key(self, key_name):
        self._flip_key = key_name
        for fk, fb in self._flip_key_btns.items():
            fb.blockSignals(True)
            fb.setChecked(fk == key_name)
            fb.blockSignals(False)
        self._refresh_trigger_pills()
        self._save_settings(silent=True)

    def _on_drag_mod_toggled(self, _checked):
        self._refresh_trigger_pills()
        self._save_settings(silent=True)

    def _reset_drag_gesture(self):
        for nm, btn in self._drag_mod_btns.items():
            btn.blockSignals(True)
            btn.setChecked(nm == "Ctrl")
            btn.blockSignals(False)
        if hasattr(self, "_cb_gest1"):
            self._cb_gest1.setCurrentIndex(0)
        self._refresh_trigger_pills()
        self._save_settings(silent=True)

    def _on_hold_slider_changed(self, step_val):
        ms_val = int(step_val) * 50
        self.sp_hold_ms.setValue(ms_val)
        self._lbl_hold_val.setText("{0} ms".format(ms_val))
        if hasattr(self, "_hold_timer"):
            self._hold_timer.start()
        else:
            self._save_settings(silent=True)

    def _on_powertoys_hotkey_changed(self, new_hk):
        self._on_custom_hotkey_edited(new_hk)
        self._refresh_trigger_pills()

    def _open_kb_recorder(self):
        dlg = ShortcutRecorderDialog(self.ed_hotkey.hotkey_text(), self.palette, self._lang, self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            new_hk = dlg.hotkey_text()
            self.ed_hotkey.set_hotkey_text(new_hk)
            self._on_powertoys_hotkey_changed(new_hk)

    def _clear_kb_hotkey(self):
        self.ed_hotkey.set_hotkey_text("Ctrl")
        self._on_custom_hotkey_edited("Ctrl")
        self._refresh_trigger_pills()

    # ------------------------------------------------------------------
    # PAGE 3: TOOLBAR DONUT (3-column Dropora Donut toolbar — real features only)
    # ------------------------------------------------------------------
    def _build_toolbar_page(self):
        # Real Dropora profiles (ONLY profiles actually supported by profiles.py)
        self._tb_profiles = [
            (self._t("prof_img"), sorted(ALL_IMAGE_EXTS), "sample.png"),
            (self._t("prof_pdf"), sorted(PDF_EXTS), "sample.pdf"),
            (self._t("prof_doc"), sorted(DOC_EXTS), "sample.docx"),
            (self._t("prof_sheet"), sorted(SHEET_EXTS), "sample.xlsx"),
            (self._t("prof_pres"), sorted(PRES_EXTS), "sample.pptx"),
            (self._t("prof_text"), sorted(TEXT_EXTS), "sample.txt"),
            (self._t("prof_data"), sorted(DATA_EXTS), "sample.json"),
            (self._t("prof_video"), sorted(VIDEO_EXTS), "sample.mp4"),
            (self._t("prof_audio"), sorted(AUDIO_EXTS), "sample.mp3"),
            (self._t("prof_sub"), sorted(SUBTITLE_EXTS), "sample.srt"),
            (self._t("prof_svg"), sorted(SVG_EXTS), "sample.svg"),
            (self._t("prof_arc"), sorted(ARCHIVE_EXTS), "sample.zip"),
        ]
        # Build Edit Donut Size & Quality Dialog (keeps all sp_*/chk_* attributes live!)
        self._donut_size_dlg = QtWidgets.QDialog(self)
        install_ambient(self._donut_size_dlg)
        self._donut_size_dlg.setWindowTitle(self._t("tb_dlg_title"))
        self._donut_size_dlg.setMinimumWidth(480)
        dl = QtWidgets.QVBoxLayout(self._donut_size_dlg)
        dl.setContentsMargins(20, 18, 20, 18)
        dl.setSpacing(12)

        lbl_lk = QtWidgets.QLabel(self._t("tb_dlg_look"))
        lbl_lk.setObjectName("SectionTitle")
        dl.addWidget(lbl_lk)

        self.sp_donut_size = QtWidgets.QSpinBox()
        self.sp_donut_size.setRange(130, 240)
        self.sp_donut_size.setSingleStep(5)
        self.sp_donut_size.setValue(int(self.cfg.get("donut_outer_radius", 190)))
        self.sp_donut_size.setSuffix(" px")
        self.sp_donut_size.valueChanged.connect(lambda _v: self._save_settings(silent=True))
        dl.addLayout(self._make_field_block(self._t("tb_dlg_radius"), self.sp_donut_size))

        self.sp_donut_hole = QtWidgets.QSpinBox()
        self.sp_donut_hole.setRange(25, 60)
        self.sp_donut_hole.setSingleStep(1)
        self.sp_donut_hole.setValue(int(self.cfg.get("donut_hole_ratio", 36)))
        self.sp_donut_hole.setSuffix(" %")
        self.sp_donut_hole.valueChanged.connect(lambda _v: self._save_settings(silent=True))
        dl.addLayout(self._make_field_block(self._t("tb_dlg_hole"), self.sp_donut_hole))

        self.sp_donut_opacity = QtWidgets.QSpinBox()
        self.sp_donut_opacity.setRange(40, 100)
        self.sp_donut_opacity.setSingleStep(5)
        self.sp_donut_opacity.setValue(int(self.cfg.get("donut_slice_opacity", 99)))
        self.sp_donut_opacity.setSuffix(" %")
        self.sp_donut_opacity.valueChanged.connect(lambda _v: self._save_settings(silent=True))
        dl.addLayout(self._make_field_block(self._t("tb_dlg_opacity"), self.sp_donut_opacity))

        bc, self.chk_donut_captions = self._make_toggle_block(
            self._t("tb_dlg_captions"),
            bool(self.cfg.get("donut_show_captions", True)),
            on_toggle=lambda _v: self._save_settings(silent=True),
        )
        dl.addLayout(bc)

        dd, self.chk_donut_direct = self._make_toggle_block(
            self._t("dn_direct"),
            bool(self.cfg.get("donut_direct", False)),
            self._t("dn_direct_sub"),
            on_toggle=lambda _v: self._save_settings(silent=True),
        )
        dl.addLayout(dd)

        bb, self.chk_badge = self._make_toggle_block(
            self._t("tb_dlg_badge"),
            bool(self.cfg.get("show_floating_badge", False)),
            self._t("tb_dlg_badge_sub"),
            on_toggle=lambda _v: self._save_settings(silent=True),
        )
        dl.addLayout(bb)

        lbl_q = QtWidgets.QLabel(self._t("tb_dlg_qual"))
        lbl_q.setObjectName("SectionTitle")
        dl.addWidget(self._divider())
        dl.addWidget(lbl_q)

        bl, self.chk_lossless = self._make_toggle_block(
            self._t("tb_dlg_lossless"),
            bool(self.cfg.get("preserve_quality", True)),
            on_toggle=lambda _v: self._save_settings(silent=True),
        )
        dl.addLayout(bl)

        self.sp_pdf_dpi = QtWidgets.QSpinBox()
        self.sp_pdf_dpi.setRange(72, 600)
        self.sp_pdf_dpi.setSingleStep(50)
        self.sp_pdf_dpi.setValue(int(self.cfg.get("pdf_dpi", 300)))
        self.sp_pdf_dpi.setSuffix(" DPI")
        self.sp_pdf_dpi.valueChanged.connect(lambda _v: self._save_settings(silent=True))
        dl.addLayout(self._make_field_block(self._t("tb_dlg_dpi"), self.sp_pdf_dpi))

        self.sp_jpg_q = QtWidgets.QSpinBox()
        self.sp_jpg_q.setRange(50, 100)
        self.sp_jpg_q.setValue(int(self.cfg.get("jpeg_quality", 98)))
        self.sp_jpg_q.setSuffix(" %")
        self.sp_jpg_q.valueChanged.connect(lambda _v: self._save_settings(silent=True))
        dl.addLayout(self._make_field_block(self._t("tb_dlg_jpgq"), self.sp_jpg_q))

        self.sp_crf = QtWidgets.QSpinBox()
        self.sp_crf.setRange(10, 35)
        self.sp_crf.setValue(int(self.cfg.get("video_crf", 18)))
        self.sp_crf.valueChanged.connect(lambda _v: self._save_settings(silent=True))
        dl.addLayout(self._make_field_block(self._t("tb_dlg_crf"), self.sp_crf))

        bs, self.chk_sub444 = self._make_toggle_block(
            self._t("tb_dlg_sub444"),
            bool(self.cfg.get("jpeg_subsampling_444", True)),
            on_toggle=lambda _v: self._save_settings(silent=True),
        )
        dl.addLayout(bs)

        for box in (self.sp_donut_size, self.sp_donut_hole, self.sp_donut_opacity, self.sp_pdf_dpi, self.sp_jpg_q, self.sp_crf):
            box.setFixedWidth(130)

        btn_dlg_ok = QtWidgets.QPushButton(self._t("tb_dlg_done"))
        btn_dlg_ok.setObjectName("PrimaryBtn")
        btn_dlg_ok.clicked.connect(self._donut_size_dlg.accept)
        dl.addWidget(btn_dlg_ok, 0, Qt.AlignRight)

        icons = ("image", "pdf", "file", "table", "slides", "text", "braces", "video", "music", "captions", "vector", "archive")
        self.donut_page = DonutPage(
            self._t, self.palette, self._lang, self._make_page_header(self._t("nav_toolbar"), self._t("hd_toolbar")),
            [entry + (icon,) for entry, icon in zip(self._tb_profiles, icons)])
        self.donut_page.arrange_button.clicked.connect(self._arrange_menu)
        self.donut_page.look_button.clicked.connect(self._donut_size_dlg.exec_)
        self.donut_page.disabled_changed.connect(self._set_disabled_actions)
        self._refresh_toolbar_page()
        self.stack.addWidget(self.donut_page)

    def _set_disabled_actions(self, disabled):
        self.cfg["disabled_actions"] = disabled
        self._save_settings(silent=True)

    def _refresh_toolbar_page(self):
        self.donut_page.set_state(self.cfg.get("disabled_actions"), self.cfg.get("menu_order"))

    # ------------------------------------------------------------------
    # PAGE 4: WATCH FOLDERS (Screenshot 1 — clean minimal Dropora Watch folders)
    # ------------------------------------------------------------------
    def _build_watch_tab(self):
        tab = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(tab)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        head = QtWidgets.QHBoxLayout()
        head.addLayout(self._make_page_header(self._t("nav_watch"), self._t("wf_sub")), 1)
        self._btn_watch_add = QtWidgets.QPushButton("  " + self._t("wf_add"))
        self._btn_watch_add.setObjectName("PrimaryBtn")
        self._btn_watch_add.setCursor(Qt.PointingHandCursor)
        self._btn_watch_add.clicked.connect(self._open_add_watch_dialog)
        head.addWidget(self._btn_watch_add, 0, Qt.AlignTop)
        lay.addLayout(head)
        self._watch_box = QtWidgets.QVBoxLayout()
        self._watch_box.setSpacing(10)
        lay.addWidget(self._scroll_section([self._watch_box]), 1)
        self.stack.addWidget(tab)
        self._refresh_watch_list()

    def _open_add_watch_dialog(self):
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle(self._t("wf_add"))
        dlg.setMinimumWidth(480)
        install_ambient(dlg)
        form = QtWidgets.QVBoxLayout(dlg)
        form.setContentsMargins(20, 18, 20, 18)
        form.setSpacing(14)
        folder = QtWidgets.QLineEdit()
        folder.setPlaceholderText("C:\\Users\\...\\Downloads")
        folder.setAccessibleName(self._t("wf_step1"))
        browse = QtWidgets.QPushButton(self._t("gen_browse"))

        def pick():
            path = QtWidgets.QFileDialog.getExistingDirectory(dlg, self._t("nav_watch"), folder.text())
            if path:
                folder.setText(QtCore.QDir.toNativeSeparators(path))
        browse.clicked.connect(pick)
        row = QtWidgets.QWidget()
        line = QtWidgets.QHBoxLayout(row)
        line.setContentsMargins(0, 0, 0, 0)
        line.addWidget(folder, 1)
        line.addWidget(browse)
        action = QtWidgets.QComboBox()
        for name in WATCH_ACTIONS:
            action.addItem(self._action_label(name), name)
        filters = QtWidgets.QLineEdit()
        filters.setPlaceholderText(self._t("wf_ext_ph"))
        for key, widget in (("wf_step1", row), ("wf_step2", action), ("wf_ext_lbl", filters)):
            form.addLayout(self._make_stretch_field(self._t(key), widget))
        problem = QtWidgets.QLabel(self._t("wf_bad_folder"))
        problem.setStyleSheet("color: {0};".format(self.palette["danger"]))
        problem.hide()
        form.addWidget(problem)

        def accept():
            if os.path.isdir(folder.text().strip()):
                dlg.accept()
            else:
                problem.show()
                folder.setFocus()
        folder.textChanged.connect(problem.hide)
        buttons = QtWidgets.QHBoxLayout()
        buttons.addStretch()
        cancel = QtWidgets.QPushButton(self._t("th_cancel"))
        cancel.setAutoDefault(False)
        cancel.clicked.connect(dlg.reject)
        save = QtWidgets.QPushButton(self._t("th_save"))
        save.setObjectName("PrimaryBtn")
        save.setDefault(True)
        save.clicked.connect(accept)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        form.addLayout(buttons)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self._set_watch_rules(list(self.cfg.get("watch_folders", [])) + [{
                "folder": folder.text().strip(), "action": action.currentData(), "enabled": True,
                "extensions": filters.text().strip()}])

    def _set_watch_rules(self, rules):
        self.cfg["watch_folders"] = rules
        self._refresh_watch_list()
        self.settings_saved.emit(dict(self.cfg))

    def _refresh_watch_list(self):
        self._btn_watch_add.setIcon(get_svg_icon("plus", self.palette["onAccent"], 15))
        while self._watch_box.count():
            w = self._watch_box.takeAt(0).widget()
            w.hide()
            w.setParent(None)
            w.deleteLater()
        rules = self.cfg.get("watch_folders", [])
        if not rules:
            self._watch_box.addWidget(self._watch_intro())
        for index, rule in enumerate(rules):
            self._watch_box.addWidget(self._watch_card(index, rule))

    def _watch_intro(self):
        """Empty page: how it works, in three steps."""
        card, box = self._card()
        box.setContentsMargins(24, 28, 24, 28)
        title = QtWidgets.QLabel(self._t("wf_empty"))
        title.setObjectName("SectionTitle")
        title.setAlignment(Qt.AlignCenter)
        box.addWidget(title)
        box.addSpacing(8)
        steps = QtWidgets.QHBoxLayout()
        steps.setSpacing(12)
        for number, icon in enumerate(("folder", "zap", "check"), 1):
            if number > 1:
                arrow = QtWidgets.QLabel()
                arrow.setPixmap(get_svg_pixmap("arrow", self.palette["textSecondary"], 20))
                steps.addWidget(arrow, 0, Qt.AlignVCenter)
            column = QtWidgets.QVBoxLayout()
            column.setSpacing(6)
            mark = QtWidgets.QLabel()
            mark.setPixmap(get_svg_pixmap(icon, self.palette["accentStrong"], 30))
            mark.setAlignment(Qt.AlignCenter)
            name = QtWidgets.QLabel(self._t("wf_step%d" % number))
            name.setObjectName("FieldTitle")
            note = QtWidgets.QLabel(self._t("wf_step%d_sub" % number))
            note.setObjectName("MutedText")
            for label in (name, note):
                label.setAlignment(Qt.AlignCenter | Qt.AlignTop)
                label.setWordWrap(True)
            for widget in (mark, name, note):
                column.addWidget(widget)
            column.addStretch()
            steps.addLayout(column, 1)
        box.addLayout(steps)
        return card

    def _watch_card(self, index, rule):
        """Folder on the left, what happens to its files on the right."""
        folder, enabled = rule.get("folder", ""), bool(rule.get("enabled", True))
        card, box = self._card()
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(12)
        mark = QtWidgets.QLabel()
        mark.setPixmap(get_svg_pixmap("folder", self.palette["accentStrong" if enabled else "textSecondary"], 26))
        row.addWidget(mark)
        place = QtWidgets.QVBoxLayout()
        place.setSpacing(2)
        name = ElidedLabel(os.path.basename(os.path.normpath(folder)) or folder)
        name.setObjectName("FieldTitle")
        path = ElidedLabel(folder)
        path.setObjectName("MutedText")
        place.addWidget(name)
        place.addWidget(path)
        row.addLayout(place, 3)
        arrow = QtWidgets.QLabel()
        arrow.setPixmap(get_svg_pixmap("arrow", self.palette["textSecondary"], 18))
        row.addWidget(arrow)
        work = QtWidgets.QVBoxLayout()
        work.setSpacing(2)
        action = ElidedLabel(self._action_label(rule.get("action", "")), Qt.ElideRight)
        action.setObjectName("FieldTitle")
        missing = not os.path.isdir(folder)
        state = self._t("wf_missing" if missing else "wf_active" if enabled else "wf_paused")
        note = ElidedLabel("{0} · {1}".format(state, rule.get("extensions") or self._t("wf_ext_all")), Qt.ElideRight)
        note.setObjectName("MutedText")
        if missing:
            note.setStyleSheet("color: {0};".format(self.palette["danger"]))
        work.addWidget(action)
        work.addWidget(note)
        row.addLayout(work, 2)
        switch = ToggleSwitch(enabled, self.palette, show_label=False)
        switch.setAccessibleName("{0}: {1}".format(self._t("wf_active"), folder))
        switch.toggled.connect(lambda on, i=index: self._toggle_watch_rule_idx(i, on))
        row.addWidget(switch)
        remove = QtWidgets.QPushButton()
        remove.setProperty("compact", True)
        remove.setMinimumWidth(36)
        remove.setIcon(get_svg_icon("delete", self.palette["danger"], 16))
        remove.setToolTip(self._t("wf_remove"))
        remove.setAccessibleName("{0}: {1}".format(self._t("wf_remove"), folder))
        remove.clicked.connect(lambda _c=False, i=index: self._del_watch_rule_idx(i))
        row.addWidget(remove)
        box.addLayout(row)
        return card

    def _toggle_watch_rule_idx(self, index, enabled):
        rules = [dict(rule) for rule in self.cfg.get("watch_folders", [])]
        rules[index]["enabled"] = bool(enabled)
        self._set_watch_rules(rules)

    def _del_watch_rule_idx(self, index):
        rules = list(self.cfg.get("watch_folders", []))
        del rules[index]
        self._set_watch_rules(rules)

    # ------------------------------------------------------------------
    # PAGE 5: TEMA (Screenshots 2, 3, 4 — 2-column Dropora Theme page)
    # ------------------------------------------------------------------
    def _build_theme_page(self):
        card_style, st_lay = self._card()
        tools = QtWidgets.QHBoxLayout()
        tools.setSpacing(8)
        self._ed_theme_search = QtWidgets.QLineEdit()
        self._ed_theme_search.setPlaceholderText(self._t("th_search"))
        self._ed_theme_search.setAccessibleName(self._t("th_search"))
        self._ed_theme_search.setClearButtonEnabled(True)
        self._ed_theme_search.setMinimumWidth(110)
        self._cb_theme_group = QtWidgets.QComboBox()
        self._cb_theme_group.setAccessibleName(self._t("th_all"))
        self._cb_theme_group.addItem(self._t("th_all"), "")
        btn_random = QtWidgets.QPushButton(self._t("th_random"))
        btn_random.clicked.connect(self._random_theme)
        tools.addWidget(self._ed_theme_search, 1)
        tools.addWidget(self._cb_theme_group, 1)
        tools.addWidget(btn_random)
        st_lay.addLayout(tools)
        self._lbl_no_theme = QtWidgets.QLabel(self._t("th_none"))
        self._lbl_no_theme.setObjectName("MutedText")
        self._lbl_no_theme.hide()
        st_lay.addWidget(self._lbl_no_theme)

        grid_scroll = _SmoothScrollArea(self)
        grid_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        grid_body = QtWidgets.QWidget()
        grid_column = QtWidgets.QVBoxLayout(grid_body)
        grid_column.setContentsMargins(0, 0, 8, 0)
        entries = list_themes(self._lang)
        themes = [entry[0] for entry in entries]
        grid = self._theme_grid = QtWidgets.QGridLayout()
        grid.setSpacing(8)
        self._theme_sections = []
        for key, names in GROUPS.items():
            members = [entry for entry in entries if entry[3] == key]
            if not members:
                continue
            # Needs its parent now: showing a parentless widget opens a separate window.
            heading = QtWidgets.QLabel(names[1 if self._lang == "en" else 0], grid_body)
            heading.setObjectName("Eyebrow")
            self._cb_theme_group.addItem(heading.text(), key)
            buttons = []
            for fname, title, desc, _group in members:
                b = QtWidgets.QPushButton("  {0}\n  {1}".format(title, desc), grid_body)
                b.setObjectName("ChoiceCard")
                b.setAutoDefault(False)
                b.setDefault(False)
                b.setFocusPolicy(Qt.TabFocus)
                b.setCursor(Qt.PointingHandCursor)
                b.setIconSize(QtCore.QSize(84, 52))
                b.setMinimumHeight(74)
                b.setMinimumWidth(150)
                b.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Fixed)
                b.setAccessibleName(title)
                b.setToolTip(desc)
                b.clicked.connect(lambda _c=False, fn=fname: self._select_theme(fn))
                b.setProperty("search", " ".join((title, desc, names[0], names[1])).lower())
                self._theme_cards[fname] = b
                buttons.append(b)
            self._theme_sections.append((key, heading, buttons))
        self._theme_grid_columns = 0
        self._layout_theme_grid(2)
        self._ed_theme_search.textChanged.connect(lambda _t: self._layout_theme_grid(self._theme_grid_columns, True))
        self._cb_theme_group.currentIndexChanged.connect(lambda _i: self._layout_theme_grid(self._theme_grid_columns, True))
        grid_column.addLayout(grid)
        grid_column.addStretch()
        grid_scroll.setWidget(grid_body)
        st_lay.addWidget(grid_scroll, 1)

        # Light or dark: next to the page title, because it is used most.
        mode_row = QtWidgets.QHBoxLayout()
        mode_row.setSpacing(8)
        for m_key, m_lbl, ic_name in [
            ("light", self._t("th_light"), "theme_light"),
            ("dark", self._t("th_dark"), "theme_dark"),
        ]:
            b = QtWidgets.QPushButton("  " + m_lbl)
            b.setObjectName("ChoiceCard")
            b.setAutoDefault(False)
            b.setDefault(False)
            b.setFocusPolicy(Qt.TabFocus)
            b.setProperty("small", True)
            b.setIconSize(QtCore.QSize(17, 17))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _c=False, mk=m_key: self._select_mode(mk))
            self._mode_cards[m_key] = (b, ic_name)
            mode_row.addWidget(b)

        # Card 3: Accent colour (Vibrant swatches + Custom Hex + Pastel presets)
        card_acc, acc_lay = self._card(self._t("th_vibrant"))
        swatch_row = QtWidgets.QHBoxLayout()
        swatch_row.setSpacing(8)
        accent_presets = [
            ("#7F77DD", "Dropora Violet"),
            ("#10B981", "Emerald"),
            ("#E25B2A", "Coral"),
            ("#3B82F6", "Blue"),
            ("#D9468F", "Berry"),
            ("#C88A1E", "Amber"),
            ("#65A30D", "Lime"),
            ("#71717A", "Slate"),
        ]
        for hex_col, tip in accent_presets:
            sw = QtWidgets.QPushButton("")
            sw.setFixedSize(30, 30)
            sw.setAutoDefault(False)
            sw.setFocusPolicy(Qt.TabFocus)
            sw.setToolTip("{0} ({1})".format(tip, hex_col))
            sw.setCursor(Qt.PointingHandCursor)
            sw.clicked.connect(lambda _c=False, hc=hex_col: self._select_accent(hc))
            self._accent_swatches[hex_col.upper()] = sw
            swatch_row.addWidget(sw)
        swatch_row.addStretch()
        acc_lay.addLayout(swatch_row)

        # Custom hex picker row
        cust_row = QtWidgets.QHBoxLayout()
        cust_row.setSpacing(8)
        lbl_cust = QtWidgets.QLabel(self._t("th_custom"))
        lbl_cust.setObjectName("FieldTitle")
        self._btn_acc_swatch_pick = QtWidgets.QPushButton("")
        self._btn_acc_swatch_pick.setFixedSize(56, 30)
        self._btn_acc_swatch_pick.setCursor(Qt.PointingHandCursor)
        self._btn_acc_swatch_pick.clicked.connect(self._pick_custom_accent)
        self._ed_acc_hex = QtWidgets.QLineEdit((self._custom_accent or self.palette.get("accent", "#7F77DD")).upper())
        self._ed_acc_hex.setFixedWidth(106)
        self._ed_acc_hex.returnPressed.connect(self._apply_hex_input)
        self._ed_acc_hex.editingFinished.connect(self._apply_hex_input)
        btn_reset_acc = QtWidgets.QPushButton(self._t("th_reset"))
        btn_reset_acc.clicked.connect(lambda: self._select_accent(""))
        cust_row.addWidget(lbl_cust)
        cust_row.addWidget(self._btn_acc_swatch_pick)
        cust_row.addWidget(self._ed_acc_hex)
        cust_row.addWidget(btn_reset_acc)
        cust_row.addStretch()
        acc_lay.addLayout(cust_row)

        card_pastel, pastel_lay = self._card(self._t("th_pastel"))
        pastel_grid = QtWidgets.QGridLayout()
        pastel_grid.setSpacing(8)
        pastel_items = [
            ("Monochrome", "#D6D3CB"),
            ("Lavender", "#B4A7F5"),
            ("Peach", "#F2A295"),
            ("Mint", "#8CD9B8"),
            ("Rose", "#F29CB8"),
            ("Sky", "#8BB9F5"),
            ("Amber", "#EDB972"),
            ("Sage", "#9AC98C"),
        ]
        for pi, (pname, phex) in enumerate(pastel_items):
            pb = QtWidgets.QPushButton("  " + pname)
            pb.setCursor(Qt.PointingHandCursor)
            pb.setFixedHeight(32)
            dot_pm = QtGui.QPixmap(12, 12)
            dot_pm.fill(Qt.transparent)
            dp = QtGui.QPainter(dot_pm)
            dp.setRenderHint(QtGui.QPainter.Antialiasing, True)
            dp.setPen(Qt.NoPen)
            dp.setBrush(QtGui.QColor(phex))
            dp.drawEllipse(1, 1, 10, 10)
            dp.end()
            pb.setIcon(QtGui.QIcon(dot_pm))
            pb.setIconSize(QtCore.QSize(12, 12))
            pb.clicked.connect(lambda _c=False, hc=phex: self._select_accent(hc))
            self._pastel_btns[phex.upper()] = pb
            pastel_grid.addWidget(pb, pi // 2, pi % 2)
        pastel_lay.addLayout(pastel_grid)
        acc_lay.addStretch()
        self._accent_columns = QtWidgets.QBoxLayout(QtWidgets.QBoxLayout.LeftToRight)
        self._accent_columns.setSpacing(14)
        self._accent_columns.addWidget(card_acc, 1)
        self._accent_columns.addWidget(card_pastel, 1)

        # Card 4: Softness slider (0-22)
        card_soft, sf_lay = self._card(self._t("th_shape"))
        self._lbl_soft_val = QtWidgets.QLabel(str(int(self.cfg.get("corner_radius", 14))))
        sf_lay.addLayout(self._slider_head("th_softness", self._lbl_soft_val))
        self._sl_soft = QtWidgets.QSlider(Qt.Horizontal)
        self._sl_soft.setRange(0, 22)
        self._sl_soft.setValue(int(self.cfg.get("corner_radius", 14)))
        self._sl_soft.valueChanged.connect(self._on_softness_slider)
        sf_lay.addWidget(self._sl_soft)

        # Card 5: Donut toolbar opacity slider (40-100%)
        card_op, op_lay = self._card()
        self._lbl_op_val = QtWidgets.QLabel("{0}%".format(int(self.cfg.get("donut_slice_opacity", 99))))
        op_lay.addLayout(self._slider_head("th_opacity", self._lbl_op_val))
        self._sl_opacity = QtWidgets.QSlider(Qt.Horizontal)
        self._sl_opacity.setRange(40, 100)
        self._sl_opacity.setValue(int(self.cfg.get("donut_slice_opacity", 99)))
        self._sl_opacity.valueChanged.connect(self._on_opacity_slider)
        op_lay.addWidget(self._sl_opacity)
        self.cb_donut_style = QtWidgets.QComboBox()
        for name in ("auto", "glass", "neon", "bold", "bubble", "elegant", "soft", "flat"):
            self.cb_donut_style.addItem(self._t("ds_" + name), name)
        self.cb_donut_style.setCurrentIndex(max(0, self.cb_donut_style.findData(self.cfg.get("donut_style", "auto"))))
        self.cb_donut_style.currentIndexChanged.connect(lambda _i: self._save_settings(silent=True))
        op_lay.insertLayout(0, self._make_stretch_field(self._t("ds_title"), self.cb_donut_style))

        self._lbl_panel_val = QtWidgets.QLabel("{0}%".format(int(self.cfg.get("panel_opacity", 72))))
        sf_lay.addLayout(self._slider_head("th_panel", self._lbl_panel_val))
        self._sl_panel = QtWidgets.QSlider(Qt.Horizontal)
        self._sl_panel.setRange(50, 100)
        self._sl_panel.setValue(int(self.cfg.get("panel_opacity", 72)))
        self._sl_panel.setAccessibleName(self._t("th_panel"))
        self._sl_panel.valueChanged.connect(self._on_panel_slider)
        sf_lay.addWidget(self._sl_panel)

        # Card 6: Progress ring (Arc vs Ticks — Screenshot 4)
        card_ring, rg_lay = self._card(self._t("th_ring"))
        rg_row = QtWidgets.QHBoxLayout()
        rg_row.setSpacing(10)
        for rkey, rlbl in [("arc", self._t("th_ring_arc")), ("ticks", self._t("th_ring_ticks"))]:
            rc = _ProgressRingPreviewCard(rkey, rlbl, self.palette, selected=(self._progress_ring_style == rkey))
            rc.clicked.connect(self._select_ring_style)
            self._ring_cards[rkey] = rc
            rg_row.addWidget(rc, 1)
        rg_lay.addLayout(rg_row)

        lbl_rg_sub = QtWidgets.QLabel(self._t("th_ring_sub"))
        lbl_rg_sub.setObjectName("MutedText")
        lbl_rg_sub.setWordWrap(True)
        rg_lay.addWidget(lbl_rg_sub)
        card_prev, pv_lay = self._card(self._t("th_preview"))
        self._theme_donut_preview = _ThemeDonutPreviewCard(self.palette, int(self.cfg.get("donut_slice_opacity", 99)))
        self._theme_donut_preview.set_animations_enabled(True, bool(self.cfg.get("reduce_animations", False)))
        pv_lay.addWidget(self._theme_donut_preview)

        demo, self._demo_anim_sw = self._make_toggle_block(
            self._t("th_preview_anim"), not bool(self.cfg.get("reduce_animations", False)),
            on_toggle=self._on_preview_anim_toggled)
        pv_lay.addLayout(demo)
        pv_lay.addStretch()

        # Card Display: Reduce animations + Window size (- 100% + Reset)
        card_disp, ds_lay = self._card()
        mt_row, self.chk_motion = self._make_toggle_block(
            self._t("th_motion"), bool(self.cfg.get("ambient_motion", True)), self._t("th_motion_desc"),
            on_toggle=lambda _v: self._save_settings(silent=True))
        ra_row, self.chk_reduce_anim = self._make_toggle_block(
            self._t("th_reduce_anim"), bool(self.cfg.get("reduce_animations", False)), self._t("th_reduce_anim_sub"),
            on_toggle=self._on_reduce_anim_toggled)
        pf_row, self.chk_performance = self._make_toggle_block(
            self._t("th_perf"), bool(self.cfg.get("performance_mode", False)), self._t("th_perf_sub"),
            on_toggle=lambda _v: self._save_settings(silent=True))
        for row in (mt_row, ra_row, pf_row):
            ds_lay.addLayout(row)
        ds_lay.addWidget(self._divider())

        ws_box = QtWidgets.QWidget()
        ws_row = QtWidgets.QHBoxLayout(ws_box)
        ws_row.setContentsMargins(0, 0, 0, 0)
        ws_row.setSpacing(8)
        btn_sc_dec = QtWidgets.QPushButton("−")
        btn_sc_dec.setProperty("compact", True)
        btn_sc_dec.setAccessibleName("Decrease UI scale" if self._lang == "en" else "Kecilkan skala antarmuka")
        btn_sc_dec.clicked.connect(lambda: self._adjust_ui_scale(-10))
        self._lbl_scale_val = QtWidgets.QLabel("{0}%".format(self._ui_scale))
        self._lbl_scale_val.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self._lbl_scale_val.setAlignment(Qt.AlignCenter)
        self._lbl_scale_val.setMinimumWidth(48)
        btn_sc_inc = QtWidgets.QPushButton("+")
        btn_sc_inc.setProperty("compact", True)
        btn_sc_inc.setAccessibleName("Increase UI scale" if self._lang == "en" else "Besarkan skala antarmuka")
        btn_sc_inc.clicked.connect(lambda: self._adjust_ui_scale(10))
        btn_sc_rst = QtWidgets.QPushButton(self._t("th_reset"))
        btn_sc_rst.clicked.connect(lambda: self._set_ui_scale(100))
        ws_row.addWidget(btn_sc_dec)
        ws_row.addWidget(self._lbl_scale_val)
        ws_row.addWidget(btn_sc_inc)
        ws_row.addWidget(btn_sc_rst)
        ds_lay.addLayout(self._setting_row(self._t("th_win_size"), self._t("th_win_size_sub"), ws_box))

        # Hidden backward-compatible spinbox & combos kept synced
        self.sp_corner_radius = QtWidgets.QSpinBox()
        self.sp_corner_radius.setRange(0, 22)
        self.sp_corner_radius.setValue(int(self.cfg.get("corner_radius", 14)))
        self.sp_corner_radius.setVisible(False)
        self.cb_theme = QtWidgets.QComboBox()
        self.cb_theme.addItems(themes)
        if self.cfg.get("theme_file") in themes:
            self.cb_theme.setCurrentText(self.cfg["theme_file"])
        self.cb_theme.setVisible(False)
        self.cb_mode = QtWidgets.QComboBox()
        self.cb_mode.addItems(["light", "dark"])
        self.cb_mode.setCurrentText(self.cfg.get("theme_mode", "dark"))
        self.cb_mode.setVisible(False)

        card_layout, layout_box = self._card(self._t("ly_title"))
        follow, self.chk_layout_auto = self._make_toggle_block(
            self._t("ly_auto"), True, self._t("ly_auto_sub"),
            on_toggle=lambda on: self._select_layout("auto" if on else layout_of(self.palette)))
        layout_box.addLayout(follow)
        layout_row = QtWidgets.QBoxLayout(QtWidgets.QBoxLayout.LeftToRight)
        layout_row.setSpacing(10)
        for name in LAYOUTS:
            choice = QtWidgets.QPushButton("  {0}\n  {1}".format(self._t("ly_" + name), self._t("ly_" + name + "_sub")))
            choice.setObjectName("ChoiceCard")
            choice.setAutoDefault(False)
            choice.setCursor(Qt.PointingHandCursor)
            choice.setIconSize(QtCore.QSize(92, 58))
            choice.setAccessibleName(self._t("ly_" + name))
            choice.clicked.connect(lambda _c=False, n=name: self._select_layout(n))
            self._layout_cards[name] = choice
            layout_row.addWidget(choice, 1)
        self._layout_row = layout_row
        layout_box.addLayout(layout_row)

        self._donut_look_columns = QtWidgets.QBoxLayout(QtWidgets.QBoxLayout.LeftToRight)
        self._donut_look_columns.setSpacing(14)
        self._donut_look_columns.addWidget(card_prev, 1)
        side = QtWidgets.QVBoxLayout()
        side.setSpacing(14)
        side.addWidget(card_op)
        side.addWidget(card_ring)
        side.addStretch()
        self._donut_look_columns.addLayout(side, 1)

        header = QtWidgets.QHBoxLayout()
        header.addLayout(self._make_page_header(self._t("nav_theme"), self._t("hd_theme")), 1)
        header.addLayout(mode_row)
        self._add_tabbed_page(header, (
            ("tab_gallery", "image", card_style), ("tab_color", "palette", [self._accent_columns, card_soft]),
            ("tab_donut", "donut", [self._donut_look_columns]), ("tab_motion", "sidebar", [card_layout, card_disp])))
        self._refresh_theme_cards()

    def _slider_head(self, key, value):
        row = QtWidgets.QHBoxLayout()
        name = QtWidgets.QLabel(self._t(key))
        for label in (name, value):
            label.setObjectName("FieldTitle")
        row.addWidget(name, 1)
        row.addWidget(value)
        return row

    def _on_preview_anim_toggled(self, checked):
        if hasattr(self, "_theme_donut_preview"):
            self._theme_donut_preview.set_animations_enabled(bool(checked), self.chk_reduce_anim.isChecked())

    def _on_reduce_anim_toggled(self, checked):
        red = bool(checked)
        if hasattr(self, "_theme_donut_preview"):
            en = self._demo_anim_sw.isChecked() if hasattr(self, "_demo_anim_sw") else True
            self._theme_donut_preview.set_animations_enabled(en, red)
        for card in self._ring_cards.values():
            card.set_reduce_anim(red)
        self._save_settings(silent=True)

    def _on_softness_slider(self, val):
        self.sp_corner_radius.setValue(int(val))
        self._lbl_soft_val.setText(str(int(val)))
        if hasattr(self, "_softness_timer"):
            self._softness_timer.start()
        else:
            self._save_settings(silent=True)

    def _on_opacity_slider(self, val):
        self.sp_donut_opacity.setValue(int(val))
        self._lbl_op_val.setText("{0}%".format(int(val)))
        if hasattr(self, "_theme_donut_preview"):
            self._theme_donut_preview.update_state(self.palette, int(val))
        if hasattr(self, "_opacity_timer"):
            self._opacity_timer.start()
        else:
            self._save_settings(silent=True)

    def _on_panel_slider(self, val):
        self._lbl_panel_val.setText("{0}%".format(int(val)))
        self._opacity_timer.start()

    def _layout_theme_grid(self, columns, force=False):
        if columns == self._theme_grid_columns and not force:
            return
        self._theme_grid_columns = columns
        words = self._ed_theme_search.text().lower().split()
        group = self._cb_theme_group.currentData()
        grid = self._theme_grid
        while grid.count():
            grid.takeAt(0)
        row = 0
        for key, heading, buttons in self._theme_sections:
            shown = [b for b in buttons if (not group or key == group) and all(w in b.property("search") for w in words)]
            heading.setVisible(bool(shown))
            for button in buttons:
                button.setVisible(button in shown)
            if not shown:
                continue
            grid.addWidget(heading, row, 0, 1, columns)
            row += 1
            for index, button in enumerate(shown):
                grid.addWidget(button, row + index // columns, index % columns)
            row += (len(shown) + columns - 1) // columns
        self._lbl_no_theme.setVisible(not row)
        for column in range(4):
            grid.setColumnStretch(column, 1 if column < columns else 0)

    def _random_theme(self):
        import random
        choices = [name for name in self._theme_cards if name != self.cb_theme.currentText()]
        self._select_theme(random.choice(choices))

    def _reflow_theme_page(self):
        # As many columns as fit the longest description; Windows fonts differ in width.
        bold = QtGui.QFont(next(iter(self._theme_cards.values())).font())
        bold.setBold(True)
        metrics = QtGui.QFontMetrics(bold)
        text = max(metrics.horizontalAdvance(line) for card in self._theme_cards.values() for line in card.text().split("\n"))
        space = self._theme_grid.spacing()
        # 84 icon, 4 gap, 28 padding, 6 border; 60 page margin, card padding and scroll bar.
        card = max(240, text + 122)
        self._layout_theme_grid(max(1, min(4, (self.stack.width() - 60 + space) // (card + space))))

    def _select_ring_style(self, rkey):
        self._progress_ring_style = rkey
        for k, card in self._ring_cards.items():
            card.update_state(self.palette, k == rkey)
        self._save_settings(silent=True)

    def _adjust_ui_scale(self, delta):
        self._set_ui_scale(self._ui_scale + delta)

    def _set_ui_scale(self, val):
        self._ui_scale = max(80, min(130, int(val)))
        self._lbl_scale_val.setText("{0}%".format(self._ui_scale))
        self._save_settings(silent=True)

    def _apply_hex_input(self):
        txt = self._ed_acc_hex.text().strip()
        if len(txt) == 7 and txt.startswith("#"):
            try:
                int(txt[1:], 16)
                self._select_accent(txt.upper())
            except Exception:
                pass

    def _select_mode(self, mode_key):
        self.cb_mode.setCurrentText(mode_key)
        self._save_settings(silent=True)

    def _select_theme(self, fname):
        self.cb_theme.setCurrentText(fname)
        self._save_settings(silent=True)

    def _select_accent(self, hex_col):
        self._custom_accent = (hex_col or "").strip()
        self._save_settings(silent=True)

    def _pick_custom_accent(self):
        cur = self._custom_accent or self.palette.get("accent", "#7F77DD")
        col = QtWidgets.QColorDialog.getColor(QtGui.QColor(cur), self, self._t("th_accent"))
        if col.isValid():
            self._select_accent(col.name().upper())

    def _draw_next_previews(self):
        """Draw a few miniatures per event-loop turn so startup stays quick."""
        if not self.isVisible() or self.stack.currentIndex() != 5:
            self._preview_timer.stop()  # Resumed by _switch_page.
            return
        mode, ratio = self._theme_preview_key
        for name in self._preview_todo[:4]:
            self._theme_cards[name].setIcon(QIcon(theme_preview(name, mode, 84, 52, ratio)))
        del self._preview_todo[:4]
        if not self._preview_todo:
            self._preview_timer.stop()

    def _refresh_theme_cards(self):
        cur_m = self.cb_mode.currentText() if hasattr(self, "cb_mode") else self.cfg.get("theme_mode", "dark")
        cur_t = self.cb_theme.currentText() if hasattr(self, "cb_theme") else self.cfg.get("theme_file", "filee_soft.json")
        for m_key, (btn, ic_name) in self._mode_cards.items():
            sel = (m_key == cur_m)
            btn.setProperty("selected", "true" if sel else "false")
            col = self.palette.get("accentStrong", self.palette["accent"]) if sel else self.palette.get("textSecondary", "#6B6A66")
            btn.setIcon(get_svg_icon(ic_name, col, 17))
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        preview_key = (cur_m, self.devicePixelRatioF())
        if getattr(self, "_theme_preview_key", None) != preview_key:
            self._theme_preview_key = preview_key
            self._preview_todo = list(self._theme_cards)
            self._preview_timer.start(0)
        for fname, btn in self._theme_cards.items():
            sel = (fname == cur_t)
            btn.setProperty("selected", "true" if sel else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        cur_acc = (self._custom_accent or self.palette.get("accent", "#7F77DD")).upper()
        ring_col = self.palette.get("text", "#F1EFE8")
        for hc, sw in self._accent_swatches.items():
            if hc == cur_acc:
                sw.setText("")
                sw.setIcon(get_svg_icon("check", _contrast_text_for(hc), 14))
                sw.setIconSize(QtCore.QSize(14, 14))
                sw.setStyleSheet(
                    "QPushButton {{ background-color: {0}; border: 2px solid {1}; "
                    "border-radius: 15px; min-width: 26px; max-width: 26px; "
                    "min-height: 26px; max-height: 26px; padding: 0px; }}".format(hc, ring_col)
                )
            else:
                sw.setText("")
                sw.setIcon(QtGui.QIcon())
                sw.setStyleSheet(
                    "QPushButton {{ background-color: {0}; border: 1px solid rgba(128,128,128,0.4); "
                    "border-radius: 15px; min-width: 28px; max-width: 28px; "
                    "min-height: 28px; max-height: 28px; padding: 0px; }}".format(hc)
                )
        for phex, pb in self._pastel_btns.items():
            sel = (phex == cur_acc)
            pb.setStyleSheet(
                "QPushButton {{ background-color: {bg}; color: {fg}; border: 1.5px solid {bd}; "
                "border-radius: 15px; text-align: left; padding: 4px 12px; font-weight: {fw}; }}".format(
                    bg=self.palette["accentSoft"] if sel else "transparent",
                    fg=self.palette["text"],
                    bd=self.palette["accent"] if sel else self.palette["border"],
                    fw="bold" if sel else "500",
                )
            )
        if hasattr(self, "_btn_acc_swatch_pick"):
            self._btn_acc_swatch_pick.setStyleSheet(
                "background-color: {0}; border: 1px solid {1}; border-radius: 8px; min-height: 28px; max-height: 28px; padding: 0;".format(
                    cur_acc, self.palette.get("border", "#454542")
                )
            )
            self._ed_acc_hex.blockSignals(True)
            self._ed_acc_hex.setText(cur_acc)
            self._ed_acc_hex.blockSignals(False)
        if hasattr(self, "_theme_donut_preview"):
            self._theme_donut_preview.update_state(self.palette, int(self.cfg.get("donut_slice_opacity", 99)))
        for k, card in self._ring_cards.items():
            card.update_state(self.palette, k == self._progress_ring_style)

    # ------------------------------------------------------------------
    # PAGE 6: MESIN (Screenshots 5 & 6 — Conversion engines, real engines only)
    # ------------------------------------------------------------------
    def _build_engines_tab(self):
        top_bar = QtWidgets.QHBoxLayout()
        top_bar.addLayout(self._make_page_header(self._t("eng_title"), self._t("eng_sub")), 1)
        self.btn_recheck_eng = QtWidgets.QPushButton("  " + self._t("eng_recheck"))
        self.btn_recheck_eng.clicked.connect(self.refresh_engines)
        top_bar.addWidget(self.btn_recheck_eng, 0, Qt.AlignTop)

        # Hidden line edits kept synced for _save_settings & compatibility
        self.ed_ffmpeg = QtWidgets.QLineEdit(self.cfg.get("ffmpeg_path", ""))
        self.ed_soffice = QtWidgets.QLineEdit(self.cfg.get("soffice_path", ""))
        self.ed_7z = QtWidgets.QLineEdit(self.cfg.get("sevenzip_path", ""))
        self.ed_rar = QtWidgets.QLineEdit(self.cfg.get("rar_path", ""))
        self.ed_ghostscript = QtWidgets.QLineEdit(self.cfg.get("ghostscript_path", ""))
        self.ed_pandoc = QtWidgets.QLineEdit(self.cfg.get("pandoc_path", ""))
        self.ed_exiftool = QtWidgets.QLineEdit(self.cfg.get("exiftool_path", ""))
        for ed in (self.ed_ffmpeg, self.ed_soffice, self.ed_7z, self.ed_rar, self.ed_ghostscript,
                   self.ed_pandoc, self.ed_exiftool):
            ed.setVisible(False)

        self._engine_boxes = []
        for _index in range(3):
            box = QtWidgets.QVBoxLayout()
            box.setSpacing(12)
            self._engine_boxes.append(box)
        pc, extra, builtin = self._engine_boxes
        self._engine_page = self._add_tabbed_page(top_bar, (
            ("tab_pc", "cpu", [pc]), ("tab_extra", "download", [extra]), ("tab_builtin", "check", [builtin])))

    def _pick_engine_exe(self, edit_widget, file_filter):
        p, _ = QtWidgets.QFileDialog.getOpenFileName(self, self._t("eng_use_copy"), APP_DIR, file_filter)
        if p:
            edit_widget.setText(p)
            self._save_settings(silent=True)
            self.refresh_engines()

    # --- computer summary and optional engines ---
    def _make_computer_card(self, system):
        card = QtWidgets.QFrame()
        card.setObjectName("Card")
        row = QtWidgets.QHBoxLayout(card)
        row.setContentsMargins(18, 14, 18, 14)
        row.setSpacing(14)
        icon = QtWidgets.QLabel()
        icon.setPixmap(get_svg_pixmap("cpu", self.palette["accentStrong"], 30))
        row.addWidget(icon, 0, Qt.AlignVCenter)
        col = QtWidgets.QVBoxLayout()
        col.setSpacing(4)
        title = QtWidgets.QLabel(self._t("pc_title"))
        title.setObjectName("SectionTitle")
        col.addWidget(title)
        facts = [system_check.windows_name(system)]
        if system.ram_gb:
            facts.append(self._t("pc_ram").format(int(round(system.ram_gb))))
        if system.cores:
            facts.append(self._t("pc_cores").format(system.cores))
        if system.disk_free_gb is not None:
            facts.append(self._t("pc_disk").format(int(system.disk_free_gb)))
        line = QtWidgets.QLabel("  ·  ".join(facts))
        line.setWordWrap(True)
        col.addWidget(line)
        advice = QtWidgets.QLabel(self._t("pc_" + system_check.tier(system)))
        advice.setObjectName("MutedText")
        advice.setWordWrap(True)
        col.addWidget(advice)
        row.addLayout(col, 1)
        return card

    def _fit_text(self, verdict):
        text = self._t("fit_" + verdict.level)
        return text + (". " + self._t("fit_" + verdict.reason).format(verdict.value) if verdict.reason else "")

    @staticmethod
    def _status_line(icon, color, name, note, tip=""):
        """Icon, name and an optional explanation: the shared row of the status grids."""
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(10)
        mark = QtWidgets.QLabel()
        mark.setPixmap(get_svg_pixmap(icon, color, 16))
        mark.setToolTip(tip)
        row.addWidget(mark, 0, Qt.AlignTop)
        col = QtWidgets.QVBoxLayout()
        col.setSpacing(1)
        title = QtWidgets.QLabel(name)
        title.setObjectName("FieldTitle")
        title.setWordWrap(True)
        col.addWidget(title)
        if note:
            line = QtWidgets.QLabel(note)
            line.setObjectName("MutedText")
            line.setWordWrap(True)
            col.addWidget(line)
        row.addLayout(col, 1)
        return row

    @staticmethod
    def _two_columns(rows):
        """Rows in reading order down two columns; a long note does not stretch its neighbour."""
        both = QtWidgets.QHBoxLayout()
        both.setSpacing(20)
        half = (len(rows) + 1) // 2
        for part in (rows[:half], rows[half:]):
            column = QtWidgets.QVBoxLayout()
            column.setSpacing(9)
            for row in part:
                column.addLayout(row)
            column.addStretch()
            both.addLayout(column, 1)
        return both

    def _make_fit_card(self, system):
        """Every group of features with what this computer makes of it."""
        card = QtWidgets.QFrame()
        card.setObjectName("Card")
        box = QtWidgets.QVBoxLayout(card)
        box.setContentsMargins(18, 14, 18, 14)
        box.setSpacing(8)
        title = QtWidgets.QLabel(self._t("fit_title"))
        title.setObjectName("SectionTitle")
        box.addWidget(title)
        colors = {system_check.OK: "success", system_check.SLOW: "warning", system_check.NO: "danger"}
        lines = []
        icons = {system_check.OK: "check", system_check.SLOW: "alert", system_check.NO: "close"}
        for item in features.FEATURES:
            verdict = features.verdict(item, system)
            name = item.label_en if self._lang == "en" else item.label_id
            text = self._fit_text(verdict)
            lines.append(self._status_line(icons[verdict.level], self.palette[colors[verdict.level]], name,
                                           text if verdict.level != system_check.OK else ""))
        box.addLayout(self._two_columns(lines))
        return card

    def _toggle_engine(self, key):
        manager = engine_setup.manager()
        (manager.cancel if manager.busy(key) else manager.add)(key)

    def _install_offline(self, key):
        build = engine_setup.pick_build(key, self._system)
        name = build.url.rsplit("/", 1)[-1]
        QtWidgets.QApplication.clipboard().setText(build.url)
        QtWidgets.QMessageBox.information(self, "Dropora", self._t("eng_offline_how").format(name, build.url))
        path, _kind = QtWidgets.QFileDialog.getOpenFileName(
            self, self._t("eng_offline"), "", "{0} (*{1})".format(name, os.path.splitext(name)[1]))
        if path:
            engine_setup.manager().add(key, path)

    def _show_engine_progress(self, _key=""):
        if self._engine_bar is None:
            return
        percent, megabytes = engine_setup.manager().state
        self._engine_bar.setValue(percent)
        self._engine_label.setText(self._t("eng_finishing") if percent >= 100 else
                                   self._t("eng_getting").format(percent, megabytes))

    def _remove_engine(self, key):
        item = features.find(key)
        name = item.label_en if self._lang == "en" else item.label_id
        answer = QtWidgets.QMessageBox.question(self, "Dropora", self._t("eng_remove_ask").format(name))
        if answer == QtWidgets.QMessageBox.Yes:
            engine_setup.remove(key)
            self.refresh_engines()

    def _add_engine_setup(self, name, ok, col, buttons):
        """Install controls for the engines Dropora can help with."""
        manager = engine_setup.manager()
        key = _ENGINE_KEYS.get(name, "")
        error = ""
        if name == "LibreOffice (Office HQ)" and not ok:
            address, old = engine_setup.libreoffice_page(self._system)
            verdict = engine_setup.libreoffice_verdict(self._system)
            info = self._t("eng_lo_old" if old else "eng_lo_new")
            button = QtWidgets.QPushButton(self._t("eng_open"))
            button.clicked.connect(lambda _c=False, url=address: QtGui.QDesktopServices.openUrl(QtCore.QUrl(url)))
        elif key and manager.busy(key):
            button = QtWidgets.QPushButton(self._t("upd_cancel"))
            button.clicked.connect(lambda _c=False, k=key: self._toggle_engine(k))
            buttons.insertWidget(0, button)
            line = QtWidgets.QLabel(self._t("eng_waiting"))
            line.setObjectName("MutedText")
            col.addWidget(line)
            if manager.running() == key:
                self._engine_label = line
                self._engine_bar = QtWidgets.QProgressBar()
                self._engine_bar.setTextVisible(False)
                self._engine_bar.setFixedHeight(8)
                col.addWidget(self._engine_bar)
                self._show_engine_progress()
            return
        elif key and not ok:
            build = engine_setup.pick_build(key, self._system)
            verdict = engine_setup.engine_verdict(key, self._system)
            info = self._t("eng_size").format(build.version, build.download_mb, build.disk_mb)
            error = self._t("dl_" + manager.errors[key]) if key in manager.errors else ""
            button = QtWidgets.QPushButton(self._t("eng_install"))
            button.clicked.connect(lambda _c=False, k=key: self._toggle_engine(k))
            if verdict.level != system_check.NO:
                offline = QtWidgets.QPushButton(self._t("eng_offline"))
                offline.setToolTip(self._t("eng_offline_tip"))
                offline.setAutoDefault(False)
                offline.clicked.connect(lambda _c=False, k=key: self._install_offline(k))
                buttons.addWidget(offline)
        elif key and engine_setup.installed(key):
            button = QtWidgets.QPushButton(self._t("eng_remove"))
            button.clicked.connect(lambda _c=False, k=key: self._remove_engine(k))
            buttons.insertWidget(0, button)
            return
        else:
            return
        for text in (info, "" if verdict.level == system_check.OK else self._fit_text(verdict), error):
            if text:
                line = QtWidgets.QLabel(text)
                line.setObjectName("MutedText")
                line.setWordWrap(True)
                col.addWidget(line)
        button.setObjectName("PrimaryBtn")
        button.setCursor(Qt.PointingHandCursor)
        button.setEnabled(verdict.level != system_check.NO)
        buttons.insertWidget(0, button)

    def _engine_direction(self):
        """Buttons beside the text, or below it in a narrow window."""
        return QtWidgets.QBoxLayout.LeftToRight if self.stack.width() >= 680 else QtWidgets.QBoxLayout.TopToBottom

    def refresh_engines(self):
        self._system = system_check.read_system()
        self._engine_bar = self._engine_label = None
        status = get_engine_status(self.cfg)
        self.tbl_eng.setRowCount(len(status))
        if self._engine_page.stack.isAncestorOf(QtWidgets.QApplication.focusWidget() or self):
            # The focused button is about to go; do not let the focus jump to the menu.
            self.centralWidget().setFocus()
        for box in self._engine_boxes:
            while box.count():
                w = box.takeAt(0).widget()
                w.hide()
                w.setParent(None)
                w.deleteLater()
        pc, extra, builtin = self._engine_boxes
        self._engine_rows = []
        self._engine_button_rows = []

        ok_col = self.palette.get("success", "#2ECC71")
        muted_col = self.palette.get("textSecondary", "#AEACA4")
        opt_map = {
            "LibreOffice (Office HQ)": (self.ed_soffice, "soffice.exe (*.exe)"),
            "FFmpeg (Video/Audio)": (self.ed_ffmpeg, "ffmpeg.exe (*.exe)"),
            "Ghostscript (EPS dan PDF/A)": (self.ed_ghostscript, "gswin64c.exe (*.exe)"),
            "Pandoc (LaTeX, EPUB, ODT)": (self.ed_pandoc, "pandoc.exe (*.exe)"),
            "ExifTool (Metadata)": (self.ed_exiftool, "exiftool.exe (*.exe)"),
            "7-Zip (Arsip .7z)": (self.ed_7z, "7z.exe (*.exe)"),
            "WinRAR (Buat & Ekstrak RAR)": (self.ed_rar, "Rar.exe / WinRAR.exe (*.exe)"),
        }
        notes_map = _ENGINE_NOTES_EN if self._lang == "en" else _ENGINE_NOTES
        disp_map = _ENGINE_DISPLAY_EN if self._lang == "en" else {}

        optional_items = []
        builtin_items = []
        for r, (name, ok) in enumerate(status.items()):
            disp_name = disp_map.get(name, name)
            self.tbl_eng.setItem(r, 0, QtWidgets.QTableWidgetItem(disp_name))
            self.tbl_eng.setItem(r, 1, QtWidgets.QTableWidgetItem(self._t("eng_ready") if ok else self._t("eng_not_inst")))
            self.tbl_eng.setItem(r, 2, QtWidgets.QTableWidgetItem(notes_map.get(name, "")))
            if name in opt_map:
                optional_items.append((name, disp_name, ok))
            else:
                builtin_items.append((name, disp_name, ok))

        pc.addWidget(self._make_computer_card(self._system))
        pc.addWidget(self._make_fit_card(self._system))
        lbl_opt_d = QtWidgets.QLabel(self._t("eng_opt_sub"))
        lbl_opt_d.setObjectName("MutedText")
        lbl_opt_d.setWordWrap(True)
        extra.addWidget(lbl_opt_d)

        for name, disp_name, ok in optional_items:
            ed_w, ffilt = opt_map[name]
            card = QtWidgets.QFrame()
            card.setObjectName("Card")
            card.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Minimum)
            card.setMinimumHeight(74)
            crow = QtWidgets.QBoxLayout(self._engine_direction(), card)
            crow.setContentsMargins(18, 14, 18, 14)
            crow.setSpacing(14)
            self._engine_rows.append(crow)

            col = QtWidgets.QVBoxLayout()
            col.setSpacing(4)
            tline = QtWidgets.QHBoxLayout()
            tline.setSpacing(8)
            lbl_n = QtWidgets.QLabel(disp_name)
            lbl_n.setFont(QFont("Segoe UI", 10, QFont.Bold))
            lbl_n.setWordWrap(True)
            lbl_n.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
            pill = QtWidgets.QLabel(self._t("eng_ready") if ok else self._t("eng_not_inst"))
            pill.setStyleSheet(
                "background-color: {bg}; color: {fg}; border-radius: 8px; "
                "padding: 2px 9px; font-weight: bold; font-size: 8pt;".format(
                    bg="rgba(46, 204, 113, 0.16)" if ok else self.palette.get("surfaceAlt", "#31312E"),
                    fg=ok_col if ok else muted_col,
                )
            )
            tline.addWidget(lbl_n)
            tline.addWidget(pill)
            tline.addStretch()
            col.addLayout(tline)

            desc_txt = notes_map.get(name, "")
            if ed_w.text().strip():
                desc_txt += "\nPath: " + ed_w.text().strip()
            lbl_d = QtWidgets.QLabel(desc_txt)
            lbl_d.setObjectName("MutedText")
            lbl_d.setWordWrap(True)
            col.addWidget(lbl_d)
            crow.addLayout(col, 1)

            btn_pick = QtWidgets.QPushButton(self._t("eng_use_copy"))
            btn_pick.setAutoDefault(False)
            btn_pick.setCursor(Qt.PointingHandCursor)
            btn_pick.clicked.connect(lambda _c=False, e=ed_w, f=ffilt: self._pick_engine_exe(e, f))
            buttons = QtWidgets.QBoxLayout(self._engine_direction())
            buttons.setSpacing(8)
            self._engine_button_rows.append(buttons)
            buttons.addWidget(btn_pick)
            self._add_engine_setup(name, ok, col, buttons)
            buttons.addStretch()
            crow.addLayout(buttons)
            extra.addWidget(card)

        lbl_all_d = QtWidgets.QLabel(self._t("eng_all_sub"))
        lbl_all_d.setObjectName("MutedText")
        builtin.addWidget(lbl_all_d)
        card = QtWidgets.QFrame()
        card.setObjectName("Card")
        inner = QtWidgets.QVBoxLayout(card)
        inner.setContentsMargins(18, 14, 18, 14)
        inner.addLayout(self._two_columns([
            self._status_line("check" if ok else "close", ok_col if ok else muted_col, disp_name,
                              notes_map.get(name, ""), self._t("eng_ready" if ok else "eng_not_inst"))
            for name, disp_name, ok in builtin_items]))
        builtin.addWidget(card)

    # ------------------------------------------------------------------
    # PAGE 7: TENTANG (AboutPage.axaml)
    # ------------------------------------------------------------------
    def _build_about_page(self):
        self.about_page = AboutPage(self)
        self.stack.addWidget(self.about_page)

    def use_update_manager(self, manager):
        """The controller shares its manager; a lone window makes its own."""
        self._updates = manager
        manager.checked.connect(self._on_update_checked)
        if manager.release is not None:
            self._on_update_checked("available", manager.release["version"])

    @property
    def updates(self):
        if self._updates is None:
            self.use_update_manager(UpdateManager(lambda: self.cfg, lambda: self.palette, self))
        return self._updates

    def _check_for_updates(self):
        self.btn_update_check.setEnabled(False)
        self.btn_update_check.setText(self._t("about_update_checking"))
        self._lbl_update_status.setText("")
        self.updates.check(manual=True)

    def _on_update_checked(self, state, value):
        self.btn_update_check.setEnabled(True)
        self.btn_update_check.setText(self._t("about_update_check"))
        text = {"current": self._t("about_update_current"), "available": self._t("about_update_ready").format(value),
                "failed": self._t(value or "dl_network")}.get(state)
        if text is not None:
            self._lbl_update_status.setText(text)
        if state == "available":
            self.btn_nav_update.setText("  " + self._t("nav_update").format(value))
            self.btn_nav_update.setToolTip(self._t("upd_title").format(value))
        if state in ("available", "current"):
            self.btn_nav_update.setVisible(state == "available" and not self._nav_collapsed)
            for bar in (self.nav_top, self.nav_dock):
                bar.update_button.setText(self._t("nav_update").format(value))
                bar.update_button.setVisible(state == "available")

    # ------------------------------------------------------------------
    # HELPERS & SAVE
    # ------------------------------------------------------------------
    def _export_reg(self):
        try:
            in_reg, _ = export_portable_reg_files()
            QtWidgets.QMessageBox.information(self, self._t("gen_export_reg"), self._t("msg_reg_ok") + in_reg)
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, self._t("gen_export_reg"), str(e))

    def _arrange_menu(self):
        from .menu_order import MenuOrderDialog
        dlg = MenuOrderDialog([(name, sample) for name, _exts, sample in self._tb_profiles],
                              self.cfg.get("menu_order"), self.cfg.get("disabled_actions"), self._lang,
                              self.donut_page.current, self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.cfg["menu_order"], self.cfg["disabled_actions"] = dlg.result_settings()
            self._save_settings(silent=True)
            self._refresh_toolbar_page()
            self._show_saved_pill()

    def _add_excluded_app(self):
        nm = self.ed_excl_app.text().strip().lower()
        if not nm:
            return
        cur = [self.lst_excluded.item(i).text() for i in range(self.lst_excluded.count())]
        if nm not in cur:
            self.lst_excluded.addItem(nm)
        self.lst_excluded.setVisible(self.lst_excluded.count() > 0)
        self._btn_excl_del.setVisible(self.lst_excluded.count() > 0)
        self.ed_excl_app.clear()
        self._save_settings(silent=True)

    def _del_excluded_app(self):
        r = self.lst_excluded.currentRow()
        if r >= 0:
            self.lst_excluded.takeItem(r)
            self.lst_excluded.setVisible(self.lst_excluded.count() > 0)
            self._btn_excl_del.setVisible(self.lst_excluded.count() > 0)
            self._save_settings(silent=True)

    def _on_custom_hotkey_edited(self, new_hk):
        target = "ctrl" if new_hk.strip().lower() == "ctrl" else "custom"
        idx = self.cb_trigger.findData(target)
        if idx >= 0:
            self.cb_trigger.setCurrentIndex(idx)
        self._save_settings(silent=True)

    def closeEvent(self, event):
        if str(self.cfg.get("close_action", "tray")) == "exit":
            event.accept()
            app = QtWidgets.QApplication.instance()
            if app is not None:
                app.quit()
        elif not self.cfg.get("show_tray_icon", True) and not self.cfg.get("show_floating_badge", False):
            # Without a tray icon or badge a hidden window could not be reopened.
            event.ignore()
            self.showMinimized()
        else:
            event.ignore()
            self.hide()

    def _open_data_folder(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        open_path(DATA_DIR)

    def _export_settings_json(self):
        p, _ = QtWidgets.QFileDialog.getSaveFileName(self, self._t("dlg_export_title"), os.path.join(DATA_DIR, "filee_settings_backup.json"), "JSON (*.json)")
        if not p:
            return
        try:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, indent=2, ensure_ascii=False)
            QtWidgets.QMessageBox.information(self, "Dropora", self._t("msg_export_ok") + p)
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, self._t("dlg_export_title"), str(e))

    def _import_settings_json(self):
        p, _ = QtWidgets.QFileDialog.getOpenFileName(self, self._t("dlg_import_title"), DATA_DIR, "JSON (*.json)")
        if not p:
            return
        try:
            with open(p, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if not isinstance(loaded, dict):
                QtWidgets.QMessageBox.warning(self, self._t("dlg_import_title"), self._t("msg_import_invalid"))
                return
            sanitized, warnings, ext_paths = validate_and_sanitize_config(loaded, base_cfg=self.cfg)
            if ext_paths:
                lines = "\n".join("• {0}: {1}".format(k, v) for k, v in sorted(ext_paths.items()))
                ans = QtWidgets.QMessageBox.question(
                    self,
                    self._t("dlg_import_title"),
                    self._t("msg_import_ext_q").format(lines),
                    QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                    QtWidgets.QMessageBox.No,
                )
                if ans != QtWidgets.QMessageBox.Yes:
                    for k in ext_paths:
                        sanitized[k] = self.cfg.get(k, "")
            self.cfg = dict(sanitized)
            self._sync_widgets_from_cfg()
            self.settings_saved.emit(dict(self.cfg))
            msg = self._t("msg_import_ok")
            if warnings:
                msg += self._t("msg_import_warn_note").format(len(warnings))
            QtWidgets.QMessageBox.information(self, "Dropora", msg)
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, self._t("dlg_import_title"), str(e))

    def _reset_settings_default(self):
        ans = QtWidgets.QMessageBox.question(
            self, self._t("dlg_reset_title"), self._t("msg_reset_q"),
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No
        )
        if ans == QtWidgets.QMessageBox.Yes:
            from .win7_compat import DEFAULT_CONFIG
            self.cfg = dict(DEFAULT_CONFIG)
            self._sync_widgets_from_cfg()
            self.settings_saved.emit(dict(self.cfg))
            QtWidgets.QMessageBox.information(self, "Dropora", self._t("msg_reset_ok"))

    def _sync_widgets_from_cfg(self):
        """
        Show the current settings in every control. The controls are what
        ``_save_settings`` writes, so stale ones would undo an import or reset.
        """
        cfg = self.cfg
        self._syncing_widgets = True
        try:
            for combo, key in ((self.cb_lang, "language"), (self.cb_close_action, "close_action"),
                               (self.cb_outmode, "output_mode"), (self.cb_trigger, "trigger_modifier"),
                               (self._cb_mouse1, "drag_mouse_button"), (self._cb_act_pt, "chord_scope"),
                               (self._cb_face_pt, "chord_open_face"), (self._cb_act_d, "drag_scope"),
                               (self._cb_face1, "drag_open_face"), (self.cb_donut_style, "donut_style")):
                index = combo.findData(cfg[key])
                if index >= 0:
                    combo.setCurrentIndex(index)
            self.cb_theme.setCurrentText(cfg["theme_file"])
            self.cb_mode.setCurrentText(cfg["theme_mode"])
            for toggle, value in (
                    (self.chk_show_tray, cfg["show_tray_icon"]), (self.chk_keep_dates, cfg["keep_file_dates"]),
                    (self.chk_no_history, cfg["no_history"]), (self.chk_reduce_anim, cfg["reduce_animations"]),
                    (self.chk_ctrl, cfg["ctrl_drag_enabled"] or cfg["ctrl_hold_enabled"]),
                    (self.chk_late_modifier, cfg["allow_late_modifier"]), (self.chk_flip_wheel, cfg["flip_with_wheel"]),
                    (self.chk_chord, cfg["key_chord_enabled"]), (self.chk_badge, cfg["show_floating_badge"]),
                    (self.chk_donut_captions, cfg["donut_show_captions"]), (self.chk_lossless, cfg["preserve_quality"]),
                    (self.chk_sub444, cfg["jpeg_subsampling_444"]), (self.chk_over, cfg["overwrite_existing"]),
                    (self.chk_open, cfg["open_folder_after"]), (self.chk_autostart, cfg["auto_start"]),
                    (self.chk_performance, cfg["performance_mode"]), (self.chk_motion, cfg["ambient_motion"]),
                    (self.chk_donut_direct, cfg["donut_direct"]), (self.chk_auto_update, cfg["auto_update_check"])):
                toggle.setChecked(bool(value))
            for spin, key in ((self.sp_corner_radius, "corner_radius"), (self._sl_soft, "corner_radius"),
                              (self.sp_history_limit, "history_limit"), (self.sp_hold_ms, "ctrl_hold_ms"),
                              (self.sp_donut_size, "donut_outer_radius"), (self.sp_donut_hole, "donut_hole_ratio"),
                              (self.sp_donut_opacity, "donut_slice_opacity"), (self._sl_opacity, "donut_slice_opacity"),
                              (self.sp_pdf_dpi, "pdf_dpi"), (self.sp_jpg_q, "jpeg_quality"),
                              (self.sp_crf, "video_crf"), (self._sl_panel, "panel_opacity")):
                spin.setValue(int(cfg[key]))
            for edit, key in ((self.ed_outdir, "custom_output_dir"), (self.ed_ffmpeg, "ffmpeg_path"),
                              (self.ed_ghostscript, "ghostscript_path"), (self.ed_pandoc, "pandoc_path"),
                              (self.ed_exiftool, "exiftool_path"),
                              (self.ed_soffice, "soffice_path"), (self.ed_7z, "sevenzip_path"),
                              (self.ed_rar, "rar_path")):
                edit.setText(cfg[key])
            self._custom_dir_wrap.setVisible(cfg["output_mode"] == "custom_folder")
            self._custom_accent = cfg["custom_accent"]
            self._progress_ring_style = cfg["progress_ring_style"]
            self._ui_scale = int(cfg["ui_scale"])
            self._lbl_scale_val.setText("{0}%".format(self._ui_scale))
            self._apply_layout(cfg["layout"])
            self._flip_key = cfg["flip_key"]
            for name, button in self._drag_mod_btns.items():
                button.setChecked(name in cfg["drag_modifiers"])
            index = self._cb_gest1.findData("hold" if cfg["ctrl_hold_enabled"] else "drag")
            if index >= 0:
                self._cb_gest1.setCurrentIndex(index)
            self.ed_drag_hotkey.set_hotkey_text("+".join(cfg["drag_modifiers"]))
            self.ed_hotkey.set_hotkey_text(cfg["custom_hotkey"])
            self.lst_excluded.clear()
            self.lst_excluded.addItems(cfg["excluded_apps"])
            self._refresh_watch_list()
            if bool(cfg["nav_collapsed"]) != self._nav_collapsed:
                self._apply_nav_collapsed_state(cfg["nav_collapsed"], animate=False)
        finally:
            self._syncing_widgets = False
        self._refresh_trigger_pills()
        self._apply_autostart(cfg["auto_start"])
        self._toolbar_dirty = True

    def _apply_autostart(self, enabled):
        """Touch the registry only when the choice really changed."""
        if self._last_autostart is None:
            self._last_autostart = is_autostart_enabled()
        if bool(enabled) != self._last_autostart:
            set_autostart_enabled(bool(enabled))
            self._last_autostart = bool(enabled)

    def _save_settings(self, silent=False):
        if self._syncing_widgets:
            return
        if hasattr(self, "cb_lang"):
            self.cfg["language"] = self.cb_lang.currentData() or "id"
        if hasattr(self, "chk_show_tray"):
            self.cfg["show_tray_icon"] = self.chk_show_tray.isChecked()
        self.cfg["theme_file"] = self.cb_theme.currentText()
        self.cfg["theme_mode"] = self.cb_mode.currentText()
        self.cfg["custom_accent"] = self._custom_accent
        self.cfg["performance_mode"] = self.chk_performance.isChecked()
        self.cfg["ambient_motion"] = self.chk_motion.isChecked()
        self.cfg["panel_opacity"] = self._sl_panel.value()
        self.cfg["corner_radius"] = self.sp_corner_radius.value()
        self.cfg["progress_ring_style"] = self._progress_ring_style
        self.cfg["donut_style"] = self.cb_donut_style.currentData() or "auto"
        self.cfg["ui_scale"] = self._ui_scale
        self.cfg["nav_collapsed"] = self._nav_collapsed
        self.cfg["layout"] = self._layout_choice
        self.cfg["reduce_animations"] = self.chk_reduce_anim.isChecked()
        if hasattr(self, "_drag_mod_btns"):
            self.cfg["drag_modifiers"] = [nm for nm, b in self._drag_mod_btns.items() if b.isChecked()] or ["Ctrl"]
        if hasattr(self, "_cb_mouse1"):
            self.cfg["drag_mouse_button"] = self._cb_mouse1.currentData() or "left"
        self.cfg["close_action"] = self.cb_close_action.currentData() or "tray"
        self.cfg["keep_file_dates"] = self.chk_keep_dates.isChecked()
        self.cfg["no_history"] = self.chk_no_history.isChecked()
        self.cfg["history_limit"] = self.sp_history_limit.value()
        self.cfg["trigger_modifier"] = self.cb_trigger.currentData() or "ctrl"
        is_hold_mode = hasattr(self, "_cb_gest1") and self._cb_gest1.currentData() == "hold"
        card2_on = self.chk_ctrl.isChecked()
        self.cfg["ctrl_drag_enabled"] = card2_on and (not is_hold_mode)
        self.cfg["ctrl_hold_enabled"] = card2_on and is_hold_mode
        if hasattr(self, "_cb_act_pt"):
            self.cfg["chord_scope"] = self._cb_act_pt.currentData() or "explorer"
        if hasattr(self, "_cb_face_pt"):
            self.cfg["chord_open_face"] = self._cb_face_pt.currentData() or "front"
        if hasattr(self, "_cb_act_d"):
            self.cfg["drag_scope"] = self._cb_act_d.currentData() or "explorer"
        if hasattr(self, "_cb_face1"):
            self.cfg["drag_open_face"] = self._cb_face1.currentData() or "front"
        self.cfg["allow_late_modifier"] = self.chk_late_modifier.isChecked()
        self.cfg["flip_with_wheel"] = self.chk_flip_wheel.isChecked()
        if hasattr(self, "_flip_key"):
            self.cfg["flip_key"] = self._flip_key
        self.cfg["excluded_apps"] = [self.lst_excluded.item(i).text() for i in range(self.lst_excluded.count())]
        self.cfg["ctrl_hold_ms"] = self.sp_hold_ms.value()
        self.cfg["key_chord_enabled"] = self.chk_chord.isChecked()
        hk_str = self.ed_hotkey.hotkey_text().strip()
        self.cfg["custom_hotkey"] = hk_str or "Ctrl"
        self.cfg["show_floating_badge"] = self.chk_badge.isChecked()
        self.cfg["donut_outer_radius"] = self.sp_donut_size.value()
        self.cfg["donut_hole_ratio"] = self.sp_donut_hole.value()
        self.cfg["donut_slice_opacity"] = self.sp_donut_opacity.value()
        self.cfg["donut_show_captions"] = self.chk_donut_captions.isChecked()
        self.cfg["donut_direct"] = self.chk_donut_direct.isChecked()
        self.cfg["auto_update_check"] = self.chk_auto_update.isChecked()
        self.cfg["preserve_quality"] = self.chk_lossless.isChecked()
        self.cfg["pdf_dpi"] = self.sp_pdf_dpi.value()
        self.cfg["jpeg_quality"] = self.sp_jpg_q.value()
        self.cfg["jpeg_subsampling_444"] = self.chk_sub444.isChecked()
        self.cfg["video_crf"] = self.sp_crf.value()
        self.cfg["output_mode"] = self.cb_outmode.currentData() or self.cb_outmode.currentText()
        self.cfg["custom_output_dir"] = self.ed_outdir.text().strip()
        self.cfg["overwrite_existing"] = self.chk_over.isChecked()
        self.cfg["open_folder_after"] = self.chk_open.isChecked()
        self.cfg["ffmpeg_path"] = self.ed_ffmpeg.text().strip()
        self.cfg["ghostscript_path"] = self.ed_ghostscript.text().strip()
        self.cfg["pandoc_path"] = self.ed_pandoc.text().strip()
        self.cfg["exiftool_path"] = self.ed_exiftool.text().strip()
        self.cfg["soffice_path"] = self.ed_soffice.text().strip()
        self.cfg["sevenzip_path"] = self.ed_7z.text().strip()
        self.cfg["rar_path"] = self.ed_rar.text().strip()
        auto_en = self.chk_autostart.isChecked()
        self.cfg["auto_start"] = auto_en
        self._apply_autostart(auto_en)
        self._update_shortcut_pill()
        self.settings_saved.emit(dict(self.cfg))
        self._show_saved_pill()
        if not silent:
            QtWidgets.QMessageBox.information(self, "Dropora", self._t("msg_saved_ok"))
