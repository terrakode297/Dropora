# -*- coding: utf-8 -*-
"""
Reads what this computer can handle and judges optional features against it.
Everything stays on the computer; nothing is sent anywhere. Python 3.8 compatible.
"""

import collections
import os
import shutil
import sys

from . import win7_compat as wc

OK, SLOW, NO = "ok", "slow", "no"

System = collections.namedtuple("System", "windows service_pack x64 ram_gb cores disk_free_gb")
# windows: (major, minor, build), or None on another platform
Verdict = collections.namedtuple("Verdict", "level reason value")


def _windows_version():
    if not wc.IS_WINDOWS:
        return None, 0
    info = sys.getwindowsversion()
    # platform_version is the real version even without a matching manifest entry.
    return tuple(getattr(info, "platform_version", None) or info[:3]), info.service_pack_major


def read_system(folder=None):
    """Collects the facts; an unknown value is None and never blocks a feature."""
    ram = cores = free = None
    try:
        import psutil
        ram = psutil.virtual_memory().total / float(1 << 30)
    except (ImportError, OSError):
        pass
    cores = os.cpu_count()
    try:
        free = shutil.disk_usage(folder or wc.DATA_DIR).free / float(1 << 30)
    except OSError:
        pass
    version, service_pack = _windows_version()
    return System(version, service_pack, sys.maxsize > 2 ** 32, ram, cores, free)


def windows_name(system):
    if system.windows is None:
        return "Linux/macOS"
    major, minor, build = system.windows
    if (major, minor) == (10, 0):
        return "Windows 11" if build >= 22000 else "Windows 10"
    name = {(6, 1): "Windows 7", (6, 2): "Windows 8", (6, 3): "Windows 8.1"}.get(
        (major, minor), "Windows {0}.{1}".format(major, minor))
    return name + (" SP{0}".format(system.service_pack) if system.service_pack else "")


def tier(system):
    """light, medium or full: which optional features to recommend."""
    if system.ram_gb is None:
        return "medium"
    # A "4 GB" computer reports a little less, because hardware reserves some.
    if system.ram_gb < 3.6 or (system.cores or 2) < 2:
        return "light"
    return "medium" if system.ram_gb < 7.6 or (system.cores or 4) < 4 else "full"


def judge(system, min_windows=(6, 1), disk_gb=0.0, comfortable_ram_gb=0.0, min_ram_gb=0.0, comfortable_cores=0):
    """Can this computer use a feature, and if not, why? RAM is meant as sold; hardware reserves up to a tenth."""
    if system.windows is not None and tuple(system.windows[:2]) < tuple(min_windows):
        return Verdict(NO, "windows", "Windows 10" if min_windows >= (10, 0) else "Windows 7 SP1")
    if system.ram_gb is not None and system.ram_gb < min_ram_gb * 0.9:
        return Verdict(NO, "ram_min", "{0:.0f} GB".format(min_ram_gb))
    if system.disk_free_gb is not None and system.disk_free_gb < disk_gb:
        return Verdict(NO, "disk", "{0:.1f} GB".format(disk_gb))
    if system.cores and system.cores < comfortable_cores:
        return Verdict(SLOW, "cpu", str(comfortable_cores))
    if system.ram_gb is not None and system.ram_gb < comfortable_ram_gb * 0.9:
        return Verdict(SLOW, "ram", "{0:.0f} GB".format(comfortable_ram_gb))
    return Verdict(OK, "", "")
