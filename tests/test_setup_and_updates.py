# -*- coding: utf-8 -*-
"""Computer check, verified downloads, engine setup, update card, direct donut."""
import hashlib
import io
import os
import shutil
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from _common import app, wc
from filee_core import downloads, engine_setup, system_check, update_checker, update_ui
from filee_core.donut_menu import DonutMenuWidget
from filee_core.system_check import System


class FakeResponse(io.BytesIO):
    def __init__(self, data, length=None):
        super(FakeResponse, self).__init__(data)
        self.headers = {"Content-Length": str(len(data) if length is None else length)}


def computer(windows=(10, 0, 19045), ram=8.0, disk=50.0, cores=4):
    return System(windows, 1, True, ram, cores, disk)


class SystemCheckTests(unittest.TestCase):
    def test_reads_this_computer(self):
        system = system_check.read_system(tempfile.gettempdir())
        self.assertGreater(system.ram_gb, 0.2)
        self.assertGreater(system.disk_free_gb, 0)
        self.assertTrue(system_check.windows_name(system))

    def test_verdicts_explain_themselves(self):
        self.assertEqual(system_check.judge(computer((6, 1, 7601)), (10, 0)), ("no", "windows", "Windows 10"))
        self.assertEqual(system_check.judge(computer(disk=0.1), disk_gb=1)[:2], ("no", "disk"))
        self.assertEqual(system_check.judge(computer(ram=1.9), comfortable_ram_gb=4)[:2], ("slow", "ram"))
        self.assertEqual(system_check.judge(computer(ram=3.9), comfortable_ram_gb=4).level, "ok")
        self.assertEqual(system_check.judge(System(None, 0, True, None, None, None), (10, 0), 5, 8).level, "ok")

    def test_names_and_tiers(self):
        for windows, name in (((6, 1, 7601), "Windows 7 SP1"), ((10, 0, 19045), "Windows 10"), ((10, 0, 22631), "Windows 11")):
            self.assertTrue(system_check.windows_name(computer(windows)).startswith(name))
        self.assertEqual([system_check.tier(computer(ram=r)) for r in (1.9, 3.9, 7.8)], ["light", "medium", "full"])


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.target = os.path.join(self.dir, "file.bin")
        self.data = os.urandom(700000)
        self.hash = hashlib.sha256(self.data).hexdigest()

    def fetch(self, response, **options):
        with patch.object(downloads, "open_url", return_value=response):
            return downloads.download("https://example.com/x", self.target, options.pop("sha", self.hash), **options)

    def failure(self, response, **options):
        with self.assertRaises(downloads.DownloadError) as caught:
            self.fetch(response, **options)
        self.assertEqual(os.listdir(self.dir), [])
        return caught.exception.code

    def test_good_file_is_kept(self):
        steps = []
        self.fetch(FakeResponse(self.data), progress=lambda done, total: steps.append((done, total)))
        with open(self.target, "rb") as stream:
            self.assertEqual(stream.read(), self.data)
        self.assertEqual(steps[-1], (700000, 700000))
        self.assertEqual(os.listdir(self.dir), ["file.bin"])

    def test_bad_files_leave_nothing_behind(self):
        self.assertEqual(self.failure(FakeResponse(self.data[:-1] + b"x" if self.data[-1:] != b"x" else self.data[:-1] + b"y")), "hash")
        self.assertEqual(self.failure(FakeResponse(self.data[:1000], 700000)), "network")
        self.assertEqual(self.failure(FakeResponse(self.data), max_bytes=1000), "size")

    def test_cancel_leaves_nothing_behind(self):
        with self.assertRaises(downloads.Cancelled):
            self.fetch(FakeResponse(self.data), cancelled=lambda: True)
        self.assertEqual(os.listdir(self.dir), [])

    def test_only_https(self):
        with self.assertRaises(downloads.DownloadError):
            downloads.open_url("http://example.com/x")
        with self.assertRaises(downloads.URLError):
            downloads._HttpsOnly().redirect_request(None, None, 302, "", {}, "http://example.com/x")


class EngineTests(unittest.TestCase):
    def setUp(self):
        engine_setup.remove_ffmpeg()
        self.addCleanup(engine_setup.remove_ffmpeg)

    def archive(self, member="ffmpeg-x/bin/ffmpeg.exe"):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as out:
            out.writestr(member, b"MZ test")
            out.writestr("ffmpeg-x/LICENSE", b"GPL")
            out.writestr("ffmpeg-x/bin/ffplay.exe", b"unused")
        return buffer.getvalue()

    def install(self, data, runs=lambda path: os.path.isfile(path)):
        build = engine_setup.Build((6, 1), "t", "https://example.com/f.zip", hashlib.sha256(data).hexdigest(), 1, 1)
        with patch.object(downloads, "open_url", return_value=FakeResponse(data)):
            return engine_setup.install_ffmpeg(build, runs=runs)

    def test_each_windows_gets_its_build(self):
        self.assertEqual(engine_setup.ffmpeg_build(computer((6, 1, 7601))).version, "7.1.1")
        self.assertEqual(engine_setup.ffmpeg_build(computer((6, 3, 9600))).version, "7.1.1")
        self.assertEqual(engine_setup.ffmpeg_build(computer((10, 0, 26100))).version, "8.1")
        self.assertTrue(engine_setup.libreoffice_page(computer((6, 1, 7601)))[1])
        self.assertFalse(engine_setup.libreoffice_page(computer())[1])

    def test_installed_engine_is_found_and_removable(self):
        path = self.install(self.archive())
        self.assertEqual(sorted(os.listdir(os.path.dirname(path))), ["LICENSE", "ffmpeg.exe"])
        self.assertEqual(wc.find_ffmpeg(dict(wc.DEFAULT_CONFIG)), path)
        self.assertEqual(os.listdir(os.path.dirname(os.path.dirname(path))), ["ffmpeg"])
        self.assertTrue(engine_setup.remove_ffmpeg())

    def test_engine_that_does_not_start_is_not_kept(self):
        with self.assertRaises(downloads.DownloadError) as caught:
            self.install(self.archive(), runs=lambda path: False)
        self.assertEqual(caught.exception.code, "run")
        with self.assertRaises(downloads.DownloadError):
            self.install(self.archive("other/tool.exe"))
        self.assertFalse(os.listdir(os.path.dirname(engine_setup.engine_dir("ffmpeg"))))


class UpdateTests(unittest.TestCase):
    def release(self, version="99.0", **asset):
        base = "https://github.com/o/r/releases/download/v/"
        return update_checker.parse_release({
            "tag_name": "v" + version, "html_url": "https://github.com/o/r/releases/tag/v", "body": "- **Satu**\n* [Dua](x)\nteks",
            "assets": [dict({"name": "Dropora_Setup.exe", "browser_download_url": base + "Dropora_Setup.exe"}, **asset),
                       {"name": "SHA256SUMS.txt", "browser_download_url": base + "SHA256SUMS.txt"}]})

    def manager(self, **settings):
        store = dict(wc.DEFAULT_CONFIG, **settings)
        manager = update_ui.UpdateManager(lambda: store, lambda: wc.load_palette(store))
        manager.settings_changed.connect(store.update)
        self.addCleanup(manager.close_card)
        return manager, store

    def test_hash_comes_from_the_release(self):
        text = "{0}  other.exe\n{1} *Dropora_Setup.exe\n".format("a" * 64, "B" * 64)
        self.assertEqual(update_ui.expected_hash(self.release(), lambda url: text), "b" * 64)
        self.assertEqual(update_ui.expected_hash(self.release(digest="sha256:" + "c" * 64), lambda url: ""), "c" * 64)
        with self.assertRaises(downloads.DownloadError):
            update_ui.expected_hash(self.release(), lambda url: "")

    def test_check_errors_are_translated(self):
        from urllib.error import HTTPError, URLError
        from filee_core.i18n import STRINGS
        for error, key in ((HTTPError("u", 404, "", {}, None), "upd_none"), (HTTPError("u", 403, "", {}, None), "dl_http"),
                           (URLError("x"), "dl_network")):
            with patch.object(update_checker, "open_url", side_effect=error):
                with self.assertRaises(update_checker.CheckError) as caught:
                    update_checker.fetch_latest_release("o/r")
            self.assertEqual(str(caught.exception), key)
            self.assertTrue(all(key in strings for strings in STRINGS.values()))

    def test_highlights_are_plain_text(self):
        self.assertEqual(update_ui.release_highlights(self.release()["notes"]), (["Satu", "Dua"], 0))

    def test_skipped_version_stays_quiet_until_asked(self):
        manager, store = self.manager()
        manager._on_release(self.release())
        self.assertTrue(manager.card.isVisible())
        manager.card.btn_skip.click()
        self.assertIsNone(manager.card)
        self.assertEqual(store["skipped_update"], "99.0")
        manager._on_release(self.release())
        self.assertIsNone(manager.card)
        manager._manual = True
        manager._on_release(self.release())
        self.assertIsNotNone(manager.card)

    def test_daily_check_respects_the_switch(self):
        for settings, expected in (({}, 1), ({"auto_update_check": False}, 0),
                                   ({"last_update_check": update_ui.datetime.date.today().isoformat()}, 0)):
            manager, _store = self.manager(**settings)
            with patch.object(manager, "check") as check:
                manager.check_daily()
            self.assertEqual(check.call_count, expected)

    def test_failed_download_offers_a_retry(self):
        manager, _store = self.manager()
        manager._on_release(self.release())
        manager.card.set_busy(True)
        manager._on_downloaded("", "hash")
        self.assertTrue(manager.card.btn_install.isVisible())
        self.assertIn("tidak cocok", manager.card.status.text())

    def test_installer_starts_only_after_the_download(self):
        manager, _store = self.manager()
        manager._on_release(self.release())
        quits = []
        manager.quit_requested.connect(lambda: quits.append(1))
        with patch.object(update_ui.subprocess, "Popen") as popen:
            manager._on_downloaded("C:\\x\\setup.exe", "")
        self.assertIn("/UPDATE", popen.call_args[0][0])
        self.assertEqual(quits, [1])


class SelfUpdateTests(unittest.TestCase):
    def check(self, *names, mode="installed"):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        for name in names:
            open(os.path.join(folder, name), "wb").close()
        with patch.object(update_ui.sys, "executable", os.path.join(folder, "Dropora.exe")), \
                patch.object(update_ui.sys, "frozen", True, create=True), \
                patch.object(update_ui.wc, "STORAGE_MODE", mode):
            return update_ui.can_self_update()

    def test_any_numbered_uninstaller_counts(self):
        self.assertTrue(self.check("Dropora.exe", "unins000.exe"))
        self.assertTrue(self.check("Dropora.exe", "unins001.exe"))

    def test_copies_without_setup_do_not_replace_themselves(self):
        self.assertFalse(self.check("Dropora.exe", "unins000.dat"))
        self.assertFalse(self.check("Dropora.exe", "unins000.exe", mode="portable"))


class DirectDonutTests(unittest.TestCase):
    def test_formats_open_first_and_categories_stay_reachable(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        path = os.path.join(folder, "x.jpg")
        open(path, "wb").close()
        wheel = DonutMenuWidget(wc.load_theme_palette("nord.json", "dark"))
        for direct, chapter in ((False, -1), (True, 0)):
            wheel.apply_look(dict(wc.DEFAULT_CONFIG, donut_direct=direct))
            wheel.popup_at([path], 300, 300)
            self.assertEqual(wheel.active_chapter_idx, chapter)
        self.assertEqual(wheel.chapters[0]["id"], "chap_convert")
        wheel.grab()
        wheel.go_back_to_chapters()
        self.assertGreater(len(wheel.actions), 1)
        wheel.hide()


if __name__ == "__main__":
    unittest.main()
