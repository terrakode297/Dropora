# -*- coding: utf-8 -*-
"""OCR, parallel pictures, preset edits, menu arrangement and custom crop sizes (1.4.0)."""

import io
import os
import shutil
import tempfile
import unittest
from unittest.mock import patch

import fitz
from PIL import Image, ImageDraw, ImageFont
from PyQt5 import QtCore, QtWidgets

from _common import app, wc
from filee_core import about_page, converters, crop_tool, image_edits, menu_order, ocr, presets
from filee_core.crop_tool import CropToolDialog, MODE_CIRCLE
from filee_core.donut_menu import DonutMenuWidget
from filee_core.i18n import translate_qt_tree
from filee_core.profiles import classify_files_chapters


def font(size):
    for path in (r"C:\Windows\Fonts\arial.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.isfile(path):
            return ImageFont.truetype(path, size)
    raise unittest.SkipTest("no TrueType font on this computer")


def letter():
    image = Image.new("RGB", (1500, 700), "white")
    draw = ImageDraw.Draw(image)
    draw.text((90, 90), "Surat Keterangan Lulus", font=font(48), fill="black")
    draw.text((90, 520), "Jakarta tanggal lima Mei", font=font(48), fill="black")
    return image


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def path(self, name):
        return os.path.join(self.dir, name)

    def run_job(self, files, action, **extra):
        worker = converters.ConversionWorker(files, action, dict(wc.DEFAULT_CONFIG), extra)
        result = []
        worker.finished_batch.connect(lambda *args: result.append(args))
        worker.run()
        self.worker = worker
        return result[0]


class OcrTests(Case):
    def test_picture_to_text_and_searchable_pdf(self):
        source = self.path("surat.jpg")
        letter().save(source, quality=93)
        ok, message, _folder, files = self.run_job([source], "img_ocr_txt")
        self.assertTrue(ok, message)
        with open(files[0], encoding="utf-8") as handle:
            self.assertIn("Surat Keterangan Lulus", handle.read())
        ok, message, _folder, files = self.run_job([source], "img_ocr_pdf")
        self.assertTrue(ok, message)
        document = fitz.open(files[0])
        page = document[0]
        found = page.search_for("Jakarta")
        self.assertEqual(len(found), 1)
        scale = 72.0 / 150
        self.assertAlmostEqual(found[0].x0, 90 * scale, delta=6)
        self.assertTrue(found[0].y0 - 4 <= 560 * scale <= found[0].y1 + 4)
        document.close()

    def test_scanned_pages_get_text_without_changing_their_look(self):
        for rotation in (0, 90, 180, 270):
            source = self.path("scan{0}.pdf".format(rotation))
            picture = letter().rotate(rotation, expand=True)
            data = io.BytesIO()
            picture.save(data, "JPEG", quality=92)
            document = fitz.open()
            page = document.new_page(width=picture.width * .48, height=picture.height * .48)
            page.insert_image(page.rect, stream=data.getvalue())
            page.set_rotation(rotation)
            typed = document.new_page()
            typed.insert_text((72, 72), "Halaman yang diketik")
            document.save(source)
            before = [document[i].get_pixmap().samples for i in range(2)]
            document.close()
            ok, message, _folder, files = self.run_job([source], "pdf_ocr")
            self.assertTrue(ok, message)
            result = fitz.open(files[0])
            self.assertEqual([result[i].get_pixmap().samples for i in range(2)], before, rotation)
            spot = result[0].search_for("Jakarta")[0] * result[0].rotation_matrix
            self.assertAlmostEqual(spot.x0, 90 * .48, delta=6, msg=rotation)
            self.assertEqual(result[1].get_text().count("diketik"), 1)
            result.close()

    def test_nothing_to_read_is_reported(self):
        source = self.path("kosong.png")
        Image.new("RGB", (800, 600), "white").save(source)
        ok, message, _folder, files = self.run_job([source], "img_ocr_txt")
        self.assertFalse(ok)
        self.assertEqual(files, [])
        self.assertIn("Tidak ada teks", message)
        typed = self.path("ketik.pdf")
        document = fitz.open()
        document.new_page().insert_text((72, 72), "sudah ada teks")
        document.save(typed)
        document.close()
        ok, message, _folder, files = self.run_job([typed], "pdf_ocr")
        self.assertFalse(ok)
        self.assertEqual(sorted(os.listdir(self.dir)), ["ketik.pdf", "kosong.png"])

    def test_language_files_are_complete(self):
        self.assertTrue(ocr.available())


class ParallelTests(Case):
    def pictures(self, count):
        paths = []
        for number in range(count):
            paths.append(self.path("f{0}.jpg".format(number)))
            Image.new("RGB", (900 + number, 600), (number * 20, 90, 120)).save(paths[-1])
        return paths

    def test_same_result_as_one_by_one(self):
        paths = self.pictures(9)
        names = []
        for workers in (1, 4):
            folder = self.path(str(workers))
            os.mkdir(folder)
            with patch.object(converters, "parallel_image_workers", lambda _n, w=workers: w):
                ok, message, _folder, files = self.run_job(paths, "img_png", output_dir=folder)
            self.assertTrue(ok, message)
            names.append([os.path.basename(path) for path in files])
            widths = []
            for path in files:
                with Image.open(path) as picture:
                    widths.append(picture.size[0])
            self.assertEqual(widths, [900 + n for n in range(9)])
        self.assertEqual(names[0], names[1])

    def test_equal_names_do_not_overwrite_each_other(self):
        paths = self.pictures(1)
        for ext in ("bmp", "tiff", "webp"):
            Image.new("RGB", (50, 50), "red").save(self.path("f0." + ext))
            paths.append(self.path("f0." + ext))
        with patch.object(converters, "parallel_image_workers", lambda _n: 4):
            _ok, _message, _folder, files = self.run_job(paths, "img_png")
        self.assertEqual(len({path.lower() for path in files}), 4)
        self.assertTrue(all(os.path.getsize(path) for path in files))

    def test_one_broken_file_does_not_stop_the_rest(self):
        paths = self.pictures(3)
        with open(paths[1], "wb") as handle:
            handle.write(b"not a picture")
        with patch.object(converters, "parallel_image_workers", lambda _n: 3):
            ok, message, _folder, files = self.run_job(paths, "img_webp")
        self.assertTrue(ok)
        self.assertEqual(len(files), 2)
        self.assertIn("f1.jpg", message)
        self.assertEqual(self.worker.last_report["failed_inputs"], [paths[1]])

    def test_cancel_keeps_no_new_work(self):
        paths = self.pictures(6)
        worker = converters.ConversionWorker(paths, "img_png", dict(wc.DEFAULT_CONFIG))
        result = []
        worker.finished_batch.connect(lambda *args: result.append(args))
        worker.cancel()
        worker.run()
        self.assertFalse(result[0][0])
        self.assertTrue(worker.last_report["cancelled"])

    def test_cancel_reports_exactly_what_is_on_disk(self):
        paths = self.pictures(12)
        folder = self.path("out")
        os.mkdir(folder)
        worker = converters.ConversionWorker(paths, "img_png", dict(wc.DEFAULT_CONFIG), {"output_dir": folder})
        worker.progress_changed.connect(lambda _percent, _name: worker.cancel())
        result = []
        worker.finished_batch.connect(lambda *args: result.append(args))
        with patch.object(converters, "parallel_image_workers", lambda _n: 2):
            worker.run()
        self.assertFalse(result[0][0])
        self.assertTrue(result[0][3])
        self.assertLess(len(result[0][3]), 12)
        self.assertEqual(sorted(os.path.basename(p) for p in result[0][3]), sorted(os.listdir(folder)))

    def test_small_computers_work_one_by_one(self):
        self.assertEqual(converters.parallel_image_workers(20, cores=8, ram_gb=2), 1)
        self.assertEqual(converters.parallel_image_workers(20, cores=2, ram_gb=16), 2)
        self.assertEqual(converters.parallel_image_workers(20, cores=8, ram_gb=16), 4)
        self.assertEqual(converters.parallel_image_workers(1, cores=8, ram_gb=16), 1)

    def test_phone_photo_stays_upright_in_pdf(self):
        source = self.path("hp.jpg")
        image = Image.new("RGB", (400, 200), "red")
        image.paste("blue", (0, 0, 200, 200))
        exif = Image.Exif()
        exif[274] = 6
        image.save(source, exif=exif.tobytes(), quality=95)
        _ok, _message, _folder, files = self.run_job([source], "img_pdf")
        document = fitz.open(files[0])
        pixels = document[0].get_pixmap()
        self.assertEqual((pixels.width, pixels.height), (200, 400))
        self.assertGreater(pixels.pixel(100, 30)[2], 200)
        self.assertGreater(pixels.pixel(100, 370)[0], 200)
        document.close()


class PresetEditTests(Case):
    def make(self, action="img_png", **edits):
        return presets.sanitize({"name": "x", "kind": "image", "action": action, "edits": edits})

    def result(self, preset, image, name="a.png"):
        source = self.path(name)
        image.save(source)
        action, extra = presets.job_for(preset, [source])
        ok, message, _folder, files = self.run_job([source], action, **extra)
        self.assertTrue(ok, message)
        with Image.open(files[0]) as picture:
            return picture.copy()

    def test_circle_exact_size_turn_and_background(self):
        image = Image.new("RGB", (600, 400), "red")
        image.paste("blue", (0, 0, 300, 400))
        circle = self.result(self.make(shape="circle"), image)
        self.assertEqual(circle.size, (400, 400))
        self.assertEqual(circle.getpixel((0, 0))[3], 0)
        self.assertEqual(circle.getpixel((200, 200))[3], 255)
        filled = self.result(self.make(shape="circle", background="#00ff00"), image)
        self.assertEqual(filled.convert("RGB").getpixel((0, 0)), (0, 255, 0))
        self.assertEqual(self.result(self.make(shape="size", width=320, height=180), image).size, (320, 180))
        turned = self.result(self.make(rotate=90), image)
        self.assertEqual(turned.size, (400, 600))
        self.assertEqual(turned.convert("RGB").getpixel((200, 10)), (0, 0, 255))
        flipped = self.result(self.make(flip="h", gray=True), image).convert("RGB")
        self.assertEqual(len(set(flipped.getpixel((10, 10)))), 1)
        self.assertGreater(flipped.getpixel((10, 10))[0], flipped.getpixel((590, 10))[0])

    def test_animation_is_edited_frame_by_frame(self):
        frames = [Image.new("RGB", (80, 40), color) for color in ("red", "green", "blue")]
        source = self.path("a.gif")
        frames[0].save(source, save_all=True, append_images=frames[1:], duration=50)
        action, extra = presets.job_for(self.make("img_webp", rotate=90), [source])
        ok, message, _folder, files = self.run_job([source], action, **extra)
        self.assertTrue(ok, message)
        result = Image.open(files[0])
        self.assertEqual((result.size, result.n_frames), ((40, 80), 3))

    def test_old_and_damaged_presets_still_load(self):
        old = presets.sanitize({"name": "Lama", "kind": "image", "action": "img_jpg", "quality": 80})
        self.assertFalse(image_edits.is_active(old["edits"]))
        self.assertNotIn("edits", presets.job_for(old, [self.path("a.jpg")])[1])
        odd = image_edits.sanitize({"shape": "x", "rotate": 45, "background": "red", "width": "a"})
        self.assertFalse(image_edits.is_active(odd))

    def test_every_preset_action_is_known(self):
        names = {row[0] for row in presets.ALL_ACTIONS} if hasattr(presets, "ALL_ACTIONS") else set()
        from filee_core.profiles import ALL_PRESET_ACTIONS
        names |= {row[0] for row in ALL_PRESET_ACTIONS}
        for kind, rows in presets.ACTIONS.items():
            for row in rows:
                self.assertIn(row[0], names, kind)

    def test_dialog_stores_edits(self):
        presets.save_presets([])
        self.addCleanup(presets.save_presets, [])
        dialog = presets.PresetManagerDialog()
        dialog._add()
        dialog.cb_shape.setCurrentIndex(dialog.cb_shape.findData("size"))
        self.assertFalse(dialog.size_row.isHidden())
        dialog.sp_width.setValue(512)
        dialog.sp_height.setValue(256)
        dialog.cb_turn.setCurrentIndex(dialog.cb_turn.findData(180))
        dialog.chk_gray.setChecked(True)
        dialog._save()
        edits = presets.load_presets()[0]["edits"]
        self.assertEqual((edits["shape"], edits["width"], edits["height"], edits["rotate"], edits["gray"]),
                         ("size", 512, 256, 180, True))
        dialog.cb_kind.setCurrentIndex(dialog.cb_kind.findData("video"))
        self.assertTrue(dialog.cb_shape.isHidden())
        dialog.deleteLater()


class MenuOrderTests(unittest.TestCase):
    def test_saved_order_and_new_actions(self):
        entries = [{"id": name} for name in "abcd"]
        self.assertEqual([e["id"] for e in menu_order.arrange(entries, ["c", "a", "gone"])], list("cdab"))
        self.assertEqual([e["id"] for e in menu_order.arrange(entries, None)], list("abcd"))
        self.assertEqual(wc.sanitize_menu_order({"PDF": {"": ["a", 3], "x": "y"}, 4: {}}), {"PDF": {"": ["a"]}})

    def test_dialog_order_reaches_the_donut_and_survives_saving(self):
        dialog = menu_order.MenuOrderDialog([("Gambar", "sample.png")], {}, [])
        self.assertEqual(dialog.chapter_list.ids()[0], "chap_convert")
        # The same call Qt makes when a row is dropped somewhere else.
        self.assertTrue(dialog.action_list.model().moveRow(QtCore.QModelIndex(), 2, QtCore.QModelIndex(), 0))
        dialog.action_list.item(1).setCheckState(QtCore.Qt.Unchecked)
        dialog.chapter_list.setCurrentRow(1)
        dialog.chapter_list.shift(-1)
        order, disabled = dialog.result_settings()
        dialog.deleteLater()
        self.assertEqual(disabled, ["img_png"])
        clean, _warnings, _paths = wc.validate_and_sanitize_config({"menu_order": order, "disabled_actions": disabled})
        self.assertEqual(clean["menu_order"], order)
        donut = DonutMenuWidget(wc.active_theme_palette())
        donut.menu_order, donut.disabled_actions = order, disabled
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        path = os.path.join(folder, "a.png")
        Image.new("RGB", (9, 9)).save(path)
        donut.popup_at([path], 400, 400)
        self.assertEqual([c["id"] for c in donut.chapters][:2], ["chap_ocr", "chap_convert"])
        self.assertEqual([c["id"] for c in donut.chapters[1]["children"]][:2], ["img_webp", "img_jpg"])
        donut.hide()
        donut.deleteLater()

    def test_reset_returns_to_the_built_in_order(self):
        base = [c["id"] for c in classify_files_chapters(["a.pdf"], assume_exists=True)[1]]
        dialog = menu_order.MenuOrderDialog([("PDF", "a.pdf")], {"PDF": {"": list(reversed(base))}}, [])
        self.assertEqual(dialog.chapter_list.ids(), list(reversed(base)))
        dialog._reset()
        self.assertEqual(dialog.chapter_list.ids(), base)
        self.assertEqual(dialog.result_settings()[0], {})
        translate_qt_tree(dialog, "en")
        self.assertEqual(dialog.windowTitle(), "Dropora — Arrange Donut Menu")
        dialog.deleteLater()


class CropSizeTests(Case):
    def dialog(self, size=(800, 600)):
        path = self.path("a.png")
        Image.effect_noise(size, 60).convert("RGB").save(path)
        dialog = CropToolDialog(path, dict(wc.DEFAULT_CONFIG))
        self.addCleanup(dialog.deleteLater)
        return dialog

    def output(self, dialog):
        return crop_tool.render_crop(dialog.pil_img, dialog._spec())

    def test_circle_with_an_exact_diameter(self):
        dialog = self.dialog()
        dialog.cb_mode.setCurrentIndex(MODE_CIRCLE)
        dialog.sp_crop_w.setValue(256)
        dialog._apply_custom_size()
        self.assertEqual(self.output(dialog).size, (256, 256))

    def test_circle_scaled_to_a_larger_result(self):
        dialog = self.dialog()
        dialog.cb_mode.setCurrentIndex(MODE_CIRCLE)
        dialog.chk_scale.setChecked(True)
        dialog.cb_units.setCurrentIndex(3)
        dialog.sp_cm_w.setValue(4)
        dialog._apply_custom_size()
        result = self.output(dialog)
        self.assertEqual(result.size, (1200, 1200))
        self.assertEqual((result.getpixel((0, 0))[3], result.getpixel((600, 600))[3]), (0, 255))

    def test_scaled_rectangle_keeps_its_proportions_when_moved(self):
        dialog = self.dialog()
        dialog.chk_scale.setChecked(True)
        dialog.sp_crop_w.setValue(2500)
        dialog.sp_crop_h.setValue(1000)
        dialog._apply_custom_size()
        left, top, right, bottom = dialog.canvas.custom_box
        self.assertAlmostEqual((right - left) / float(bottom - top), 2.5, delta=0.02)
        dialog.canvas.move_selection(5, 5)
        self.assertEqual(self.output(dialog).size, (2500, 1000))
        dialog.chk_scale.setChecked(False)
        self.assertEqual(dialog.sp_crop_w.value(), 800)

    def test_custom_ratio_and_undo(self):
        dialog = self.dialog()
        dialog.cb_ratio.setCurrentIndex(crop_tool.CUSTOM_RATIO)
        self.assertFalse(dialog.ratio_row.isHidden())
        dialog.sp_ratio_w.setValue(3)
        dialog.sp_ratio_h.setValue(1)
        left, top, right, bottom = dialog.canvas.custom_box
        self.assertAlmostEqual((right - left) / float(bottom - top), 3, delta=0.03)
        dialog._navigate(-1)
        self.assertEqual(dialog.sp_ratio_h.value(), 5)

    def test_units_keep_the_real_length(self):
        dialog = self.dialog()
        dialog.cb_units.setCurrentIndex(1)
        dialog.sp_cm_w.setValue(5.08)
        dialog.cb_units.setCurrentIndex(3)
        self.assertAlmostEqual(dialog.sp_cm_w.value(), 2.0, places=2)
        dialog.cb_units.setCurrentIndex(2)
        self.assertAlmostEqual(dialog.sp_cm_w.value(), 50.8, places=1)

    def test_exact_size_stays_near_the_selection(self):
        dialog = self.dialog()
        dialog.canvas.custom_box = (0, 0, 200, 200)
        dialog.sp_crop_w.setValue(100)
        dialog.sp_crop_h.setValue(100)
        dialog._apply_custom_size()
        self.assertEqual(dialog.canvas.custom_box, (50, 50, 150, 150))


class AboutTests(unittest.TestCase):
    def test_documents_and_system_summary(self):
        for name in ("CHANGELOG.md", "THIRD_PARTY_NOTICES.md", "LICENSE", about_page.UPSTREAM_LICENSE):
            dialog = about_page.DocumentDialog("x", name, "Tutup")
            self.assertGreater(len(dialog.view.toPlainText()), 300)
            dialog.deleteLater()
        summary = about_page.system_summary(dict(wc.DEFAULT_CONFIG))
        self.assertIn(about_page.APP_VERSION, summary)
        self.assertNotIn(os.path.expanduser("~"), summary)

    def test_page_has_text_in_both_languages(self):
        from filee_core.main_window import MainDashboardWindow
        for language, word in (("id", "Asal, Privasi, dan Lisensi"), ("en", "Origin, Privacy and License")):
            window = MainDashboardWindow(dict(wc.DEFAULT_CONFIG, language=language), [], wc.active_theme_palette())
            texts = [label.text() for label in window.about_page.findChildren(QtWidgets.QLabel)]
            self.assertIn(word, texts)
            # The original project must stay credited.
            self.assertTrue(any("github.com/KnifeLemon/Filee" in text for text in texts))
            self.assertFalse([text for text in texts if text.startswith("about_")])
            window.deleteLater()


if __name__ == "__main__":
    unittest.main()
