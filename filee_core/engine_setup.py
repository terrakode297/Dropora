# -*- coding: utf-8 -*-
"""
Optional engines Dropora can fetch by itself. Each build is pinned to an exact
version and SHA-256, chosen for the Windows version in use. Engines live in the
user data folder, so no administrator rights are needed. Python 3.8 compatible.
"""

import collections
import hashlib
import os
import re
import shutil
import subprocess
import tarfile
import zipfile

from PyQt5 import QtCore

from . import win7_compat as wc
from .downloads import Cancelled, DownloadError, download
from .logging_utils import get_logger
from .system_check import judge, read_system

Build = collections.namedtuple("Build", "min_windows version url sha256 download_mb disk_mb")

# Windows builds by gyan.dev, linked from ffmpeg.org. 7.1.1 needs nothing newer
# than Windows 7; both hashes were computed from the published release files.
_FFMPEG = "https://github.com/GyanD/codexffmpeg/releases/download/{0}/ffmpeg-{0}-essentials_build.zip"
FFMPEG_BUILDS = (
    Build((10, 0), "8.1", _FFMPEG.format("8.1"),
          "8748283d821613d930b0e7be685aaa9df4ca6f0ad4d0c42fd02622b3623463c6", 104, 97),
    Build((6, 1), "7.1.1", _FFMPEG.format("7.1.1"),
          "04861d3339c5ebe38b56c19a15cf2c0cc97f5de4fa8910e4d47e5e6404e4a2d4", 88, 84),
)
_CONDA = "https://conda.anaconda.org/conda-forge/win-64/"
GHOSTSCRIPT_BUILDS = (
    Build((6, 1), "10.08.0", _CONDA + "ghostscript-10.08.0-hac47afa_0.conda",
          "512be9413c58b0ad3a2cd95a63eaea73cbe32d9a6b9170c848bf825694a4adb0", 19, 41),
)
# Windows 7 and 8 get the older series, whose own requirements still fit them.
PANDOC_BUILDS = (
    Build((10, 0), "3.15", _CONDA + "pandoc-3.15-h57928b3_0.conda",
          "37eea1533a36d28498909cbd714a10c4b1a182a787c30bd6217417cf47d8f323", 28, 240),
    Build((6, 1), "2.19.2", _CONDA + "pandoc-2.19.2-h57928b3_1.tar.bz2",
          "0ccc0886daef25386709c768938a57242efd13a36af4b7c7575746d2f06c714c", 19, 117),
)
EXIFTOOL_BUILDS = (
    Build((6, 1), "13.69", "https://registry.npmjs.org/exiftool-vendored.exe/-/exiftool-vendored.exe-13.69.0.tgz",
          "b8317e9229eb48911d2eaf2fe56acac3bdd9c51cd08413c7c3078a5bb01bb663", 12, 35),
)

LIBREOFFICE_PAGE = "https://www.libreoffice.org/download/download-libreoffice/"
# 25.2 is the last series that runs on Windows 7 and 8.
LIBREOFFICE_OLD_PAGE = "https://downloadarchive.documentfoundation.org/libreoffice/old/"


# exe: program inside the engine folder. keep: which archive members to unpack, and where the
# engine folder starts in their path. check: arguments and a word its answer must contain.
Engine = collections.namedtuple("Engine", "key builds exe keep check")
ENGINES = collections.OrderedDict((engine.key, engine) for engine in (
    Engine("ffmpeg", FFMPEG_BUILDS, "ffmpeg.exe",
           re.compile(r"^[^/]+/(?:bin/(?=ffmpeg\.exe$)|(?=LICENSE$))"), (("-version",), b"ffmpeg version")),
    Engine("ghostscript", GHOSTSCRIPT_BUILDS, "gswin64c.exe",
           re.compile(r"^(?:Library/bin/(?=gswin64c\.exe$|gsdll64\.dll$)|info/licenses/)"),
           (("--version",), b"10.")),
    Engine("pandoc", PANDOC_BUILDS, "pandoc.exe",
           re.compile(r"^(?:(?:Library/)?bin/(?=pandoc\.exe$)|info/licenses/)"), (("--version",), b"pandoc")),
    Engine("exiftool", EXIFTOOL_BUILDS, "exiftool.exe", re.compile(r"^package/bin/"), (("-ver",), b"13.")),
))


def engine_dir(name):
    return os.path.join(wc.DATA_DIR, "engines", name)


def pick_build(key, system):
    """The newest build made for this version of Windows."""
    builds = ENGINES[key].builds
    version = system.windows[:2] if system.windows else (10, 0)
    return next((build for build in builds if tuple(version) >= build.min_windows), builds[-1])


def ffmpeg_build(system):
    return pick_build("ffmpeg", system)


def engine_verdict(key, system):
    from .features import find, verdict
    return verdict(find(key), system)


def ffmpeg_verdict(system):
    return engine_verdict("ffmpeg", system)


def libreoffice_page(system):
    """(address, needs an older series)"""
    old = bool(system.windows) and tuple(system.windows[:2]) < (10, 0)
    return (LIBREOFFICE_OLD_PAGE if old else LIBREOFFICE_PAGE), old


def libreoffice_verdict(system):
    return judge(system, (6, 1), 1.5, 4)


def installed(key):
    """Path of an engine Dropora installed, or an empty string."""
    path = os.path.join(engine_dir(key), ENGINES[key].exe)
    return path if os.path.isfile(path) else ""


def installed_ffmpeg():
    return installed("ffmpeg")


def _runs(path, check=ENGINES["ffmpeg"].check):
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        result = subprocess.run([path] + list(check[0]), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=90, creationflags=flags)
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0 and check[1] in result.stdout


def _members(archive, url):
    """Yields (name, file object) for .zip, .tgz, .tar.bz2 and conda packages."""
    if url.endswith(".zip"):
        with zipfile.ZipFile(archive) as source:
            for name in source.namelist():
                if not name.endswith("/"):
                    with source.open(name) as data:
                        yield name, data
    elif url.endswith(".conda"):
        # A zip of two Zstandard-compressed tar files: the package and its licenses.
        import pyzstd
        with zipfile.ZipFile(archive) as source:
            for part in source.namelist():
                if part.endswith(".tar.zst"):
                    with source.open(part) as packed, pyzstd.ZstdFile(packed) as plain, \
                            tarfile.open(fileobj=plain, mode="r|") as tar:
                        for member in tar:
                            if member.isfile():
                                yield member.name, tar.extractfile(member)
    else:
        with tarfile.open(archive, "r:*") as tar:
            for member in tar:
                if member.isfile():
                    yield member.name, tar.extractfile(member)


def _unpack(engine, archive, url, folder):
    for name, data in _members(archive, url):
        start = engine.keep.match(name)
        relative = name[start.end():] if start else ""
        if not relative or ".." in relative.split("/") or ":" in relative or relative.startswith("/"):
            continue
        target = os.path.join(folder, *relative.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as out:
            shutil.copyfileobj(data, out, 1 << 20)


def match_offline_file(key, path, system):
    """The known build a downloaded file is, checked by its content; None when it is something else."""
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
    version = tuple(system.windows[:2]) if system.windows else (10, 0)
    return next((build for build in ENGINES[key].builds
                 if build.sha256 == digest.hexdigest() and version >= build.min_windows), None)


def install_engine(key, build, progress=None, cancelled=None, runs=None, offline=""):
    """Downloads (or takes the given file), verifies, unpacks and starts an engine once before it is used."""
    engine = ENGINES[key]
    runs = runs or (lambda path: _runs(path, engine.check))
    target = engine_dir(key)
    staging = "{0}.new_{1}".format(target, os.getpid())
    archive = offline or os.path.join(staging, "download")
    shutil.rmtree(staging, ignore_errors=True)
    os.makedirs(staging)
    try:
        if not offline:
            download(build.url, archive, build.sha256, progress, cancelled, max_bytes=300 << 20)
        try:
            _unpack(engine, archive, build.url, staging)
        except (OSError, EOFError, zipfile.BadZipFile, tarfile.TarError) as exc:
            raise DownloadError("disk", str(exc))
        if not offline:
            os.remove(archive)
        if cancelled is not None and cancelled():
            raise Cancelled()
        if not runs(os.path.join(staging, engine.exe)):
            raise DownloadError("run")
        shutil.rmtree(target, ignore_errors=True)
        try:
            os.rename(staging, target)
        except OSError as exc:
            raise DownloadError("disk", str(exc))
        return installed(key)
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def install_ffmpeg(build, progress=None, cancelled=None, runs=_runs):
    return install_engine("ffmpeg", build, progress, cancelled, runs)


def remove(key):
    shutil.rmtree(engine_dir(key), ignore_errors=True)
    return not installed(key)


def remove_ffmpeg():
    return remove("ffmpeg")


class EngineWorker(QtCore.QThread):
    progressed = QtCore.pyqtSignal(int, int)
    done = QtCore.pyqtSignal(str, str)  # error code ("" = installed, "cancelled"), detail

    def __init__(self, key, build, offline="", parent=None):
        super(EngineWorker, self).__init__(parent)
        self.key = key
        self.build = build
        self.offline = offline
        self._stop = False
        self._last = -1

    def cancel(self):
        self._stop = True

    def _report(self, done, total):
        percent = int(done * 100 / (total or self.build.download_mb * (1 << 20)))
        if percent != self._last:
            self._last = percent
            self.progressed.emit(min(100, percent), done >> 20)

    def run(self):
        try:
            install_engine(self.key, self.build, self._report, lambda: self._stop, offline=self.offline)
            self.done.emit("", "")
        except Cancelled:
            self.done.emit("cancelled", "")
        except DownloadError as exc:
            self.done.emit(exc.code, exc.detail)
        except Exception as exc:  # shown to the user, never swallowed
            self.done.emit("disk", str(exc))


class EngineManager(QtCore.QObject):
    """Installs engines one after another; the engines page and the first start share it."""

    changed = QtCore.pyqtSignal()
    progressed = QtCore.pyqtSignal(str)
    finished = QtCore.pyqtSignal(str, str)  # key, error code

    def __init__(self):
        super(EngineManager, self).__init__()
        self.waiting = []  # (key, offline file)
        self.errors = {}
        self.state = (0, 0)
        self.worker = None

    def busy(self, key):
        return key == self.running() or any(key == item[0] for item in self.waiting)

    def running(self):
        return self.worker.key if self.worker is not None else ""

    def add(self, key, offline=""):
        if not self.busy(key):
            self.errors.pop(key, None)
            self.waiting.append((key, offline))
            self._next()
            self.changed.emit()

    def cancel(self, key):
        self.waiting = [item for item in self.waiting if item[0] != key]
        if key == self.running():
            self.worker.cancel()
        self.changed.emit()

    def _next(self):
        if self.worker is not None or not self.waiting:
            return
        key, offline = self.waiting.pop(0)
        system = read_system()
        build = pick_build(key, system)
        if offline:
            build = match_offline_file(key, offline, system)
            if build is None:
                self.errors[key] = "file"
                self.finished.emit(key, "file")
                self._next()
                return
        self.state = (0, 0)
        self.worker = EngineWorker(key, build, offline)
        self.worker.progressed.connect(self._on_progress)
        self.worker.done.connect(self._on_done)
        self.worker.start()

    def _on_progress(self, percent, megabytes):
        self.state = (percent, megabytes)
        self.progressed.emit(self.running())

    def _on_done(self, error, detail):
        worker, self.worker = self.worker, None
        worker.wait(2000)
        if error:
            self.errors[worker.key] = error
            if error != "cancelled":
                get_logger().warning("%s setup failed: %s %s", worker.key, error, detail)
        self.finished.emit(worker.key, error)
        self._next()
        self.changed.emit()

    def stop(self):
        self.waiting = []
        if self.worker is not None:
            self.worker.cancel()
            self.worker.wait(5000)


_manager = None


def manager():
    global _manager
    if _manager is None:
        _manager = EngineManager()
    return _manager


def stop_worker():
    if _manager is not None:
        _manager.stop()
