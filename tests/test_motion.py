# -*- coding: utf-8 -*-
"""Theme animation, page transitions, quick actions and theme gallery."""
import os
import tempfile
import time
import unittest
from unittest.mock import patch

from _common import app, wc
from PIL import Image
from PyQt5 import QtCore, QtGui, QtTest, QtWidgets
from filee_core import glass, main_window as mw, motion, theme_tokens as tokens
import filee_win7


class MotionTests(unittest.TestCase):
    def setUp(self):
        self.cfg = dict(wc.DEFAULT_CONFIG)
        for name in ("set_autostart_enabled", "is_autostart_enabled"):
            mocked = patch.object(mw, name, return_value=False)
            mocked.start()
            self.addCleanup(mocked.stop)

    def window(self, **changes):
        cfg = dict(self.cfg, **changes)
        window = mw.MainDashboardWindow(cfg, [], wc.load_palette(cfg))
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.hide)
        window.show()
        window.activateWindow()
        for _ in range(5):
            app.processEvents()
        return window

    def test_every_theme_names_a_real_effect_and_transition(self):
        used = set()
        for name, _title, _desc, _group in tokens.list_themes():
            spec = wc.load_theme_palette(name, "dark")["motion"]
            self.assertIn(spec["effect"], motion.EFFECTS, name)
            self.assertIn(spec["transition"], motion.TRANSITIONS, name)
            used.add(spec["effect"])
        self.assertEqual(used, set(motion.EFFECTS))
        for effect in motion.EFFECTS:
            self.assertTrue(effect in ("none", "drift") or hasattr(motion.Scene, "_" + effect), effect)

    def test_effects_move_and_keep_text_readable(self):
        """Render real frames and measure the page's text against the pixels behind it."""
        for name, _title, _desc, _group in tokens.list_themes():
            for mode in ("light", "dark"):
                pal = tokens.apply_glass(wc.load_theme_palette(name, mode))
                if pal["motion"]["effect"] == "none":
                    continue
                root = glass.AmbientWidget()
                root.resize(320, 220)
                root.set_theme(pal, True)
                frames = []
                for step in (0.2, 1.1, 2.7):
                    root.advance(step)
                    image = QtGui.QImage(320, 220, QtGui.QImage.Format_RGB32)
                    painter = QtGui.QPainter(image)
                    root.paint_backdrop(painter)
                    painter.end()
                    frames.append(image)
                self.assertNotEqual(frames[0], frames[1], (name, mode))
                worst = {"text": 99.0, "textSecondary": 99.0}
                for image in frames:
                    colors = {image.pixel(x, y) & 0xFFFFFF for x in range(0, 320, 4) for y in range(0, 220, 4)}
                    for color in colors:
                        for key in worst:
                            worst[key] = min(worst[key], wc.contrast_ratio(pal[key], "#{:06X}".format(color)))
                self.assertGreaterEqual(worst["text"], 4.5, (name, mode))
                # Overlapping shapes may briefly add up, never below large-text AA.
                self.assertGreaterEqual(worst["textSecondary"], 4.5, (name, mode))

    def test_animation_runs_only_when_useful(self):
        window = self.window(theme_file="sakura.json")
        root = window._ambient
        with patch.object(type(window), "isActiveWindow", return_value=True):
            root.sync()
            self.assertTrue(root.clock.is_running())
            root.set_paused(True)
            self.assertFalse(root.clock.is_running(), "A running job gets the CPU")
            root.set_paused(False)
            self.assertTrue(root.clock.is_running())
        with patch.object(type(window), "isActiveWindow", return_value=False):
            root.sync()
            self.assertFalse(root.clock.is_running())
        for off in ({"performance_mode": True}, {"ambient_motion": False}, {"reduce_animations": True}):
            self.assertFalse(self.window(theme_file="sakura.json", **off)._ambient.enabled, off)

    def test_slow_pc_steps_down_and_then_stops(self):
        root = glass.AmbientWidget()
        clock = root.clock
        clock.set_running(True)
        for expected in (1, 2):
            for _ in range(10):
                clock.note_gap(1000)
            self.assertEqual(clock.level, expected)
        for _ in range(10):
            clock.note_gap(1000)
        self.assertTrue(clock.stopped_slow)
        clock.set_running(True)
        self.assertFalse(clock.is_running())

    def test_every_transition_ends_cleanly(self):
        window = self.window()
        for style in motion.TRANSITIONS:
            window.palette["motion"]["transition"] = style
            for page in (5, 0):
                window._switch_page(page)
                self.assertEqual(window.stack.currentIndex(), page)
                self.assertTrue(window._page_overlay.isVisible(), style)
                window._page_overlay.grab()
                deadline = time.time() + 3
                while window._page_overlay.isVisible() and time.time() < deadline:
                    app.processEvents(QtCore.QEventLoop.AllEvents, 20)
                self.assertFalse(window._page_overlay.isVisible(), style)
        still = self.window(reduce_animations=True)
        still._switch_page(5)
        self.assertFalse(still._page_overlay.isVisible())

    def test_navigation_highlight_follows_the_active_page(self):
        window = self.window(reduce_animations=True)
        for button, (_label, page, _icon) in zip(window._nav_btns, window._nav_items):
            window._switch_page(page)
            self.assertEqual(window._nav_pill.geometry(), button.geometry())
        window._apply_nav_collapsed_state(True, animate=False)
        app.processEvents()
        self.assertEqual(window._nav_pill.geometry(), window._nav_pill.target.geometry())

    def test_theme_search_category_and_random(self):
        window = self.window()
        window._switch_page(5)

        def shown():
            return [name for name, card in window._theme_cards.items() if not card.isHidden()]

        window._ed_theme_search.setText("windows 7")
        self.assertIn("os_windows7.json", shown())
        self.assertNotIn("sakura.json", shown())
        window._ed_theme_search.setText("tidak ada tema ini")
        self.assertEqual(shown(), [])
        self.assertFalse(window._lbl_no_theme.isHidden())
        window._ed_theme_search.clear()
        window._cb_theme_group.setCurrentIndex(window._cb_theme_group.findData("anime"))
        self.assertGreaterEqual(len(shown()), 8)
        self.assertTrue(all(name.startswith("anime_") for name in shown()))
        window._cb_theme_group.setCurrentIndex(0)
        before = window.cb_theme.currentText()
        window._random_theme()
        self.assertNotEqual(window.cb_theme.currentText(), before)
        deadline = time.time() + 10
        while window._preview_todo and time.time() < deadline:
            app.processEvents(QtCore.QEventLoop.AllEvents, 20)
        self.assertTrue(all(not card.icon().isNull() for card in window._theme_cards.values()))

    def test_quick_action_checks_files_before_running(self):
        with tempfile.TemporaryDirectory() as folder:
            photo = os.path.join(folder, "a.png")
            Image.new("RGB", (20, 20)).save(photo)
            text = os.path.join(folder, "a.txt")
            open(text, "w").close()
            controller = filee_win7.FileeApplicationController.__new__(filee_win7.FileeApplicationController)
            controller.cfg, controller.dashboard = self.cfg, None
            ran = []
            controller._handle_action = lambda files, action: ran.append((files, action))
            with patch.object(QtWidgets.QMessageBox, "information") as message, \
                    patch.object(QtWidgets.QFileDialog, "getOpenFileNames", return_value=([photo], "")):
                controller._quick_action("tool_crop", [])
                self.assertEqual(ran, [([photo], "tool_crop")])
                controller._quick_action("tool_crop", [text])
                controller._quick_action("pdf_merge_order", [photo])
                self.assertEqual(message.call_count, 2)
                self.assertEqual(len(ran), 1)
                controller._quick_action("filee_connect", [text])
                self.assertEqual(ran[-1], ([text], "filee_connect"))


class IconTests(unittest.TestCase):
    def test_every_icon_draws_and_is_distinct(self):
        from filee_core import icons
        seen = {}
        for name in list(icons._SVG_SHAPES) + list(icons._SVG_FILLED):
            image = icons.get_svg_pixmap(name, "#FF0000", 24).toImage()
            drawn = bytes(bytearray(image.pixelColor(x, y).alpha() for y in range(image.height())
                                    for x in range(image.width())))
            self.assertTrue(any(drawn), name)
            seen.setdefault(drawn, set()).add(name)
        shared = [names for names in seen.values() if len(names) > 1]
        self.assertEqual(shared, [{"tune", "sliders"}])

    def test_donut_categories_use_known_icons(self):
        from filee_core import icons, profiles
        self.assertTrue(set(profiles._CHAPTER_ICONS.values()) <= set(icons._SVG_SHAPES))


if __name__ == "__main__":
    unittest.main()
