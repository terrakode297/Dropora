# -*- coding: utf-8 -*-
"""
Update flow: a quiet daily check, a card with the release notes, a verified
download, then the installer in silent mode. Python 3.8 compatible.
"""

import datetime
import os
import re
import subprocess
import sys
import tempfile

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt

from . import win7_compat as wc
from .downloads import Cancelled, DownloadError, download, fetch_text
from .i18n import tr
from .icons import get_svg_icon
from .update_checker import APP_VERSION, GITHUB_REPOSITORY, UpdateCheckWorker, compare_versions


def can_self_update():
    """Only a copy placed by the installer can be replaced by the installer."""
    folder = os.path.dirname(os.path.abspath(sys.executable))
    if not getattr(sys, "frozen", False) or wc.STORAGE_MODE == "portable":
        return False
    # Setup numbers its uninstaller: unins001.exe when an older one was left behind.
    return any(re.match(r"unins\d{3}\.exe$", name, re.I) for name in os.listdir(folder))


def release_highlights(notes, limit=6):
    """Bullet points of the release notes as plain text."""
    lines = []
    for line in str(notes or "").splitlines():
        match = re.match(r"^\s*[-*+]\s+(.*\S)", line)
        if match:
            text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", match.group(1))
            lines.append(re.sub(r"[*_`]{1,3}", "", text).strip())
    return lines[:limit], max(0, len(lines) - limit)


def expected_hash(release, fetch=fetch_text):
    """SHA-256 of the setup file, from SHA256SUMS.txt or GitHub's own digest."""
    if release.get("sums_url"):
        for line in fetch(release["sums_url"]).splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[1].lstrip("*") == release["setup_name"] and re.match(r"^[0-9a-fA-F]{64}$", parts[0]):
                return parts[0].lower()
    digest = str(release.get("digest") or "")
    if re.match(r"^sha256:[0-9a-fA-F]{64}$", digest):
        return digest[7:].lower()
    raise DownloadError("nohash")


class SetupDownload(QtCore.QThread):
    progressed = QtCore.pyqtSignal(int)
    done = QtCore.pyqtSignal(str, str)  # path of the verified setup, error code

    def __init__(self, release, parent=None):
        super(SetupDownload, self).__init__(parent)
        self.release = release
        self._stop = False

    def cancel(self):
        self._stop = True

    def run(self):
        last = [-1]

        def report(done, total):
            percent = int(done * 100 / total) if total else 0
            if percent != last[0]:
                last[0] = percent
                self.progressed.emit(percent)

        try:
            target = os.path.join(tempfile.gettempdir(), "Dropora_update_{0}.exe".format(self.release["version"]))
            download(self.release["setup_url"], target, expected_hash(self.release), report,
                     lambda: self._stop, max_bytes=500 << 20)
            self.done.emit(target, "")
        except Cancelled:
            self.done.emit("", "cancelled")
        except DownloadError as exc:
            self.done.emit("", exc.code)
        except Exception as exc:
            wc.LAST_STORAGE_ERROR = str(exc)
            self.done.emit("", "disk")


class UpdateCard(QtWidgets.QWidget):
    """Release card in the bottom right corner."""
    install_requested = QtCore.pyqtSignal()
    skip_requested = QtCore.pyqtSignal()
    cancel_requested = QtCore.pyqtSignal()

    def __init__(self, release, palette, language, self_update=True):
        super(UpdateCard, self).__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self._lang = language
        self.setAttribute(Qt.WA_TranslucentBackground, wc.is_dwm_aero_enabled())
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setWindowTitle("Dropora")
        self.setFixedWidth(384)
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        self.card = QtWidgets.QFrame()
        self.card.setObjectName("UpdateCard")
        self.card.setStyleSheet(
            "QFrame#UpdateCard {{ background-color: {surface}; border: 1px solid {border}; border-radius: 16px; }}"
            "QLabel {{ background: transparent; color: {text}; }}".format(**palette))
        outer.addWidget(self.card)
        lay = QtWidgets.QVBoxLayout(self.card)
        lay.setContentsMargins(18, 16, 14, 16)
        lay.setSpacing(10)

        head = QtWidgets.QHBoxLayout()
        head.setSpacing(12)
        logo = QtWidgets.QLabel()
        pixmap = QtGui.QPixmap(wc.get_resource_path(os.path.join("assets", "filee.png")))
        ratio = self.devicePixelRatioF()
        pixmap = pixmap.scaled(int(42 * ratio), int(42 * ratio), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        pixmap.setDevicePixelRatio(ratio)
        logo.setPixmap(pixmap)
        head.addWidget(logo, 0, Qt.AlignTop)
        titles = QtWidgets.QVBoxLayout()
        titles.setSpacing(2)
        title = QtWidgets.QLabel(tr("upd_title", language).format(release["version"]))
        title.setWordWrap(True)
        title.setFont(QtGui.QFont("Segoe UI", 11, QtGui.QFont.Bold))
        titles.addWidget(title)
        current = QtWidgets.QLabel(tr("upd_current", language).format(APP_VERSION))
        current.setObjectName("MutedText")
        titles.addWidget(current)
        head.addLayout(titles, 1)
        self.btn_close = QtWidgets.QPushButton()
        self.btn_close.setIcon(get_svg_icon("close", palette["textSecondary"], 14))
        self.btn_close.setProperty("compact", True)
        self.btn_close.setFixedSize(30, 30)
        self.btn_close.setAccessibleName(tr("upd_later", language))
        self.btn_close.clicked.connect(self.close)
        head.addWidget(self.btn_close, 0, Qt.AlignTop)
        lay.addLayout(head)

        lines, more = release_highlights(release.get("notes"))
        for line in lines:
            row = QtWidgets.QLabel(line)
            row.setTextFormat(Qt.PlainText)
            row.setWordWrap(True)
            row.setIndent(0)
            bullet = QtWidgets.QHBoxLayout()
            bullet.setSpacing(8)
            dot = QtWidgets.QLabel("•")
            dot.setStyleSheet("color: {0};".format(palette["accent"]))
            bullet.addWidget(dot, 0, Qt.AlignTop)
            bullet.addWidget(row, 1)
            lay.addLayout(bullet)
        if more:
            extra = QtWidgets.QLabel(tr("upd_more", language).format(more))
            extra.setObjectName("MutedText")
            lay.addWidget(extra)

        self.status = QtWidgets.QLabel(tr("upd_info" if self_update else "upd_info_page", language))
        self.status.setObjectName("MutedText")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.bar = QtWidgets.QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        self.bar.hide()
        lay.addWidget(self.bar)

        buttons = QtWidgets.QHBoxLayout()
        buttons.setSpacing(8)
        self.btn_install = QtWidgets.QPushButton("  " + tr("upd_install" if self_update else "upd_open_page", language))
        self.btn_install.setObjectName("PrimaryBtn")
        self.btn_install.setIcon(get_svg_icon("download", palette["onAccent"], 15))
        self.btn_install.clicked.connect(self.install_requested.emit)
        self.btn_later = QtWidgets.QPushButton(tr("upd_later", language))
        self.btn_later.clicked.connect(self._later)
        self.btn_skip = QtWidgets.QPushButton(tr("upd_skip", language))
        self.btn_skip.clicked.connect(self.skip_requested.emit)
        self.btn_skip.setObjectName("LinkBtn")
        for button in (self.btn_install, self.btn_later, self.btn_skip, self.btn_close):
            button.setCursor(Qt.PointingHandCursor)
            button.setFocusPolicy(Qt.TabFocus)
        buttons.addWidget(self.btn_install)
        buttons.addWidget(self.btn_later)
        buttons.addStretch()
        lay.addLayout(buttons)
        lay.addWidget(self.btn_skip, 0, Qt.AlignLeft)
        self._busy = False

    def _later(self):
        if self._busy:
            self.cancel_requested.emit()
        else:
            self.close()

    def set_busy(self, busy):
        self._busy = busy
        self.bar.setVisible(busy)
        self.btn_install.setVisible(not busy)
        self.btn_skip.setVisible(not busy)
        self.btn_close.setVisible(not busy)
        self.btn_later.setText(tr("upd_cancel" if busy else "upd_later", self._lang))
        self.place()

    def set_progress(self, percent):
        self.bar.setValue(percent)
        self.status.setText(tr("upd_downloading", self._lang).format(percent))

    def show_error(self, code):
        self.set_busy(False)
        self.status.setText(tr("dl_" + code, self._lang))
        self.place()

    def place(self):
        self.layout().activate()
        height = self.layout().heightForWidth(self.width()) if self.layout().hasHeightForWidth() else self.sizeHint().height()
        self.resize(self.width(), max(height, self.minimumSizeHint().height()))
        area = QtWidgets.QApplication.primaryScreen().availableGeometry()
        self.move(area.right() - self.width() - 8, area.bottom() - self.height() - 8)

    def showEvent(self, event):
        super(UpdateCard, self).showEvent(event)
        self.place()


class UpdateManager(QtCore.QObject):
    """One per application; the dashboard and the tray share it."""
    checked = QtCore.pyqtSignal(str, str)      # "current" / "available" / "failed", version or message
    settings_changed = QtCore.pyqtSignal(dict)
    quit_requested = QtCore.pyqtSignal()

    def __init__(self, settings, palette, parent=None):
        super(UpdateManager, self).__init__(parent)
        self.settings, self.palette = settings, palette  # callables, so changes are seen
        self.release = None
        self.card = None
        self._worker = None
        self._download = None
        self._manual = False

    def check(self, manual=False):
        if self._worker is not None and self._worker.isRunning():
            self._manual = self._manual or manual
            return
        self._manual = manual
        repository = str(self.settings().get("update_github_repo") or GITHUB_REPOSITORY)
        self._worker = UpdateCheckWorker(repository, self)
        self._worker.completed.connect(self._on_release)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def check_daily(self):
        settings = self.settings()
        today = datetime.date.today().isoformat()
        if settings.get("auto_update_check", True) and settings.get("last_update_check") != today:
            self.check()

    def _on_failed(self, message):
        # A failed background check stays quiet and is retried later.
        self.checked.emit("failed" if self._manual else "", message)

    def _on_release(self, release):
        self.settings_changed.emit({"last_update_check": datetime.date.today().isoformat()})
        version = release["version"]
        if compare_versions(version, APP_VERSION) <= 0:
            self.release = None
            self.checked.emit("current", version)
            return
        self.release = release
        self.checked.emit("available", version)
        if self._manual or self.settings().get("skipped_update") != version:
            self.show_card()

    def show_card(self):
        if self.release is None:
            return
        if self.card is not None:
            self.card.raise_()
            self.card.show()
            return
        direct = can_self_update() and bool(self.release.get("setup_url"))
        self.card = UpdateCard(self.release, self.palette(), self.settings().get("language", "id"), direct)
        self.card.install_requested.connect(self._install if direct else self._open_page)
        self.card.skip_requested.connect(self._skip)
        self.card.cancel_requested.connect(self._cancel)
        self.card.show()

    def close_card(self):
        if self.card is not None:
            self.card.hide()
            self.card.deleteLater()
            self.card = None

    def _open_page(self):
        QtGui.QDesktopServices.openUrl(QtCore.QUrl(self.release["release_url"]))
        self.close_card()

    def _skip(self):
        self.settings_changed.emit({"skipped_update": self.release["version"]})
        self.close_card()

    def _cancel(self):
        if self._download is not None:
            self._download.cancel()

    def _install(self):
        self.card.set_busy(True)
        self.card.set_progress(0)
        self._download = SetupDownload(self.release, self)
        self._download.progressed.connect(self.card.set_progress)
        self._download.done.connect(self._on_downloaded)
        self._download.start()

    def _on_downloaded(self, path, error):
        if self.card is None:
            return
        if error:
            self.card.show_error(error)
            return
        try:
            # The options were chosen earlier, so the installer leaves them alone.
            subprocess.Popen([path, "/SILENT", "/NORESTART", "/UPDATE",
                              "/MERGETASKS=!desktopicon,!contextmenu,!startup"], close_fds=True)
        except OSError:
            self.card.show_error("start")
            return
        self.close_card()
        self.quit_requested.emit()

    def stop(self):
        self._cancel()
        for worker in (self._worker, self._download):
            if worker is not None and worker.isRunning():
                worker.wait(1500)
