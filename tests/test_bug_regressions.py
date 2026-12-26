# -*- coding: utf-8 -*-
"""One regression test for every bug found in the v1.0.5 audit."""
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.parse
import urllib.request
from unittest.mock import patch

from _common import app, wc
import fitz
import numpy as np
from PIL import Image, ImageCms, ImageDraw
from PyQt5 import QtCore, QtWidgets
from filee_core import converters, main_window as mw, tools_ui as ui

SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


class Regressions(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.dir = self.temp.name
        self.cfg = dict(wc.DEFAULT_CONFIG)
        # Dashboards must not write the developer's real autostart entry.
        for name in ("set_autostart_enabled", "is_autostart_enabled"):
            mocked = patch.object(mw, name, return_value=False)
            mocked.start()
            self.addCleanup(mocked.stop)

    def tearDown(self):
        app.processEvents()
        self.temp.cleanup()

    def path(self, name):
        return os.path.join(self.dir, name)

    def photo(self, name, mode="RGB", **save):
        pixels = np.random.RandomState(1).randint(0, 255, (30, 40, 3), "uint8")
        image = Image.fromarray(np.kron(pixels, np.ones((10, 10, 1), "uint8")))
        if mode == "RGBA":
            alpha = Image.new("L", image.size, 0)
            alpha.paste(255, (100, 80, 300, 220))
            image.putalpha(alpha)
        image.save(self.path(name), **save)
        return self.path(name)

    def convert(self, path, action, **extra):
        result = {}
        worker = converters.ConversionWorker([path], action, self.cfg, extra_params=extra)
        worker.finished_batch.connect(lambda ok, msg, _d, created: result.update(ok=ok, msg=msg, created=created))
        worker.run()
        self.assertTrue(result["ok"], result["msg"])
        return result["created"][0]

    def test_output_encoding_matches_extension(self):
        for ext, expected in ((".webp", "WEBP"), (".bmp", "BMP"), (".tiff", "TIFF"), (".png", "PNG"), (".jpg", "JPEG")):
            source = self.photo("a" + ext)
            with Image.open(self.convert(source, "img_half_size")) as image:
                self.assertEqual(image.format, expected)
                self.assertEqual(image.size, (200, 150))
        with Image.open(self.convert(self.path("a.webp"), "img_grayscale")) as image:
            self.assertEqual(image.format, "WEBP")

    def test_grayscale_keeps_transparency(self):
        with Image.open(self.convert(self.photo("t.png", "RGBA"), "img_grayscale")) as image:
            self.assertEqual(image.mode, "LA")
            self.assertEqual(image.getpixel((2, 2))[1], 0)
            self.assertEqual(image.getpixel((200, 150))[1], 255)

    def test_pdf_clean_removes_info_and_xmp(self):
        source = self.path("m.pdf")
        doc = fitz.open()
        doc.new_page().insert_text((50, 50), "x")
        doc.set_metadata({"author": "RAHASIA"})
        doc.set_xml_metadata('<x:xmpmeta xmlns:x="adobe:ns:meta/"><c>RAHASIA</c></x:xmpmeta>')
        doc.save(source)
        doc.close()
        output = self.convert(source, "strip_metadata")
        with fitz.open(output) as clean:
            self.assertFalse(clean.metadata.get("author"))
            self.assertNotIn("RAHASIA", clean.get_xml_metadata())
        with open(output, "rb") as stream:
            self.assertNotIn(b"RAHASIA", stream.read())

    def test_censor_destroys_large_text(self):
        for height in (24, 60, 120, 200):
            image = Image.new("RGB", (height * 8, int(height * 1.5)), "white")
            draw = ImageDraw.Draw(image)
            # Digit-like strokes without depending on an installed font.
            for i in range(9):
                x = int(i * height * 0.85 + height * 0.2)
                for bit, y in enumerate((0.2, 0.55, 0.9)):
                    if (i * 5 + 3) >> bit & 1:
                        draw.rectangle((x, int(y * height), x + height // 2, int(y * height) + height // 9), fill="black")
                draw.rectangle((x + (i % 2) * height // 2, height // 5, x + (i % 2) * height // 2 + height // 9, height), fill="black")
            original = np.asarray(image.convert("L"), float).ravel()
            for mode in (ui.CENSOR_MOSAIC, ui.CENSOR_BLUR):
                hidden = ui.censor_region(image, (0, 0) + image.size, mode)
                self.assertEqual(hidden.size, image.size)
                score = np.corrcoef(original, np.asarray(hidden.convert("L"), float).ravel())[0, 1]
                self.assertLess(score, 0.45, (height, mode))
            solid = ui.censor_region(image, (0, 0) + image.size, ui.CENSOR_SOLID)
            self.assertEqual(solid.getextrema(), ((0, 0),) * 3)

    def test_censor_keeps_transparency_and_supports_redo(self):
        dialog = ui.HideToolDialog(self.photo("t.png", "RGBA"), self.cfg)
        dialog.canvas.boxes = [(110, 90, 150, 130)]
        dialog.canvas.undo()
        self.assertFalse(dialog.btn_save.isEnabled())
        dialog.canvas.redo()
        dialog.cb_mode.setCurrentIndex(ui.CENSOR_SOLID)
        dialog._save()
        with Image.open(dialog.output_path) as image:
            self.assertEqual(image.mode, "RGBA")
            self.assertEqual(image.getpixel((2, 2))[3], 0)
            self.assertEqual(image.getpixel((120, 100)), (0, 0, 0, 255))

    def test_annotation_keeps_quality_profile_and_output_folder(self):
        source = self.photo("p.jpg", quality=98, icc_profile=SRGB)
        out = self.path("hasil")
        os.mkdir(out)
        dialog = ui.AnnotateToolDialog(source, cfg=dict(self.cfg, output_mode="custom_folder", custom_output_dir=out))
        dialog._save_and_accept()
        self.assertEqual(os.path.dirname(dialog.output_path), out)
        with Image.open(dialog.output_path) as image, Image.open(source) as original:
            self.assertEqual(image.info.get("icc_profile"), SRGB)
            self.assertLessEqual(sum(image.quantization[0]), sum(original.quantization[0]) * 1.1)

    def test_annotation_redo(self):
        dialog = ui.AnnotateToolDialog(self.photo("p.png"), cfg=self.cfg)
        point = QtCore.QPointF(5, 5)
        dialog.canvas._remember()
        dialog.canvas.shapes.append({"type": "rect", "p1": point, "p2": point, "color": "red", "width": 2})
        dialog.canvas.undo()
        self.assertEqual(dialog.canvas.shapes, [])
        dialog.canvas.redo()
        self.assertEqual(len(dialog.canvas.shapes), 1)
        dialog.close()

    def test_imported_and_reset_settings_survive_the_next_save(self):
        window = mw.MainDashboardWindow(self.cfg, [], wc.load_palette(self.cfg))
        changed = {"pdf_dpi": 150, "overwrite_existing": True, "jpeg_quality": 80, "close_action": "exit",
                   "corner_radius": 6, "history_limit": 250, "custom_hotkey": "Alt+Q", "video_crf": 22,
                   "donut_hole_ratio": 44, "flip_key": "space", "excluded_apps": ["game.exe"],
                   "performance_mode": True, "panel_opacity": 88, "drag_modifiers": ["Alt"]}
        with open(self.path("s.json"), "w") as stream:
            json.dump(changed, stream)
        with patch.object(QtWidgets.QFileDialog, "getOpenFileName", return_value=(self.path("s.json"), "")), \
                patch.object(QtWidgets.QMessageBox, "information"), \
                patch.object(QtWidgets.QMessageBox, "question", return_value=QtWidgets.QMessageBox.Yes):
            window._import_settings_json()
            window._select_mode("light")
            self.assertEqual({k: window.cfg[k] for k in changed}, changed)
            window._reset_settings_default()
            window._save_settings(silent=True)
        differing = {k: (window.cfg[k], v) for k, v in wc.DEFAULT_CONFIG.items() if window.cfg[k] != v}
        self.assertEqual(differing, {})
        window.deleteLater()

    def test_damaged_settings_are_kept_as_backup(self):
        with open(wc.CONFIG_PATH, "w", encoding="utf-8") as stream:
            stream.write('{"language":"en", rusak')
        del wc.RECOVERED_FILES[:]
        self.assertEqual(wc.load_config()["language"], "id")
        self.assertEqual(len(wc.RECOVERED_FILES), 1)
        with open(wc.RECOVERED_FILES[0], encoding="utf-8") as stream:
            self.assertIn("rusak", stream.read())
        self.assertTrue(wc.save_config(wc.load_config()))
        del wc.RECOVERED_FILES[:]

    def test_closing_without_tray_keeps_window_reachable(self):
        cfg = dict(self.cfg, show_tray_icon=False)
        window = mw.MainDashboardWindow(cfg, [], wc.load_palette(cfg))
        window.show()
        window.close()
        self.assertTrue(window.isVisible())
        self.assertTrue(window.isMinimized())
        window.hide()

    def test_navigation_and_drop_zone_work_from_keyboard(self):
        window = mw.MainDashboardWindow(self.cfg, [], wc.load_palette(self.cfg))
        for button in window._nav_btns:
            self.assertTrue(button.focusPolicy() & QtCore.Qt.TabFocus)
            self.assertTrue(button.accessibleName())
        clicks = []
        window.browse_requested.connect(lambda: clicks.append(1))
        from PyQt5.QtTest import QTest
        QTest.keyClick(window.drop_zone, QtCore.Qt.Key_Return)
        QTest.keyClick(window.chk_over, QtCore.Qt.Key_Space)
        self.assertEqual(clicks, [1])
        self.assertTrue(window.cfg["overwrite_existing"])
        window.deleteLater()

    def test_every_page_fits_the_minimum_window(self):
        long_name = "Laporan_" + "sangat_panjang_" * 14 + ".png"
        window = mw.MainDashboardWindow(self.cfg, [{"time": "1", "action": "tool_crop", "output": self.path(long_name)}],
                                        wc.load_palette(self.cfg))
        window.show()
        for size in ((800, 560), (1040, 720), (1500, 900), (800, 560)):
            window.resize(*size)
            for index in range(window.stack.count()):
                window._switch_page(index)
                for _ in range(3):
                    app.processEvents()
                for area in window.stack.currentWidget().findChildren(QtWidgets.QScrollArea):
                    if area.isVisible() and area.widget() and area.horizontalScrollBarPolicy() == QtCore.Qt.ScrollBarAlwaysOff:
                        self.assertLessEqual(area.widget().width(), area.viewport().width() + 1, (size, index))
        window.hide()

    def test_pin_attempts_are_limited_and_pin_stays_out_of_links(self):
        source = self.path("a.txt")
        with open(source, "w") as stream:
            stream.write("isi")
        with patch.object(ui.FileeConnectDialog, "_get_lan_ip", return_value="127.0.0.1"):
            dialog = ui.FileeConnectDialog([source])
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor())

        def post(pin):
            data = urllib.parse.urlencode({"pin": pin}).encode()
            try:
                with opener.open(dialog.ed_url.text(), data, timeout=5) as response:
                    return response.status, response.read().decode()
            except urllib.error.HTTPError as error:
                return error.code, ""

        try:
            dialog.ed_pin.setText("2580")
            status, page = post("2580")
            self.assertEqual(status, 200)
            self.assertIn("a.txt", page)
            self.assertNotIn("2580", page)
            with opener.open(dialog.ed_url.text() + "dl/0", timeout=5) as response:
                self.assertEqual(response.read(), b"isi")
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            codes = [post("0000")[0] for _ in range(5)]
            self.assertEqual(codes[:4], [403] * 4)
            self.assertEqual(post("2580")[0], 429, "The right PIN must also wait during the lock")
        finally:
            dialog.close()


if __name__ == "__main__":
    unittest.main()
