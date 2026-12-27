# -*- coding: utf-8 -*-
"""Isolated environment for UI tests: never touches the user's real settings."""
import os
import sys
import tempfile
import atexit
import logging

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
DATA = tempfile.TemporaryDirectory(prefix="filee_test_data_")
atexit.register(logging.shutdown)

from PyQt5 import QtWidgets  # noqa: E402
from filee_core import win7_compat as wc  # noqa: E402

wc.DATA_DIR = DATA.name
wc.CONFIG_PATH = os.path.join(DATA.name, "settings.json")
wc.HISTORY_PATH = os.path.join(DATA.name, "history.json")
wc.LOG_PATH = os.path.join(DATA.name, "dropora.log")
wc.STORAGE_WRITABLE = True
app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
