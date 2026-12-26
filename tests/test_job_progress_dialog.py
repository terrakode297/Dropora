# -*- coding: utf-8 -*-
import os
import sys
import time
import unittest

from PyQt5 import QtCore, QtWidgets
from PyQt5.QtTest import QTest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from filee_core.donut_menu import FloatingBadgeWidget
from filee_core import donut_style
from filee_core.job_ring import RINGS, JobRing


class JobRingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def ring(self, still=False, group="modern", **more):
        ring = JobRing({"group": group}, **more)
        ring.set_look({"group": group}, "id", still, "arc")
        self.addCleanup(ring.hide)
        return ring

    def wait(self, condition, seconds=5.0):
        end = time.monotonic() + seconds
        while not condition() and time.monotonic() < end:
            self.app.processEvents()
            QtCore.QThread.msleep(5)
        self.assertTrue(condition())

    def test_runs_to_a_check_mark_and_leaves_by_itself(self):
        for still in (False, True):
            ring = self.ring(still)
            ring.begin(2, QtCore.QPoint(300, 300))
            self.assertTrue(ring.isVisible())
            self.assertEqual(ring.geometry().center(), QtCore.QPoint(299, 299) if ring.width() % 2 == 0 else QtCore.QPoint(300, 300))
            ring.update_progress(61)
            ring.update_progress(40)
            self.assertEqual(ring.value, 61)
            ring.finish(True)
            self.wait(lambda: ring.state == "success")
            self.assertEqual(ring._shown, 100.0)
            self.wait(lambda: not ring.isVisible())
            self.assertFalse(ring._timer.isActive())

    def test_failure_and_cancel_have_their_own_mark(self):
        ring = self.ring()
        for cancelled, state in ((False, "failed"), (True, "cancelled")):
            ring.begin(1, QtCore.QPoint(300, 300))
            ring.finish(False, cancelled=cancelled)
            self.assertEqual(ring.state, state)
            ring.grab()

    def test_click_cancels_once_but_not_by_accident(self):
        calls = []
        ring = self.ring(cancel_callback=lambda: calls.append(True))
        ring.begin(1, QtCore.QPoint(300, 300))
        QTest.mouseClick(ring, QtCore.Qt.LeftButton)
        self.assertEqual(calls, [])
        ring._armed_at = 0.0
        QTest.mouseClick(ring, QtCore.Qt.LeftButton, pos=QtCore.QPoint(3, 3))
        self.assertEqual(calls, [])
        QTest.mouseClick(ring, QtCore.Qt.LeftButton)
        QTest.mouseClick(ring, QtCore.Qt.LeftButton)
        self.assertEqual(calls, [True])

    def test_new_job_while_the_old_result_is_leaving(self):
        ring = self.ring()
        ring.begin(1, QtCore.QPoint(300, 300))
        ring.finish(False)
        ring._leave()
        ring.begin(1, QtCore.QPoint(300, 300))
        for _step in range(60):
            self.app.processEvents()
            QtCore.QThread.msleep(5)
        self.assertEqual((ring.state, ring.isVisible(), ring._opacity), ("working", True, 1.0))

    def test_moves_aside_for_a_dialog(self):
        ring = self.ring()
        ring.begin(1, QtCore.QPoint(300, 300))
        modal = QtWidgets.QDialog()
        QtCore.QTimer.singleShot(900, modal.accept)
        modal.exec_()
        area = QtWidgets.QApplication.primaryScreen().availableGeometry()
        self.assertGreater(ring.x(), area.right() - ring.width() - 20)
        self.assertEqual(ring.state, "working")

    def test_every_look_has_a_ring(self):
        self.assertEqual(set(RINGS), set(donut_style.LOOKS))
        for group in donut_style.OF_GROUP:
            ring = self.ring(group=group)
            ring.begin(3, QtCore.QPoint(300, 300))
            for share in (0, 1, 50, 99.9, 100):
                ring._shown = float(share)
                self.assertFalse(ring.grab().isNull())
            ring.hide()

    def test_circular_badge_finishes_at_100_and_shows_result(self):
        badge = FloatingBadgeWidget({})
        badge.set_progress(True, 63)
        self.assertTrue(badge.busy)
        self.assertFalse(badge.completed)
        self.assertEqual(badge.pct, 63)

        badge.set_result(True)
        self.assertFalse(badge.busy)
        self.assertTrue(badge.completed)
        self.assertTrue(badge.success)
        self.assertEqual(badge.pct, 100)

        badge.set_progress(True, 5)
        self.assertFalse(badge.completed)
        self.assertFalse(badge.success)
        badge.set_result(False)
        self.assertTrue(badge.completed)
        self.assertFalse(badge.success)


if __name__ == "__main__":
    unittest.main()
