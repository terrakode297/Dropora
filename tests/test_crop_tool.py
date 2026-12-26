# -*- coding: utf-8 -*-
"""Crop geometry, circle output, passport sizes, history and batch processing."""
import os
import tempfile
import unittest
from unittest.mock import patch

from _common import app, wc
import numpy as np
from PIL import Image, ImageCms
from PyQt5 import QtCore, QtWidgets
from PyQt5.QtCore import QPoint, Qt
from PyQt5.QtTest import QTest
from filee_core import crop_tool as crop

SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


class CropTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.cfg = dict(wc.DEFAULT_CONFIG)
        self.dialogs = []

    def tearDown(self):
        for dialog in self.dialogs:
            dialog.close()
        app.processEvents()
        self.temp.cleanup()

    def image(self, name="a.jpg", size=(1200, 900), color=(200, 30, 30), **save):
        path = os.path.join(self.temp.name, name)
        Image.new("RGB", size, color).save(path, **save)
        return path

    def dialog(self, path, **kwargs):
        dialog = crop.CropToolDialog(path, self.cfg, **kwargs)
        self.dialogs.append(dialog)
        dialog.show()
        app.processEvents()
        return dialog

    def drag(self, canvas, start, end):
        QTest.mousePress(canvas, Qt.LeftButton, pos=start)
        QTest.mouseMove(canvas, end)
        QTest.mouseRelease(canvas, Qt.LeftButton, pos=end)

    def test_fixed_ratios_are_exact_in_image_pixels(self):
        dialog = self.dialog(self.image(size=(4000, 3000)))
        canvas = dialog.canvas
        rng = np.random.RandomState(3)
        for index in range(1, len(crop.RATIOS)):
            dialog.cb_ratio.setCurrentIndex(index)
            ratio = dialog._ratio_value()  # includes the custom ratio
            for _ in range(25):
                canvas.custom_box = None
                rect = canvas._display_rect()
                start = rect.topLeft() + QPoint(rng.randint(5, 120), rng.randint(5, 90))
                self.drag(canvas, start, start + QPoint(rng.randint(40, 200), rng.randint(40, 160)))
                left, top, right, bottom = canvas.custom_box
                self.assertLessEqual(abs((right - left) - (bottom - top) * ratio), max(1.0, ratio) * 0.51 + 1e-6)
                if ratio == 1.0:
                    self.assertEqual(right - left, bottom - top)

    def test_circle_is_full_resolution_transparent_and_antialiased(self):
        dialog = self.dialog(self.image(size=(4000, 3000), icc_profile=SRGB))
        dialog.cb_mode.setCurrentIndex(crop.MODE_CIRCLE)
        self.assertEqual(dialog.cb_ratio.currentIndex(), 1)
        box = dialog.canvas.custom_box
        side = box[2] - box[0]
        self.assertEqual(side, box[3] - box[1])
        self.assertGreater(side, 2500, "Result must follow the original, not the preview")
        dialog._save()
        self.assertTrue(dialog.output_path.endswith("_circle.png"))
        with Image.open(dialog.output_path) as image:
            self.assertEqual((image.mode, image.size), ("RGBA", (side, side)))
            self.assertEqual(image.info.get("icc_profile"), SRGB)
            alpha = np.asarray(image.getchannel("A"))
        self.assertEqual(alpha[0, 0], 0)
        self.assertEqual(alpha[side // 2, side // 2], 255)
        self.assertGreater(((alpha > 0) & (alpha < 255)).sum(), side, "Edge must be anti-aliased")
        self.assertAlmostEqual(alpha.sum() / 255.0 / (np.pi * side * side / 4.0), 1.0, places=4)
        self.assertTrue((alpha == alpha[::-1]).all() and (alpha == alpha[:, ::-1]).all())

    def test_circle_formats_and_background(self):
        path = self.image()
        for format_index, background, ext, kind, corner in (
                (2, 0, ".webp", "WEBP", None), (3, 0, ".jpg", "JPEG", (0, 128, 255)),
                (1, 1, ".png", "PNG", (0, 128, 255)), (0, 1, ".jpg", "JPEG", (0, 128, 255))):
            dialog = self.dialog(path)
            dialog.cb_mode.setCurrentIndex(crop.MODE_CIRCLE)
            dialog.cb_format.setCurrentIndex(format_index)
            dialog.cb_background.setCurrentIndex(background)
            dialog.fill_color.setRgb(0, 128, 255)
            dialog._save()
            self.assertTrue(dialog.output_path.endswith(ext), dialog.output_path)
            with Image.open(dialog.output_path) as image:
                self.assertEqual(image.format, kind)
                pixel = image.getpixel((0, 0))
                if corner is None:
                    self.assertEqual(pixel[3], 0)
                else:
                    self.assertTrue(all(abs(a - b) <= 4 for a, b in zip(pixel, corner)), pixel)

    def test_passport_photo_has_print_size_and_dpi(self):
        path = self.image(size=(3000, 4000))
        for index, size in ((1, (236, 354)), (2, (354, 472)), (3, (472, 709))):
            dialog = self.dialog(path)
            dialog.cb_photo.setCurrentIndex(index)
            dialog._save()
            with Image.open(dialog.output_path) as image:
                self.assertEqual(image.size, size)
                self.assertEqual(tuple(round(v) for v in image.info["dpi"]), (300, 300))

    def test_ratio_change_keeps_selection_center(self):
        dialog = self.dialog(self.image())
        dialog.canvas.custom_box = (100, 200, 500, 400)
        dialog.cb_ratio.setCurrentIndex(1)
        left, top, right, bottom = dialog.canvas.custom_box
        self.assertEqual(right - left, bottom - top)
        self.assertLessEqual(abs((left + right) / 2.0 - 300), 1)
        self.assertLessEqual(abs((top + bottom) / 2.0 - 300), 1)

    def test_resize_handles_keep_opposite_corner(self):
        dialog = self.dialog(self.image())
        dialog.cb_mode.setCurrentIndex(crop.MODE_CIRCLE)
        canvas = dialog.canvas
        before = canvas.custom_box
        corner = canvas._view_points(canvas._points())[2].toPoint()
        self.drag(canvas, corner, corner - QPoint(60, 40))
        after = canvas.custom_box
        self.assertEqual(before[:2], after[:2])
        self.assertLess(after[2], before[2])
        self.assertEqual(after[2] - after[0], after[3] - after[1])
        edge = canvas._view_points(canvas._handle_points(canvas._points()))[5].toPoint()
        self.drag(canvas, edge, edge - QPoint(20, 0))
        last = canvas.custom_box
        self.assertEqual(last[2] - last[0], last[3] - last[1])
        self.assertEqual(last[0], after[0])

    def test_zoom_and_pan_do_not_change_the_selection(self):
        dialog = self.dialog(self.image())
        canvas = dialog.canvas
        canvas.custom_box = (300, 200, 700, 500)
        anchor = QPoint(canvas.width() // 3, canvas.height() // 2)
        before = canvas._image_point(anchor)
        canvas.set_zoom(4.0, anchor)
        after = canvas._image_point(anchor)
        self.assertLess(QtCore.QLineF(before, after).length(), 4)
        QTest.mousePress(canvas, Qt.MiddleButton, pos=anchor)
        QTest.mouseMove(canvas, anchor + QPoint(30, 20))
        QTest.mouseRelease(canvas, Qt.MiddleButton, pos=anchor + QPoint(30, 20))
        self.assertEqual(canvas.custom_box, (300, 200, 700, 500))
        canvas.grab()
        canvas.reset_view()
        self.assertEqual(canvas.zoom, 1.0)

    def test_undo_redo_and_reset(self):
        dialog = self.dialog(self.image())
        self.assertFalse(dialog.btn_undo.isEnabled())
        rect = dialog.canvas._display_rect()
        self.drag(dialog.canvas, rect.topLeft() + QPoint(10, 10), rect.topLeft() + QPoint(120, 100))
        first = dialog.canvas.custom_box
        dialog.cb_mode.setCurrentIndex(crop.MODE_CIRCLE)
        circle = dialog.canvas.custom_box
        QTest.keyClick(dialog.canvas, Qt.Key_Right)
        self.assertEqual(dialog.canvas.custom_box[0], circle[0] + 1)
        dialog._navigate(-1)
        self.assertEqual(dialog.canvas.custom_box, circle)
        dialog._navigate(-1)
        self.assertEqual((dialog.cb_mode.currentIndex(), dialog.canvas.custom_box), (crop.MODE_RECT, first))
        self.assertFalse(dialog.canvas.circle)
        dialog._navigate(1)
        self.assertEqual((dialog.cb_mode.currentIndex(), dialog.canvas.custom_box), (crop.MODE_CIRCLE, circle))
        dialog._reset_crop()
        self.assertTrue(dialog.canvas.circle)
        dialog._navigate(-1)
        self.assertEqual(dialog.canvas.custom_box, circle)

    def test_exif_rotation_is_applied_before_cropping(self):
        exif = Image.Exif()
        exif[274] = 6
        path = self.image(size=(600, 400), exif=exif)
        self.assertEqual(self.dialog(path).pil_img.size, (400, 600))

    def test_apply_to_all_handles_other_sizes_and_reports_failures(self):
        files = [self.image("a.jpg"), self.image("b.jpg", (2400, 1800)), self.image("c.png", (300, 800))]
        broken = os.path.join(self.temp.name, "rusak.jpg")
        with open(broken, "wb") as stream:
            stream.write(b"bukan gambar")
        dialog = self.dialog(files[0], batch_files=files[1:] + [broken])
        dialog.cb_mode.setCurrentIndex(crop.MODE_CIRCLE)
        with patch.object(QtWidgets.QMessageBox, "warning") as warning:
            dialog._save_all()
        warning.assert_called_once()
        self.assertEqual([path for path, _error in dialog.failed], [broken])
        self.assertEqual(len(dialog.output_paths), 3)
        sizes = []
        for path in dialog.output_paths:
            with Image.open(path) as image:
                self.assertEqual(image.width, image.height)
                self.assertEqual(image.getpixel((0, 0))[3], 0)
                sizes.append(image.width)
        self.assertEqual(sizes[1], sizes[0] * 2)
        self.assertLessEqual(sizes[2], 300)

    def test_transparent_source_is_not_flattened_to_black(self):
        path = os.path.join(self.temp.name, "t.png")
        Image.new("RGBA", (200, 200), (10, 20, 30, 0)).save(path)
        dialog = self.dialog(path)
        dialog.canvas.custom_box = (0, 0, 100, 100)
        dialog.cb_format.setCurrentIndex(3)
        dialog._save()
        with Image.open(dialog.output_path) as image:
            self.assertGreater(min(image.getpixel((50, 50))), 250)


if __name__ == "__main__":
    unittest.main()
