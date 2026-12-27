# -*- coding: utf-8 -*-
"""The "Tentang" page: identity, capabilities, updates, privacy, origin and legal details, on one page."""

import os

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt

from . import system_check
from . import win7_compat as wc
from .converters import get_engine_status
from .dialog_common import _active_theme_palette, _setup_filee_dialog
from .icons import get_svg_icon, get_svg_pixmap
from .update_checker import APP_VERSION, GITHUB_REPOSITORY

REPOSITORY_URL = "https://github.com/" + GITHUB_REPOSITORY
# Dropora is a modified version of this project; keep the credit visible.
UPSTREAM_URL = "https://github.com/KnifeLemon/Filee"
UPSTREAM_LICENSE = "LICENSES/FILEE-UPSTREAM-MIT.txt"
_FEATURES = (("pdf", "pdf"), ("image", "img"), ("scan", "ocr"), ("convert", "media"), ("archive", "arc"), ("zap", "auto"))


def open_url(address):
    QtGui.QDesktopServices.openUrl(QtCore.QUrl(address))


def system_summary(cfg):
    """Plain facts for a problem report; no names, paths or files."""
    system = system_check.read_system()
    lines = ["Dropora " + APP_VERSION + " (" + wc.STORAGE_MODE + ")", system_check.windows_name(system)]
    if system.ram_gb and system.cores:
        lines.append("RAM {0:.1f} GB, {1} CPU".format(system.ram_gb, system.cores))
    missing = [name for name, ready in get_engine_status(cfg).items() if not ready]
    lines.append("Engine tidak ada: " + (", ".join(missing) or "-"))
    return "\n".join(lines)


class DocumentDialog(QtWidgets.QDialog):
    """Shows a bundled document, so it can be read without another program."""

    def __init__(self, title, file_name, close_text, parent=None):
        super(DocumentDialog, self).__init__(parent)
        self.resize(720, 620)
        root = _setup_filee_dialog(self, "Dropora — " + title, title)
        with open(wc.get_resource_path(file_name), encoding="utf-8") as source:
            text = source.read()
        self.view = QtWidgets.QTextBrowser()
        self.view.setOpenLinks(False)
        colors = self.view.palette()
        colors.setColor(QtGui.QPalette.Link, QtGui.QColor(_active_theme_palette()["accentStrong"]))
        self.view.setPalette(colors)
        self.view.anchorClicked.connect(
            lambda url: open_url(url.toString()) if url.scheme() == "https" else None)
        (self.view.setMarkdown if file_name.endswith(".md") else self.view.setPlainText)(text)
        self.view.document().setDocumentMargin(14)
        root.addWidget(self.view, 1)
        close = QtWidgets.QPushButton(close_text)
        close.setObjectName("PrimaryBtn")
        close.clicked.connect(self.accept)
        root.addWidget(close, 0, Qt.AlignRight)


class AboutPage(QtWidgets.QWidget):
    """``window`` provides text, colors, settings and the shared card helpers."""

    def __init__(self, window):
        super(AboutPage, self).__init__()
        self.window_ = window
        self._t = window._t
        self._tinted = []  # (label or button, icon name, color key, size)
        self.lay = QtWidgets.QVBoxLayout()
        self._identity()
        self._features()
        self._legal()
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)
        outer.addLayout(window._make_page_header(self._t("about_title")))
        self.scroll = window._scroll_section(self._cards())
        outer.addWidget(self.scroll, 1)
        self.update_palette(window.palette)

    def _cards(self):
        cards = []
        while self.lay.count():
            cards.append(self.lay.takeAt(0).widget())
        return cards

    # --- parts ------------------------------------------------------------
    def _card(self, title=""):
        card = QtWidgets.QFrame()
        card.setObjectName("Card")
        box = QtWidgets.QVBoxLayout(card)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(12)
        if title:
            head = QtWidgets.QLabel(title)
            head.setObjectName("SectionTitle")
            box.addWidget(head)
        self.lay.addWidget(card)
        return box

    @staticmethod
    def _text(text, muted=False):
        label = QtWidgets.QLabel(text)
        label.setWordWrap(True)
        if muted:
            label.setObjectName("MutedText")
        return label

    def _icon(self, name, size=22):
        label = QtWidgets.QLabel()
        label.setFixedSize(size, size)
        self._tinted.append((label, name, "accentStrong", size))
        return label

    def _button(self, text, icon, slot):
        button = QtWidgets.QPushButton("  " + text)
        button.setCursor(Qt.PointingHandCursor)
        button.clicked.connect(lambda _checked=False: slot())
        self._tinted.append((button, icon, "text", 15))
        return button

    def _identity(self):
        box = self._card()
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(18)
        logo = QtWidgets.QLabel()
        ratio = max(1.0, self.devicePixelRatioF())
        pixmap = QtGui.QPixmap(wc.get_resource_path(os.path.join("assets", "filee.png"))).scaled(
            int(76 * ratio), int(76 * ratio), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        pixmap.setDevicePixelRatio(ratio)
        logo.setPixmap(pixmap)
        row.addWidget(logo, 0, Qt.AlignTop)
        column = QtWidgets.QVBoxLayout()
        column.setSpacing(5)
        title = QtWidgets.QHBoxLayout()
        title.setSpacing(10)
        name = QtWidgets.QLabel("Dropora")
        name.setStyleSheet("font-size: 18pt; font-weight: bold;")
        self.version = QtWidgets.QLabel(self._t("about_version").format(APP_VERSION))
        title.addWidget(name)
        title.addWidget(self.version, 0, Qt.AlignVCenter)
        title.addStretch()
        column.addLayout(title)
        column.addWidget(self._text(self._t("about_tagline"), True))
        column.addSpacing(4)
        column.addWidget(self._text(self._t("about_desc")))
        row.addLayout(column, 1)
        box.addLayout(row)
        box.addWidget(self.window_._divider())
        self._updates(box)

    def _updates(self, box):
        window = self.window_
        toggle, window.chk_auto_update = window._make_toggle_block(
            self._t("upd_auto"), bool(window.cfg.get("auto_update_check", True)), self._t("upd_auto_sub"),
            on_toggle=lambda _value: window._save_settings(silent=True))
        box.addLayout(toggle)
        actions = QtWidgets.QVBoxLayout()
        actions.setSpacing(8)
        window.btn_update_check = QtWidgets.QPushButton(self._t("about_update_check"))
        window.btn_update_check.setCursor(Qt.PointingHandCursor)
        window.btn_update_check.clicked.connect(window._check_for_updates)
        window._lbl_update_status = self._text("", True)
        actions.addWidget(window.btn_update_check)
        actions.addWidget(self._button(
            self._t("about_news"), "zap", lambda: self._show("about_news", "CHANGELOG.md")))
        box.addLayout(actions)
        box.addWidget(window._lbl_update_status)

    def _features(self):
        grid = QtWidgets.QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(16)
        for index, (icon, key) in enumerate(_FEATURES):
            cell = QtWidgets.QHBoxLayout()
            cell.setSpacing(12)
            cell.addWidget(self._icon(icon), 0, Qt.AlignTop)
            column = QtWidgets.QVBoxLayout()
            column.setSpacing(3)
            name = self._text(self._t("about_f_" + key))
            font = name.font()
            font.setBold(True)
            name.setFont(font)
            column.addWidget(name)
            column.addWidget(self._text(self._t("about_f_" + key + "_d"), True))
            column.addStretch()
            cell.addLayout(column, 1)
            grid.addLayout(cell, index // 2, index % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self._card(self._t("about_can")).addLayout(grid)

    def _legal(self):
        box = self._card(self._t("about_info"))
        origin = QtWidgets.QHBoxLayout()
        origin.setSpacing(12)
        origin.addWidget(self._icon("github"), 0, Qt.AlignTop)
        origin.addWidget(self._text(self._t("about_origin_d")), 1)
        box.addLayout(origin)
        privacy = QtWidgets.QHBoxLayout()
        privacy.setSpacing(12)
        privacy.addWidget(self._icon("lock"), 0, Qt.AlignTop)
        privacy.addWidget(self._text(self._t("about_privacy_d")), 1)
        box.addLayout(privacy)
        box.addWidget(self.window_._divider())
        grid = QtWidgets.QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(8)
        portable = wc.STORAGE_MODE == "portable"
        for row, (key, value) in enumerate((
                ("about_origin_k", "Filee, KnifeLemon (Myeonggu Kim)"),
                ("about_dev_k", GITHUB_REPOSITORY.split("/")[0]),
                ("about_license_k", self._t("about_license_v")),
                ("about_target_k", self._t("about_target_v")),
                ("about_mode_k", self._t("about_portable" if portable else "about_installed")))):
            caption = QtWidgets.QLabel(self._t(key))
            caption.setObjectName("MutedText")
            grid.addWidget(caption, row, 0, Qt.AlignTop)
            grid.addWidget(self._text(value), row, 1)
        grid.setColumnStretch(1, 1)
        box.addLayout(grid)
        box.addWidget(self.window_._divider())
        self.links = QtWidgets.QGridLayout()
        self.links.setSpacing(8)
        self.link_buttons = (
            self._button(self._t("about_origin_open"), "github", lambda: open_url(UPSTREAM_URL)),
            self._button(self._t("about_origin_license"), "file",
                         lambda: self._show("about_origin_license", UPSTREAM_LICENSE)),
            self._button(self._t("about_open_license"), "file", lambda: self._show("about_open_license", "LICENSE")),
            self._button(self._t("about_open_notices"), "files",
                         lambda: self._show("about_open_notices", "THIRD_PARTY_NOTICES.md")),
            self._button(self._t("about_source"), "github", lambda: open_url(REPOSITORY_URL)),
            self._button(self._t("about_report"), "alert", lambda: open_url(REPOSITORY_URL + "/issues/new")),
            self._button(self._t("about_copy"), "copy", self._copy))
        self.btn_copy = self.link_buttons[-1]
        self._link_columns = 0
        self._place_links(3)
        box.addLayout(self.links)

    def _place_links(self, columns):
        if columns != self._link_columns:
            self._link_columns = columns
            for index, button in enumerate(self.link_buttons):
                self.links.removeWidget(button)
                self.links.addWidget(button, index // columns, index % columns)

    def resizeEvent(self, event):
        super(AboutPage, self).resizeEvent(event)
        widest = max(button.sizeHint().width() for button in self.link_buttons)
        room = self.width() - 64
        self._place_links(max(1, min(3, (room + 8) // (widest + 8))))

    # --- actions ----------------------------------------------------------
    def _show(self, title_key, file_name):
        DocumentDialog(self._t(title_key), file_name, self._t("about_close"), self.window_).exec_()

    def _copy(self):
        QtWidgets.QApplication.clipboard().setText(system_summary(self.window_.cfg))
        self.btn_copy.setText("  " + self._t("about_copied"))
        QtCore.QTimer.singleShot(1800, lambda: self.btn_copy.setText("  " + self._t("about_copy")))

    def update_palette(self, palette):
        self.version.setStyleSheet(
            "background-color: {accentSoft}; color: {accentStrong}; border-radius: 8px; "
            "padding: 2px 9px; font-weight: bold; font-size: 8.5pt;".format(**palette))
        for widget, name, color, size in self._tinted:
            if isinstance(widget, QtWidgets.QLabel):
                widget.setPixmap(get_svg_pixmap(name, palette[color], size))
            else:
                widget.setIcon(get_svg_icon(name, palette[color], size))
