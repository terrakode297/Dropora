# -*- coding: utf-8 -*-
"""Computer check, engines, e-books, e-mail, PDF tidying, signing and AI background removal (1.5.0)."""

import hashlib
import io
import os
import shutil
import tarfile
import tempfile
import unittest
import zipfile
from email.message import EmailMessage
from unittest.mock import patch

import fitz
import numpy
from PIL import Image, ImageDraw
from PyQt5 import QtWidgets

from _common import app, wc
from filee_core import (converters, downloads, engine_setup, extra_actions, extra_ops, features, metadata_tool,
                        pdf_sign, presets, profiles, system_check)
from test_completed_features import font

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def computer(windows=(10, 0, 26100), ram=16.0, cores=8, disk=200.0):
    return system_check.System(windows, 0, True, ram, cores, disk)


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def path(self, name):
        return os.path.join(self.dir, name)

    def convert(self, source, action, ok=True):
        worker = converters.ConversionWorker([source], action, dict(wc.DEFAULT_CONFIG))
        result = []
        worker.finished_batch.connect(lambda *args: result.append(args))
        worker.run()
        self.assertEqual(result[0][0], ok, result[0][1])
        return result[0][3][0] if ok else result[0][1]

    def pdf(self, pages=5, name="a.pdf", **size):
        with fitz.open() as document:
            for number in range(pages):
                document.new_page(**size).insert_text((72, 72), "Halaman {0}".format(number + 1), fontsize=20)
            document.save(self.path(name))
        return self.path(name)


class ComputerTests(Case):
    def levels(self, system):
        return {item.key: features.verdict(item, system)[:2] for item in features.FEATURES}

    def test_strong_weak_and_old_computers(self):
        self.assertEqual({level for level, _why in self.levels(computer()).values()}, {"ok"})
        weak = self.levels(computer((6, 1, 7601), ram=1.0, cores=1))
        self.assertEqual(weak["core"][0], "ok")
        self.assertEqual(weak["ai"], ("no", "ram_min"))
        self.assertEqual(weak["ghostscript"], ("slow", "cpu"))
        self.assertEqual(self.levels(computer((6, 1, 7601)))["ffmpeg"][0], "ok")
        self.assertEqual(self.levels(computer(disk=0.05))["pandoc"], ("no", "disk"))
        # "2 GB" computers report a bit less.
        self.assertEqual(self.levels(computer(ram=1.86))["ai"][0], "slow")

    def test_summary_never_contradicts_the_list(self):
        self.assertEqual(system_check.tier(computer()), "full")
        self.assertEqual(system_check.tier(computer(ram=8, cores=2)), "medium")
        self.assertEqual(system_check.tier(computer(ram=1)), "light")

    def test_installer_uses_the_same_list(self):
        with open(os.path.join(ROOT, "installer", "features.iss"), encoding="utf-8") as source:
            self.assertEqual(source.read().replace("\r\n", "\n"), features.setup_script())

    def test_setup_choices_are_used_once_and_only_when_they_fit(self):
        path = os.path.join(wc.DATA_DIR, features.CHOICES_FILE)
        os.makedirs(wc.DATA_DIR, exist_ok=True)
        with open(path, "w") as out:
            out.write("pandoc\r\nexiftool\r\ncore\r\nunknown\r\n")
        self.assertEqual(features.take_setup_choices(computer(disk=0.1)), ["exiftool"])
        self.assertFalse(os.path.exists(path))
        self.assertEqual(features.take_setup_choices(computer()), [])

    def test_ai_actions_disappear_where_ai_cannot_run(self):
        def ids():
            return {child["id"] for chapter in profiles.classify_files_chapters(["a.png"], assume_exists=True)[1]
                    for child in chapter["children"]}
        with patch.object(features, "_ai_usable", True):
            self.assertIn("img_remove_bg", ids())
        with patch.object(features, "_ai_usable", False):
            self.assertNotIn("img_remove_bg", ids())
            self.assertIn("img_png", ids())


class EngineTests(Case):
    def setUp(self):
        super(EngineTests, self).setUp()
        self.addCleanup(engine_setup.remove, "pandoc")

    def package(self, member="bin/pandoc.exe"):
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w:bz2") as archive:
            for name in (member, "info/licenses/COPYING", "bin/../../evil.exe", "share/man.txt"):
                info = tarfile.TarInfo(name)
                info.size = 3
                archive.addfile(info, io.BytesIO(b"abc"))
        with open(self.path("p.tar.bz2"), "wb") as out:
            out.write(data.getvalue())
        return engine_setup.Build((6, 1), "t", "https://example.com/p.tar.bz2",
                                  hashlib.sha256(data.getvalue()).hexdigest(), 1, 1)

    def test_offline_file_is_checked_and_unpacked(self):
        build = self.package()
        engine = engine_setup.ENGINES["pandoc"]._replace(builds=(build,))
        with patch.dict(engine_setup.ENGINES, {"pandoc": engine}):
            self.assertEqual(engine_setup.match_offline_file("pandoc", self.path("p.tar.bz2"), computer()), build)
            with open(self.path("wrong"), "wb") as out:
                out.write(b"something else")
            self.assertIsNone(engine_setup.match_offline_file("pandoc", self.path("wrong"), computer()))
        path = engine_setup.install_engine("pandoc", build, runs=os.path.isfile, offline=self.path("p.tar.bz2"))
        self.assertEqual(sorted(os.listdir(os.path.dirname(path))), ["COPYING", "pandoc.exe"])
        self.assertEqual(wc.find_pandoc(dict(wc.DEFAULT_CONFIG)), path)
        self.assertTrue(os.path.isfile(self.path("p.tar.bz2")), "the user's file stays")

    def test_engine_that_does_not_start_is_not_kept(self):
        with self.assertRaises(downloads.DownloadError):
            engine_setup.install_engine("pandoc", self.package(), runs=lambda _path: False,
                                        offline=self.path("p.tar.bz2"))
        self.assertEqual(engine_setup.installed("pandoc"), "")

    def test_every_build_is_pinned(self):
        for engine in engine_setup.ENGINES.values():
            self.assertEqual(engine.builds[-1].min_windows, (6, 1), "each engine needs a build for Windows 7")
            for build in engine.builds:
                self.assertRegex(build.sha256, "^[0-9a-f]{64}$")
                self.assertTrue(build.url.startswith("https://"))
        self.assertEqual(engine_setup.pick_build("pandoc", computer((6, 1, 7601))).version, "2.19.2")

    def test_missing_engine_is_explained(self):
        with open(self.path("a.eps"), "w") as out:
            out.write("%!PS\nshowpage\n")
        with patch.object(wc, "find_ghostscript", return_value=""):
            self.assertIn("Ghostscript belum terpasang", self.convert(self.path("a.eps"), "ps_pdf", ok=False))
        self.assertEqual(os.listdir(self.dir), ["a.eps"])


class DocumentTests(Case):
    def test_book_becomes_pdf_and_text(self):
        with zipfile.ZipFile(self.path("b.epub"), "w") as book:
            book.writestr("mimetype", "application/epub+zip")
            book.writestr("META-INF/container.xml", '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:'
                          'xmlns:container"><rootfiles><rootfile full-path="c.opf" media-type="application/'
                          'oebps-package+xml"/></rootfiles></container>')
            book.writestr("c.opf", '<package xmlns="http://www.idpf.org/2007/opf" version="2.0" unique-identifier="i">'
                          '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Judul</dc:title>'
                          '<dc:identifier id="i">1</dc:identifier></metadata><manifest><item id="a" href="a.xhtml" '
                          'media-type="application/xhtml+xml"/></manifest><spine><itemref idref="a"/></spine></package>')
            book.writestr("a.xhtml", '<html xmlns="http://www.w3.org/1999/xhtml"><body><h1>Bab</h1>'
                          + "<p>Isi buku.</p>" * 300 + "</body></html>")
        with fitz.open(self.convert(self.path("b.epub"), "book_pdf")) as pdf:
            self.assertGreater(len(pdf), 3)
            self.assertEqual(sum(page.get_text().count("Isi buku.") for page in pdf), 300)
        with open(self.convert(self.path("b.epub"), "book_txt"), encoding="utf-8") as text:
            self.assertIn("Isi buku.", text.read())

    def test_mail_is_safe_and_complete(self):
        mail = EmailMessage()
        mail["From"], mail["To"], mail["Subject"] = "a@b.id", "c@d.id", "Uji <x>"
        mail.set_content("teks")
        mail.clear_content()
        mail.set_content('<p>Halo é</p><script>alert(1)</script><img src="http://x/y.png">', subtype="html")
        for _twice in range(2):
            mail.add_attachment(b"isi", maintype="application", subtype="octet-stream", filename="..\\../data.txt")
        with open(self.path("m.eml"), "wb") as out:
            out.write(bytes(mail))
        with open(self.convert(self.path("m.eml"), "mail_html"), encoding="utf-8") as page:
            markup = page.read()
        self.assertIn("Halo é", markup)
        self.assertNotIn("alert", markup)
        self.assertNotIn("http://x", markup)
        with zipfile.ZipFile(self.convert(self.path("m.eml"), "mail_files")) as archive:
            self.assertEqual(archive.namelist(), ["data.txt", "data (2).txt"])
        with fitz.open(self.convert(self.path("m.eml"), "mail_pdf")) as pdf:
            self.assertIn("Halo é", pdf[0].get_text())

    def test_private_pdf_data_is_gone(self):
        source = self.pdf(2)
        with fitz.open(source) as pdf:
            pdf.set_metadata({"author": "Budi", "title": "Rahasia"})
            pdf.embfile_add("lampiran.txt", b"x")
            pdf[0].add_text_annot((90, 90), "catatan")
            pdf.save(self.path("p.pdf"))
        with fitz.open(self.convert(self.path("p.pdf"), "pdf_clean")) as pdf:
            self.assertFalse(pdf.metadata["author"] or pdf.metadata["title"] or pdf.embfile_count())
            self.assertIsNone(pdf[0].first_annot)
            self.assertIn("Halaman 1", pdf[0].get_text())

    def test_sheets_and_picture_pages(self):
        source = self.pdf(5)
        with fitz.open(self.convert(source, "pdf_2up")) as pdf:
            self.assertEqual(len(pdf), 3)
            self.assertGreater(pdf[0].rect.width, pdf[0].rect.height)
        with fitz.open(self.convert(source, "pdf_4up")) as pdf:
            self.assertEqual([page.get_text().split() for page in pdf][1], ["Halaman", "5"])
        with fitz.open(self.convert(source, "pdf_raster")) as pdf:
            self.assertEqual((len(pdf), pdf[0].get_text(), pdf[0].rect), (5, "", fitz.paper_rect("a4")))

    def test_empty_pages_do_not_stop_the_sheets(self):
        with fitz.open() as pdf:
            pdf.new_page()
            pdf.new_page().insert_text((72, 72), "dua")
            pdf.save(self.path("e.pdf"))
        with fitz.open(self.convert(self.path("e.pdf"), "pdf_2up")) as pdf:
            self.assertEqual(pdf[0].get_text().strip(), "dua")

    def test_tilted_gray_scan_becomes_straight_and_white(self):
        page = Image.new("RGB", (1240, 900), (225, 220, 210))
        draw = ImageDraw.Draw(page)
        for row in range(9):
            draw.text((90, 80 + row * 85), "Baris tulisan nomor {0} pada halaman ini".format(row), font=font(36), fill=(40, 40, 40))
        shade = numpy.linspace(0.6, 1, 1240)[None, :, None]
        tilted = page.rotate(2.4, fillcolor=(225, 220, 210), resample=Image.BICUBIC)
        clean = extra_ops.tidy_scan(Image.fromarray((numpy.asarray(tilted) * shade).astype("uint8")))
        pixels = numpy.asarray(clean)
        self.assertGreater(numpy.percentile(pixels, 60), 250)
        rows = (pixels < 100).sum(axis=1)
        self.assertGreater((rows == 0).sum(), 350, "straight lines leave empty rows between them")


class PictureTests(Case):
    def test_private_spans(self):
        def found(text):
            return [text[a:b].strip() for a, b in extra_ops.private_spans(text)]
        self.assertEqual(found("Email budi@contoh.co.id ya"), ["budi@contoh.co.id"])
        self.assertEqual(found("HP 0812-3456-7890"), ["0812-3456-7890"])
        self.assertEqual(found("Kartu 4111 1111 1111 1111"), ["4111 1111 1111 1111"])
        self.assertEqual(found("Tanggal 12-05-2026, Rp 250.000, no 123"), [])

    def test_private_data_is_covered(self):
        picture = Image.new("RGB", (1200, 420), "white")
        draw = ImageDraw.Draw(picture)
        draw.text((60, 60), "Nama: Budi Santoso", font=font(44), fill="black")
        draw.text((60, 220), "Email: budi@contoh.co.id", font=font(44), fill="black")
        hidden, count = extra_ops.hide_private(picture)
        self.assertEqual(count, 1)
        self.assertEqual(hidden.crop((0, 0, 1200, 180)).tobytes(), picture.crop((0, 0, 1200, 180)).tobytes())
        self.assertEqual(hidden.getpixel((400, 245)), (0, 0, 0))

    def test_ai_separates_a_subject(self):
        size = (640, 480)
        picture = Image.new("RGB", size, (205, 220, 235))
        draw = ImageDraw.Draw(picture)
        draw.ellipse((220, 60, 420, 260), fill=(200, 60, 40))
        draw.rectangle((190, 240, 450, 470), fill=(180, 40, 40))
        result = extra_ops.remove_background(picture)
        self.assertEqual((result.mode, result.size), ("RGBA", size))
        self.assertGreater(result.getpixel((320, 300))[3], 200)
        self.assertLess(result.getpixel((20, 20))[3], 40)

    def test_new_actions_have_labels_and_formats(self):
        names = {row[0] for row in profiles.ALL_PRESET_ACTIONS}
        for action in extra_actions.EXTRA_ACTIONS:
            self.assertIn(action, names)
        for name, kind in (("a.epub", "E-book"), ("a.eml", "Email"), ("a.eps", "EPS")):
            self.assertEqual(profiles.classify_files_chapters([name], assume_exists=True)[0], kind)
        markup = profiles.classify_files_chapters(["a.odt"], assume_exists=True)[1]
        self.assertNotIn("doc_odt", [child["id"] for chapter in markup for child in chapter["children"]])


class SignTests(Case):
    def test_signature_lands_where_it_was_placed_on_turned_pages(self):
        ink = Image.new("RGBA", (200, 100), (200, 0, 0, 255))
        ink.paste((0, 0, 200, 255), (0, 0, 100, 100))
        for rotation in (0, 90, 180, 270):
            source = self.pdf(2, "r{0}.pdf".format(rotation))
            with fitz.open(source) as pdf:
                pdf[1].set_rotation(rotation)
                pdf.saveIncr()
            signed = pdf_sign.sign_pdf(source, ink, (0.5, 0.25, 0.2), [1], dict(wc.DEFAULT_CONFIG))
            with fitz.open(signed) as pdf:
                self.assertEqual(pdf[0].get_images(), [])
                pixels = pdf[1].get_pixmap()
                left, top, width = int(pixels.width * .5), int(pixels.height * .25), pixels.width * .2
                self.assertGreater(pixels.pixel(int(left + width * .25), int(top + width * .25))[2], 150, rotation)
                self.assertGreater(pixels.pixel(int(left + width * .75), int(top + width * .25))[0], 150, rotation)
                self.assertEqual(pixels.pixel(left - 6, top + 4), (255, 255, 255), rotation)

    def test_photo_loses_its_paper(self):
        photo = Image.new("RGB", (600, 300), (190, 185, 175))
        ImageDraw.Draw(photo).line((60, 220, 250, 80, 400, 230, 540, 90), fill=(30, 30, 60), width=9)
        photo.save(self.path("ttd.jpg"), quality=92)
        cut = pdf_sign.signature_from_photo(self.path("ttd.jpg"), "#1237a6")
        self.assertLess(cut.width, 520)
        alpha = numpy.asarray(cut.getchannel("A"))
        self.assertLess((alpha > 40).mean(), 0.2)
        self.assertEqual(cut.getpixel((cut.width // 2, cut.height // 2))[:3], (18, 55, 166))

    def test_dialog_types_and_saves(self):
        dialog = pdf_sign.SignPdfDialog(self.pdf(3), dict(wc.DEFAULT_CONFIG))
        self.assertFalse(dialog.btn_save.isEnabled())
        dialog.cb_kind.setCurrentIndex(1)
        dialog.ed_name.setText("Budi")
        self.assertTrue(dialog.btn_save.isEnabled())
        dialog.chk_all.setChecked(True)
        dialog._save()
        with fitz.open(dialog.output_path) as pdf:
            self.assertTrue(all(page.get_images() for page in pdf))
        dialog.deleteLater()


class MetadataTests(Case):
    def test_only_wanted_fields_are_sent(self):
        Image.new("RGB", (20, 20)).save(self.path("a.jpg"))
        sent = []

        class Done(object):
            returncode, stdout, stderr = 0, b"    1 image files updated\n", b""

        def fake(_program, arguments):
            sent.append(arguments)
            return Done
        with patch.object(metadata_tool, "_run", fake):
            made = metadata_tool.write_copy("x", self.path("a.jpg"), {"title": "Dua\nbaris", "author": ""}, True,
                                            dict(wc.DEFAULT_CONFIG))
            self.assertEqual(os.path.basename(made), "a_metadata.jpg")
            self.assertEqual(sent[0][:2], ["-Title=Dua baris", "-Artist="])
            self.assertIn("-gps:all=", sent[0])
            with self.assertRaises(ValueError):
                metadata_tool.write_copy("x", self.path("a.jpg"), {"date": "kemarin"}, False, dict(wc.DEFAULT_CONFIG))
        self.assertEqual(sorted(os.listdir(self.dir)), ["a.jpg", "a_metadata.jpg"])


if __name__ == "__main__":
    unittest.main()
