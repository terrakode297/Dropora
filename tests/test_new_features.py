# -*- coding: utf-8 -*-
"""Themes, presets, queue, history, date shifting and controller integration."""
import datetime
import json
import os
import shutil
import tempfile
import unittest
from unittest.mock import patch

from _common import app, wc
from PIL import Image
from PyQt5 import QtCore, QtGui, QtTest, QtWidgets
from filee_core import date_shift, glass, main_window as mw, presets, theme_tokens as tokens
import filee_win7


def wait_until(condition, timeout=20000):
    timer = QtCore.QElapsedTimer()
    timer.start()
    while not condition():
        if timer.elapsed() > timeout:
            raise AssertionError("Timed out")
        app.processEvents(QtCore.QEventLoop.AllEvents, 50)


class FeatureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.dir = self.temp.name
        self.cfg = dict(wc.DEFAULT_CONFIG)
        for name in ("set_autostart_enabled", "is_autostart_enabled"):
            mocked = patch.object(mw, name, return_value=False)
            mocked.start()
            self.addCleanup(mocked.stop)

    def tearDown(self):
        for name in ("presets.json", "theme.json", "settings.json"):
            path = os.path.join(wc.DATA_DIR, name)
            if os.path.exists(path):
                os.remove(path)
        app.processEvents()
        self.temp.cleanup()

    def image(self, name, size=(800, 600), **save):
        path = os.path.join(self.dir, name)
        Image.new("RGB", size, (90, 140, 200)).save(path, **save)
        return path

    def test_building_the_dashboard_opens_no_stray_windows(self):
        opened = []

        class Watcher(QtCore.QObject):
            def eventFilter(self, watched, event):
                if event.type() == QtCore.QEvent.Show and isinstance(watched, QtWidgets.QWidget) and watched.isWindow():
                    opened.append(type(watched).__name__)
                return False

        watcher = Watcher()
        app.installEventFilter(watcher)
        self.addCleanup(app.removeEventFilter, watcher)
        window = mw.MainDashboardWindow(self.cfg, [], wc.load_palette(self.cfg))
        self.assertEqual(opened, [])
        window.deleteLater()

    # --- themes -------------------------------------------------------------
    def test_every_theme_is_readable_in_both_modes_and_at_every_opacity(self):
        themes = tokens.list_themes()
        self.assertGreaterEqual(len(themes), 66)
        for name, _title, _desc, _group in themes:
            for mode in ("light", "dark"):
                raw = wc.load_theme_palette(name, mode)
                for opacity in (50, 72, 100):
                    pal = tokens.apply_glass(raw, opacity=opacity)
                    solid = [pal["page"], pal["surface"], pal["surfaceAlt"]]
                    backs, panels = [], []
                    if pal["glass"]:
                        backs = list(tokens.ambient_extremes(pal))
                        panels = [tokens.mix(pal["panel"], color, pal["panelAlpha"]) for color in backs]
                    for key in ("text", "textSecondary", "danger", "success", "warning"):
                        extra = backs if key in ("text", "textSecondary", "danger") else []
                        for back in solid + panels + extra:
                            self.assertGreaterEqual(wc.contrast_ratio(pal[key], back), 4.5, (name, mode, opacity, key, back))
                resolved = tokens.resolve_tokens(tokens.apply_glass(raw))
                self.assertGreaterEqual(wc.contrast_ratio(resolved["accentText"], resolved["accentSoft"]), 4.5, (name, mode))
                self.assertGreaterEqual(wc.contrast_ratio(resolved["onAccent"], resolved["accent"]), 4.5, (name, mode))
                self.assertGreaterEqual(wc.contrast_ratio(resolved["focus"], resolved["surface"]), 3.0, (name, mode))

    def test_performance_mode_uses_solid_surfaces(self):
        solid = wc.load_palette(dict(self.cfg, performance_mode=True))
        self.assertFalse(solid["glass"])
        self.assertEqual(tokens.resolve_tokens(solid)["cardBg"], solid["surface"])
        self.assertIn("rgba", tokens.resolve_tokens(wc.load_palette(self.cfg))["cardBg"])
        self.assertEqual(QtGui.QColor(glass.ambient_image(solid).pixel(3, 3)).name().upper(), solid["page"].upper())

    def test_user_theme_file_in_filee_format(self):
        with open(os.path.join(wc.DATA_DIR, "theme.json"), "w") as stream:
            json.dump({"dark": {"page": "#101820", "surface": "#18222C", "border": "#1CFFFFFF", "text": "bukan warna"}}, stream)
        self.assertIn("theme.json", [entry[0] for entry in tokens.list_themes()])
        pal = wc.load_theme_palette("theme.json", "dark")
        self.assertEqual((pal["page"], pal["surface"]), ("#101820", "#18222C"))
        self.assertRegex(pal["border"], "^#[0-9A-F]{6}$")
        self.assertGreaterEqual(wc.contrast_ratio(pal["text"], pal["page"]), 4.5)

    def test_theme_choice_is_saved(self):
        window = mw.MainDashboardWindow(self.cfg, [], wc.load_palette(self.cfg))
        saved = []
        window.settings_saved.connect(saved.append)
        window._theme_cards["cyberpunk.json"].click()
        self.assertEqual(saved[-1]["theme_file"], "cyberpunk.json")
        self.assertTrue(wc.save_config(saved[-1]))
        self.assertEqual(wc.load_config()["theme_file"], "cyberpunk.json")
        window.deleteLater()

    # --- date shifting --------------------------------------------------------
    def test_shift_dates_is_lossless_and_changes_only_dates(self):
        exif = Image.Exif()
        exif[306] = "2026:12:31 23:30:00"
        exif[271] = "Kamera"
        exif.get_ifd(0x8769)[0x9003] = "2026:12:31 23:30:00"
        source = self.image("a.jpg", exif=exif)
        self.assertEqual(date_shift.taken_date(source), datetime.datetime(2026, 12, 31, 23, 30))
        output = date_shift.shift_file(source, datetime.timedelta(hours=1), self.cfg)
        with open(source, "rb") as a, open(output, "rb") as b:
            before, after = a.read(), b.read()
        self.assertEqual(len(before), len(after))
        self.assertEqual(after.count(b"2027:01:01 00:30:00"), before.count(b"2026:12:31 23:30:00"))
        self.assertEqual(after.replace(b"2027:01:01 00:30:00", b"2026:12:31 23:30:00"), before)
        with Image.open(output) as image:
            self.assertEqual(image.getexif()[271], "Kamera")
        with self.assertRaises(ValueError):
            date_shift.shift_file(self.image("b.jpg"), datetime.timedelta(days=1), self.cfg)

    # --- presets ----------------------------------------------------------------
    def preset(self, **changes):
        base = {"id": "p1", "name": "Web", "kind": "image", "action": "img_jpg", "quality": 60, "max_side": 400,
                "folder": self.dir, "pattern": "{tanggal}_{no}_{nama}"}
        return presets.sanitize(dict(base, **changes))

    def test_presets_reject_bad_data_and_missing_folder(self):
        self.assertIsNone(presets.sanitize({"name": "x", "kind": "image", "action": "hapus_semua"}))
        self.assertTrue(presets.save_presets([self.preset()]))
        self.assertEqual(presets.load_presets(), [self.preset()])
        with self.assertRaises(ValueError):
            presets.job_for(self.preset(folder=os.path.join(self.dir, "tidak-ada")), ["a.jpg"])
        self.assertNotIn("/", presets.output_stem("a/b\\{nama}", "x.jpg", 1, 1))

    # --- controller ----------------------------------------------------------------
    def controller(self):
        server = "filee_test_{0}".format(os.getpid())
        with patch.object(filee_win7, "IPC_SERVER_NAME", server):
            controller = filee_win7.FileeApplicationController(app)
        self.addCleanup(self.shut_down, controller)
        return controller

    @staticmethod
    def shut_down(controller):
        controller.watch_timer.stop()
        controller.monitor.stop()
        controller.monitor.wait(1000)
        controller.server.close()
        controller.tray.hide()
        for widget in (controller.dashboard, controller.job_ring, controller.badge, controller.donut, controller.toast):
            if widget is not None:
                widget.hide()

    def test_preset_runs_for_real_through_the_queue(self):
        presets.save_presets([self.preset()])
        controller = self.controller()
        controller.open_dashboard()
        page = controller.dashboard.queue_page
        page.refresh_presets()
        files = [self.image("satu.png"), self.image("dua.png")]
        self.assertEqual(page.add_files(files + files), 2)
        page.btn_preset.click()
        self.assertTrue(controller._active_job)
        controller._start_conversion([files[0]], "img_webp", {})
        controller._start_conversion([files[1]], "img_bmp", {})
        self.assertEqual(len(page._job_rows), 2)
        controller._move_pending_job(1, -1)
        self.assertEqual([job[1] for job in controller._job_queue], ["img_bmp", "img_webp"])
        controller._remove_pending_job(1)
        wait_until(lambda: not controller._job_queue and not controller._active_job and not controller.worker.isRunning())
        today = datetime.date.today().strftime("%Y-%m-%d")
        for number, stem in ((1, "satu"), (2, "dua")):
            with Image.open(os.path.join(self.dir, "{0}_{1:02d}_{2}.jpg".format(today, number, stem))) as image:
                self.assertEqual(image.size, (400, 300))
        self.assertTrue(os.path.exists(os.path.join(self.dir, "dua.bmp")))
        self.assertFalse(os.path.exists(os.path.join(self.dir, "satu.webp")))
        self.assertEqual(controller.history[0]["date"], today)
        self.assertFalse(page.bar.isVisible())

    def test_one_notification_per_user_job(self):
        controller = self.controller()
        with patch.object(controller, "_notify") as notify:
            controller._start_conversion([self.image("a.png")], "img_jpg", {})
            wait_until(lambda: not controller._active_job and not controller.worker.isRunning())
        self.assertEqual(notify.call_count, 1)
        self.assertEqual(notify.call_args[1]["target_file"], os.path.join(self.dir, "a.jpg"))
        ring = controller.job_ring
        wait_until(lambda: ring.state == "success")
        self.assertTrue(ring.isVisible())
        wait_until(lambda: not ring.isVisible())

    def test_changing_theme_and_language_live(self):
        controller = self.controller()
        controller.open_dashboard()
        controller.dashboard.queue_page.add_files([self.image("a.png")])
        controller.dashboard._select_theme("hero_red.json")
        self.assertEqual(controller.palette["accent"], "#FF4B4B")
        controller.dashboard.cb_lang.setCurrentIndex(1)
        self.assertEqual(controller.dashboard._lang, "en")
        self.assertEqual(len(controller.dashboard.queue_page.files()), 1)

    # --- history, drops --------------------------------------------------------------
    def test_history_thumbnail_and_browser_image_drop(self):
        source = self.image("foto.jpg")
        window = mw.MainDashboardWindow(self.cfg, [{"time": "10:00:00", "action": "tool_crop", "output": source}],
                                        wc.load_palette(self.cfg))
        wait_until(lambda: not window._thumbs._pending)
        self.assertFalse(window._thumb_labels)
        dropped = []
        window.files_submitted.connect(dropped.extend)
        mime = QtCore.QMimeData()
        image = QtGui.QImage(20, 10, QtGui.QImage.Format_RGB32)
        image.fill(QtCore.Qt.red)
        mime.setImageData(image)
        with patch.object(QtCore.QStandardPaths, "writableLocation", return_value=self.dir):
            self.assertTrue(window.drop_zone.take_mime(mime))
        with Image.open(dropped[0]) as saved:
            self.assertEqual(saved.size, (20, 10))
        link = QtCore.QMimeData()
        link.setUrls([QtCore.QUrl("https://example.com/a.png")])
        with patch.object(QtWidgets.QMessageBox, "information") as message:
            self.assertFalse(window.drop_zone.take_mime(link))
        message.assert_called_once()
        window.deleteLater()

    def test_queue_reorder_and_remove_from_keyboard(self):
        window = mw.MainDashboardWindow(self.cfg, [], wc.load_palette(self.cfg))
        page = window.queue_page
        files = [self.image(name) for name in ("a.png", "b.png", "c.png")]
        page.add_files(files)
        window.show()
        window._switch_page(8)
        page.list.setCurrentRow(2)
        page.btn_up.click()
        self.assertEqual([os.path.basename(p) for p in page.files()], ["a.png", "c.png", "b.png"])
        page.btn_remove.click()
        self.assertEqual([os.path.basename(p) for p in page.files()], ["a.png", "b.png"])
        window.hide()


class RenameTests(unittest.TestCase):
    """The app was called Filee Classic; its data must survive the new name."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="dropora_rename_")
        self.addCleanup(shutil.rmtree, self.root, True)

    def _old_data(self, folder):
        os.makedirs(os.path.join(folder, "sub"))
        for name, text in (("settings.json", '{"language": "en"}'), ("history.json", "[]"), ("sub/a.json", "1"),
                           ("filee.log", "x")):
            with open(os.path.join(folder, name), "w") as stream:
                stream.write(text)

    def test_installed_data_is_copied_once_and_the_old_folder_stays(self):
        old, new = os.path.join(self.root, "Filee"), os.path.join(self.root, "Dropora")
        self._old_data(old)
        app_dir = os.path.join(self.root, "app")
        os.makedirs(app_dir)
        with patch.dict(os.environ, {"APPDATA": self.root}):
            mode, folder, writable, _ = wc.resolve_storage_dir(app_dir)
            self.assertEqual((mode, folder, writable), ("installed", new, True))
            with open(os.path.join(new, "settings.json"), "w") as stream:
                stream.write('{"language": "id"}')
            wc.resolve_storage_dir(app_dir)
        with open(os.path.join(new, "settings.json")) as stream:
            self.assertIn("id", stream.read())
        self.assertTrue(os.path.isfile(os.path.join(new, "sub", "a.json")))
        self.assertFalse(os.path.exists(os.path.join(new, "filee.log")))
        self.assertTrue(os.path.isfile(os.path.join(old, "settings.json")))

    def test_portable_data_is_copied(self):
        self._old_data(os.path.join(self.root, "filee_data"))
        open(os.path.join(self.root, "portable.flag"), "w").close()
        _mode, folder, _writable, _ = wc.resolve_storage_dir(self.root)
        self.assertEqual(os.path.basename(folder), "dropora_data")
        self.assertTrue(os.path.isfile(os.path.join(folder, "history.json")))

    def test_newest_former_name_wins(self):
        for name, language in (("Filee", "en"), ("Lepasin", "id")):
            os.makedirs(os.path.join(self.root, name))
            with open(os.path.join(self.root, name, "settings.json"), "w") as stream:
                stream.write('{"language": "%s"}' % language)
        app_dir = os.path.join(self.root, "app")
        os.makedirs(app_dir)
        with patch.dict(os.environ, {"APPDATA": self.root}):
            folder = wc.resolve_storage_dir(app_dir)[1]
        self.assertEqual(os.path.basename(folder), "Dropora")
        with open(os.path.join(folder, "settings.json")) as stream:
            self.assertIn("id", stream.read())

    def test_failed_copy_leaves_no_partial_folder(self):
        old, new = os.path.join(self.root, "Filee"), os.path.join(self.root, "Dropora")
        self._old_data(old)
        with patch.object(wc.os, "rename", side_effect=OSError("locked")):
            self.assertFalse(wc.import_legacy_data(old, new))
        self.assertEqual(os.listdir(self.root), ["Filee"])


class DonutCapsuleTests(unittest.TestCase):
    def test_content_stays_inside_every_capsule(self):
        from filee_core import donut_menu as dm
        for r_out in (130, 190, 240):
            for hole in (25, 36, 60):
                r_in = int(round(r_out * hole / 100.0)) + 6.0
                for count in range(1, 13):
                    for index in range(count):
                        path = dm.capsule_path(count, index, r_in, float(r_out))
                        self.assertFalse(path.isEmpty())
                        for chapter in (True, False):
                            icon, icon_top, top, width, _ct, _cw = dm.capsule_layout(
                                count, index, r_in, float(r_out), chapter, True)
                            x, y = dm.capsule_center(count, index, r_in, float(r_out))
                            where = (r_out, hole, count, index, chapter)
                            self.assertGreater(width, 20, where)
                            self.assertTrue(path.contains(
                                QtCore.QRectF(x - width / 2.0, y + top + 2, width, 14)), where)
                            if icon:
                                self.assertTrue(path.contains(QtCore.QRectF(
                                    x - icon / 2.0 + 2, y + icon_top, icon - 4, icon)), where)

    def test_action_names_fit_and_share_one_size(self):
        from filee_core import donut_menu as dm
        from filee_core.profiles import classify_files_chapters
        for language in ("id", "en"):
            for ext in ("png", "pdf", "docx", "mp4", "mp3", "zip", "svg", "json"):
                chapters = classify_files_chapters(["a." + ext, "b." + ext], assume_exists=True, language=language)[1]
                for chapter in chapters:
                    acts = chapter["children"]
                    with_icons = all(act["id"] in dm._ICON_OF for act in acts)
                    labels = tuple(act["label"] for act in acts)
                    _size, _icon, rows = dm.ring_layout(labels, tuple(act.get("sub") or "" for act in acts), 74.0, 190.0, with_icons)
                    self.assertEqual([" ".join(lines) for lines, _caption in rows], list(labels), (language, ext))

    def test_window_opens_with_watched_folders_and_edits_them(self):
        from filee_core import main_window as mw
        with tempfile.TemporaryDirectory() as folder:
            rules = [{"folder": folder, "action": "img_jpg", "enabled": True, "extensions": "*.png"},
                     {"folder": os.path.join(folder, "hilang"), "action": "office_pdf", "enabled": False}]
            cfg = dict(wc.DEFAULT_CONFIG, watch_folders=rules)
            window = mw.MainDashboardWindow(cfg, [], wc.load_palette(cfg))
            saved = []
            window.settings_saved.connect(lambda new: saved.append(new["watch_folders"]))
            self.assertEqual(window._watch_box.count(), 2)
            window._watch_box.itemAt(0).widget().findChild(mw.ToggleSwitch).setChecked(False)
            self.assertFalse(saved[-1][0]["enabled"])
            self.assertTrue(rules[0]["enabled"], "the caller's settings must not change")
            window._del_watch_rule_idx(1)
            window._del_watch_rule_idx(0)
            self.assertEqual(saved[-1], [])
            self.assertEqual(window._watch_box.count(), 1)  # the introduction
            known = {action for action, _label, _cat in mw.preset_actions_for_language("id")}
            self.assertLessEqual(set(mw.WATCH_ACTIONS), known)
            window.close()

    def test_every_section_of_every_page_fits_a_small_window(self):
        from filee_core.main_window import MainDashboardWindow
        for language in ("id", "en"):
            cfg = dict(wc.DEFAULT_CONFIG, language=language)
            window = MainDashboardWindow(cfg, [], wc.load_palette(cfg))
            window.resize(800, 560)
            window.show()
            for page in window._tab_pages:
                window.stack.setCurrentWidget(page)
                for index, button in enumerate(page.buttons):
                    page.show_section(index)
                    QtWidgets.QApplication.processEvents()
                    self.assertTrue(button.isChecked())
                    for area in page.stack.currentWidget().findChildren(QtWidgets.QScrollArea) or [page.stack.currentWidget()]:
                        if isinstance(area, QtWidgets.QScrollArea) and area.widget() is not None:
                            self.assertLessEqual(area.widget().minimumSizeHint().width(), area.viewport().width() + 1,
                                                 (language, button.text()))
            window.close()

    def test_dock_and_top_menu_replace_the_sidebar(self):
        from filee_core.main_window import MainDashboardWindow
        for language in ("id", "en"):
            cfg = dict(wc.DEFAULT_CONFIG, language=language, reduce_animations=True)
            window = MainDashboardWindow(cfg, [], wc.load_palette(cfg))
            window.show()
            for name, bar in (("dock", window.nav_dock), ("top", window.nav_top)):
                window._select_layout("auto")
                window._layout_cards[name].click()
                self.assertEqual(window.cfg["layout"], name)
                self.assertTrue(bar.isVisible())
                self.assertFalse(window.sidebar.isVisible())
                self.assertEqual(set(bar.buttons), set(range(window.stack.count())))
                for size in ((800, 560), (1040, 720), (1400, 900)):
                    window.resize(*size)
                    for page, button in bar.buttons.items():
                        button.click()
                        QtWidgets.QApplication.processEvents()
                        self.assertEqual(window.stack.currentIndex(), page)
                        self.assertEqual([p for p, b in bar.buttons.items() if b.isChecked()], [page])
                        self.assertGreaterEqual(button.width(), button.sizeHint().width() if name == "top" else 1)
                    self.assertLessEqual(max(b.geometry().right() for b in bar.buttons.values()), bar.width())
                    window._switch_page(0)
                    QtWidgets.QApplication.processEvents()
                    # Nothing on the home page may lie on top of something else.
                    zone, tile = window.drop_zone.geometry(), window._action_tiles[0].geometry()
                    self.assertLessEqual(zone.bottom(), tile.top(), (name, size))
                    self.assertLessEqual(window._action_tiles[-1].geometry().bottom(), window.hist_scroll.geometry().top(), (name, size))
            window._layout_cards["side"].click()
            self.assertTrue(window.sidebar.isVisible())
            self.assertFalse(window.nav_dock.isVisible() or window.nav_top.isVisible())
            window.close()

    def test_layout_and_motion_follow_the_theme_until_fixed(self):
        from filee_core import donut_style as ds, nav_bars
        from filee_core.main_window import MainDashboardWindow
        cfg = dict(wc.DEFAULT_CONFIG)
        window = MainDashboardWindow(cfg, [], wc.load_palette(cfg))
        window.show()
        bars = {"side": window.sidebar, "dock": window.nav_dock, "top": window.nav_top}

        def shown():
            return [name for name, bar in bars.items() if bar.isVisible()]
        seen = set()
        for theme, layout in (("frosted_glass", "side"), ("os_macos", "dock"), ("cyberpunk", "top"), ("anime_ninja", "dock"),
                              ("hero_red", "side"), ("elegant_gold", "top")):
            window.apply_palette(wc.load_palette(dict(cfg, theme_file=theme + ".json")))
            self.assertEqual(shown(), [layout], theme)
            move = ds.menu_move(window.palette)
            self.assertEqual(window._nav_pill.anim.easingCurve().type(), move.curve)
            seen.add(move.enter)
        self.assertEqual(len(seen), 5)
        window._layout_cards["side"].click()
        self.assertFalse(window.chk_layout_auto.isChecked())
        window.apply_palette(wc.load_palette(dict(cfg, theme_file="os_macos.json")))
        self.assertEqual(shown(), ["side"])
        window.chk_layout_auto.setChecked(True)
        self.assertEqual((shown(), window.cfg["layout"]), (["dock"], "auto"))
        window.close()
        self.assertEqual({nav_bars.layout_of(wc.load_theme_palette(t[0], "dark")) for t in tokens.list_themes("id")},
                         set(nav_bars.LAYOUTS))

    def test_every_donut_arrival_ends_at_rest(self):
        from filee_core import donut_menu as dm, donut_style as ds
        self.assertEqual(set(ds.MOVES), set(ds.LOOKS))
        for name, move in ds.MOVES.items():
            for index in range(12):
                opacity, outwards, below, scale = ds.arrival(move, 1.0, index, 12)
                for value, rest in ((opacity, 1.0), (outwards, 0.0), (below, 0.0), (scale, 1.0)):
                    self.assertAlmostEqual(value, rest, 3, name)
                for step in range(21):
                    self.assertTrue(0.0 <= ds.arrival(move, step / 20.0, index, 12)[0] <= 1.0)
            self.assertLessEqual(move.ms, 500)
            self.assertLess(ds.eased(move, 1.0) * move.lift, 18.0)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "x.jpg")
            open(path, "wb").close()
            for theme in ("frosted_glass", "cyberpunk", "hero_red", "anime_idol", "elegant_gold", "sakura", "dracula"):
                wheel = dm.DonutMenuWidget(wc.load_palette(dict(wc.DEFAULT_CONFIG, theme_file=theme + ".json")))
                wheel.apply_look(dict(wc.DEFAULT_CONFIG))
                wheel.popup_at([path], 300, 300)
                for _step in range(60):
                    wheel._tick_animation()
                    wheel.grab()
                    QtCore.QThread.msleep(12)
                    if wheel._open_progress >= 1.0:
                        break
                self.assertEqual(wheel._open_progress, 1.0, theme)
                wheel.hide()

    def test_dock_icons_grow_under_the_pointer(self):
        from filee_core.nav_bars import DockBar
        dock = DockBar([("A", 0, "home"), ("B", 1, "queue"), ("C", 2, "folder"), ("D", 3, "donut")],
                       wc.load_palette(wc.DEFAULT_CONFIG))
        dock.animate = False
        dock.point_at(dock.buttons[1])
        self.assertEqual([round(b.size_now, 2) for b in dock.buttons.values()], [0.45, 1.0, 0.45, 0.0])
        dock.point_at(None)
        self.assertEqual({b.size_now for b in dock.buttons.values()}, {0.0})

    def test_gesture_shows_only_the_fields_it_uses(self):
        from filee_core.main_window import MainDashboardWindow
        cfg = dict(wc.DEFAULT_CONFIG)
        window = MainDashboardWindow(cfg, [], wc.load_palette(cfg))
        self.assertTrue(window._hold_only.isHidden())
        window._cb_gest1.setCurrentIndex(window._cb_gest1.findData("hold"))
        self.assertTrue(window._drag_only.isHidden())
        self.assertFalse(window._hold_only.isHidden())
        self.assertTrue(window.cfg["ctrl_hold_enabled"])
        window.close()

    def test_english_action_names_are_english(self):
        from filee_core.profiles import preset_actions_for_language
        self.assertEqual([label for _id, label, _cat in preset_actions_for_language("en") if " ke " in label], [])

    def test_menu_page_switches_an_action_off_and_on(self):
        from filee_core.main_window import MainDashboardWindow
        cfg = dict(wc.DEFAULT_CONFIG)
        window = MainDashboardWindow(cfg, [], wc.load_palette(cfg))
        saved = []
        window.settings_saved.connect(lambda new: saved.append(list(new["disabled_actions"])))
        page = window.donut_page
        rows = lambda: {page.list.item(i).data(QtCore.Qt.UserRole): page.list.item(i) for i in range(page.list.count())}
        for index in range(len(page.types)):
            page.select_type(index)
            self.assertGreater(len([key for key in rows() if key]), 2, page.types[index][0])
        page.select_type(0)
        page.list.toggled.emit("img_png")
        self.assertEqual(saved[-1], ["img_png"])
        self.assertEqual(rows()["img_png"].checkState(), QtCore.Qt.Unchecked)
        self.assertNotIn("img_png", [a["id"] for c in page.preview.chapters for a in c["children"]])
        page.list.toggled.emit("img_png")
        self.assertEqual(saved[-1], [])
        page.search.setText("webp")
        self.assertIn("img_webp", rows())
        self.assertNotIn("img_png", rows())
        window.close()

    def test_every_theme_group_has_its_own_readable_donut(self):
        from filee_core import donut_menu as dm, donut_style as ds
        self.assertEqual(set(ds.OF_GROUP), set(tokens.GROUPS) - {"custom"})
        for theme in tokens.list_themes("id"):
            for mode in ("light", "dark"):
                palette = wc.load_palette(dict(wc.DEFAULT_CONFIG, theme_file=theme[0], theme_mode=mode))
                for hover, least in ((0.0, 4.5), (0.15, 4.5), (0.5, 3.0), (1.0, 4.5)):  # 0.5 passes in a blink
                    fills = ds.capsule_shades(palette, hover)
                    for color in (palette["text"], palette["textSecondary"], ds.icon_color(palette, "#89B4FA", hover)):
                        shown = ds.ink(tokens.mix(palette["onAccent"], color, hover), *fills).name()
                        for fill in fills:
                            self.assertGreaterEqual(wc.contrast_ratio(shown, fill), least, (theme[0], mode, hover))
        labels = ("Anotasi", "Tanda Air", "Potong", "Edit", "Sensor", "Perbesar 2x", "Perbesar 4x", "Ukuran 50%",
                  "Hitam Putih", "Hapus Latar", "Latar Putih", "Tutup Data")
        for name, look in ds.LOOKS.items():
            for count in range(2, 13):
                gap, radius = ds.shape_of(look, count)
                shapes = [dm.capsule_path(count, i, 74.0, 190.0, gap, radius) for i in range(count)]
                self.assertTrue(all(shapes[i].intersected(shapes[(i + 1) % count]).isEmpty() for i in range(count)), name)
                rows = dm.ring_layout(labels[:count], (), 74.0, 190.0, True, gap, radius)[2]
                self.assertEqual([" ".join(lines) for lines, _c in rows], list(labels[:count]), (name, count))

    def test_donut_style_can_be_fixed_in_the_settings(self):
        from filee_core import donut_style as ds
        from filee_core.main_window import MainDashboardWindow
        cfg = dict(wc.DEFAULT_CONFIG, theme_file="sakura.json")
        self.assertIs(ds.look_of(wc.load_palette(cfg)), ds.LOOKS["soft"])
        window = MainDashboardWindow(cfg, [], wc.load_palette(cfg))
        window.cb_donut_style.setCurrentIndex(window.cb_donut_style.findData("neon"))
        self.assertIs(ds.look_of(wc.load_palette(window.cfg)), ds.LOOKS["neon"])
        self.assertFalse(window._theme_donut_preview.grab().isNull())
        window.close()

    def test_capsules_do_not_overlap_and_match_the_hit_area(self):
        from filee_core import donut_menu as dm
        wheel = dm.DonutMenuWidget(wc.load_theme_palette("cyberpunk.json", "dark"))
        wheel.apply_look(dict(wc.DEFAULT_CONFIG))
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        path = os.path.join(folder, "x.jpg")
        open(path, "wb").close()
        wheel.popup_at([path], 300, 300)
        self.assertGreater(len(wheel.chapters), 3)
        for chapter in range(-1, len(wheel.chapters)):
            wheel.active_chapter_idx = chapter
            count, r_in, r_out = len(wheel.actions), wheel.inner_radius + 6.0, float(wheel.outer_radius)
            shapes = [dm.capsule_path(count, i, r_in, r_out) for i in range(count)]
            for i, shape in enumerate(shapes):
                self.assertTrue(count == 1 or shape.intersected(shapes[(i + 1) % count]).isEmpty())
                x, y = dm.capsule_center(count, i, r_in, r_out)
                half = wheel.win_size / 2.0
                self.assertEqual(wheel._hit_test_slice(QtCore.QPoint(int(half + x), int(half + y))), i)
            self.assertFalse(wheel.grab().isNull())
        wheel.hide()


if __name__ == "__main__":
    unittest.main()
