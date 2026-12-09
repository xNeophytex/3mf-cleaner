"""Tests für Stufe 2: Einstellungen, Rückgängig, Autostart-Befehl und Ordnerüberwachung.

Start:  python -m unittest discover -s tests -v
(Die Oberfläche selbst wird hier nicht getestet, nur die Logik dahinter.)
"""
import json
import os
import sys
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_core import Base, make_3mf, names  # noqa: E402
from threemf_cleaner import autostart, config, i18n, journal, undo, updates, watcher  # noqa: E402
from threemf_cleaner.core import Options, clean_file  # noqa: E402


class HomeMixin:
    """Jeder Test bekommt einen eigenen Datenordner (Einstellungen, Protokoll, Merkliste)."""

    def setUp(self):
        super().setUp()
        p = mock.patch.dict(os.environ, {"THREEMF_CLEANER_HOME": str(self.dir / "data")})
        p.start()
        self.addCleanup(p.stop)

    def clean_and_record(self, path, **kw):
        res = clean_file(path, self.opts(**kw))
        journal.record(res)
        return res


class TestConfig(HomeMixin, Base):
    def test_roundtrip(self):
        s = config.Settings(watch_enabled=True, watch_folders=["D:\\a", "D:\\b"], theme="light",
                            strip_paint=True, backup_dir="X:\\Sicherung")
        config.save(s)
        self.assertEqual(config.load(), s)

    def test_defaults_when_missing_or_broken(self):
        self.assertEqual(config.load(), config.Settings())
        config.config_path().parent.mkdir(parents=True)
        config.config_path().write_text("{kaputt", encoding="utf-8")
        self.assertEqual(config.load(), config.Settings())
        config.config_path().write_text(json.dumps({"theme": "pink", "watch_enabled": "ja",
                                                    "watch_folders": ["ok", 5, "", None],
                                                    "remove_auxiliaries": False}), encoding="utf-8")
        s = config.load()
        self.assertEqual(s.theme, "dark")
        self.assertFalse(s.watch_enabled)  # falscher Typ -> Standard
        self.assertEqual(s.watch_folders, ["ok"])
        self.assertFalse(s.remove_auxiliaries)

    def test_to_options(self):
        o = config.to_options(config.Settings(backup_dir=str(self.bk)), skip_own=True)
        self.assertEqual(o.backup_dir, self.bk)
        self.assertTrue(o.skip_own)
        self.assertEqual(config.to_options(config.Settings()).backup_dir, self.dir / "data" / "Sicherung")


class TestUndo(HomeMixin, Base):
    def test_undo_3mf(self):
        p = self.work / "a.3mf"
        make_3mf(p)
        orig = p.read_bytes()
        res = self.clean_and_record(p)
        self.assertEqual(res.status, "cleaned")
        e = undo.undoable()
        self.assertEqual(Path(e["source"]), p)
        ok, msg = undo.undo(e)
        self.assertTrue(ok, msg)
        self.assertEqual(p.read_bytes(), orig)
        self.assertTrue(res.backup.is_file())  # Sicherung bleibt erhalten
        self.assertIsNone(undo.undoable())
        self.assertEqual(self.leftovers(), [])

    def test_undo_zip_case(self):
        z = self.work / "m.3mf.zip"
        make_3mf(z)
        orig = z.read_bytes()
        res = self.clean_and_record(z)
        self.assertEqual(res.output.name, "m.3mf")
        ok, msg = undo.undo(undo.undoable())
        self.assertTrue(ok, msg)
        self.assertEqual(z.read_bytes(), orig)
        self.assertFalse(res.output.exists())

    def test_undo_in_reverse_order(self):
        a, b = self.work / "a.3mf", self.work / "b.3mf"
        make_3mf(a), make_3mf(b)
        self.clean_and_record(a)
        self.clean_and_record(b)
        self.assertEqual(Path(undo.undoable()["source"]).name, "b.3mf")
        self.assertTrue(undo.undo(undo.undoable())[0])
        self.assertEqual(Path(undo.undoable()["source"]).name, "a.3mf")
        self.assertTrue(undo.undo(undo.undoable())[0])
        self.assertIsNone(undo.undoable())

    def test_refuses_if_changed_since(self):
        p = self.work / "a.3mf"
        make_3mf(p)
        self.clean_and_record(p)
        with open(p, "ab") as fh:
            fh.write(b"neu bearbeitet")
        after = p.read_bytes()
        ok, msg = undo.undo(undo.undoable())
        self.assertFalse(ok)
        self.assertEqual(p.read_bytes(), after)

    def test_refuses_without_backup_or_folder(self):
        p = self.work / "a.3mf"
        make_3mf(p)
        res = self.clean_and_record(p)
        cleaned = p.read_bytes()
        res.backup.unlink()
        ok, msg = undo.undo(undo.undoable())
        self.assertFalse(ok)
        self.assertEqual(p.read_bytes(), cleaned)
        self.assertFalse(undo.undo({"backup": "x"})[0])
        self.assertFalse(undo.undo({})[0])

    def test_refuses_if_zip_name_is_taken(self):
        z = self.work / "m.zip"
        make_3mf(z)
        res = self.clean_and_record(z)
        z.write_bytes(b"jemand hat eine neue Datei angelegt")
        ok, msg = undo.undo(undo.undoable())
        self.assertFalse(ok)
        self.assertEqual(z.read_bytes(), b"jemand hat eine neue Datei angelegt")
        self.assertTrue(res.output.exists())

    def test_old_journal_lines_without_id(self):
        journal.append_journal({"time": "t1", "source": str(self.work / "x.3mf"), "output": None,
                                "backup": str(self.work / "x.3mf"), "size_after": 1})
        self.assertEqual(undo.undoable()["time"], "t1")


class TestAutostart(unittest.TestCase):
    def test_command(self):
        cmd = autostart.command()
        self.assertIn("--tray", cmd)
        self.assertIn("cleaner.py", cmd)
        self.assertTrue(cmd.startswith('"'))
        with mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch.object(sys, "executable", "C:\\Programme\\3MF Cleaner\\3MF Cleaner.exe"):
            self.assertEqual(autostart.command(), '"C:\\Programme\\3MF Cleaner\\3MF Cleaner.exe" --tray')

    def test_support_flag(self):
        # Windows, Linux und macOS haben je ein eigenes Backend.
        supported_here = (sys.platform == "win32" or sys.platform == "darwin"
                          or sys.platform.startswith("linux"))
        self.assertEqual(autostart.supported(), supported_here)
        with mock.patch.object(sys, "platform", "freebsd"):  # kein Backend vorhanden
            self.assertFalse(autostart.supported())
            self.assertFalse(autostart.is_enabled())
            with self.assertRaises(OSError):
                autostart.set_enabled(True)


@unittest.skipIf(watcher.Observer is None, "watchdog ist nicht installiert")
class TestWatcher(HomeMixin, Base):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(watcher, "STABLE_INTERVAL", 0.05)
        p.start()
        self.addCleanup(p.stop)
        self.results = []
        self.lock = threading.Lock()
        self.settings = config.Settings(watch_enabled=True, watch_folders=[str(self.work)],
                                        backup_dir=str(self.bk))
        self.w = watcher.Watcher(lambda: self.settings, self.collect)
        self.addCleanup(self.w.shutdown)

    def collect(self, res):
        with self.lock:
            self.results.append(res)

    def wait(self, n, timeout=15.0):
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:
                if len(self.results) >= n:
                    return True
            time.sleep(0.05)
        return False

    def count(self):
        with self.lock:
            return len(self.results)

    def start(self):
        self.w.start()
        self.assertTrue(self.w.running, self.w.error)

    def test_new_file_is_cleaned(self):
        self.start()
        p = self.work / "neu.3mf"
        make_3mf(p)
        self.assertTrue(self.wait(1))
        r = self.results[0]
        self.assertEqual(r.status, "cleaned", r.message)
        # Einstellungen weg; nur das Vorschaubild bleibt (Standard)
        self.assertEqual([n for n in names(p) if n.startswith("Metadata/")], ["Metadata/plate_1.png"])
        self.assertTrue(r.backup.is_file())
        time.sleep(1.0)
        self.assertEqual(self.count(), 1)  # keine Schleife durch eigene Änderung
        self.assertTrue(journal.log_path().is_file())

    def test_zip_text_and_own_file(self):
        self.start()
        make_3mf(self.work / "wa.zip")
        (self.work / "text.txt").write_text("x")
        own = self.work / "eigen.3mf"
        make_3mf(own, own=True)
        before = own.read_bytes()
        self.assertTrue(self.wait(2))
        time.sleep(0.5)
        by = {r.source.name: r for r in self.results}
        self.assertEqual(by["wa.zip"].status, "cleaned")
        self.assertEqual(by["eigen.3mf"].status, "skipped")
        self.assertEqual(own.read_bytes(), before)
        self.assertTrue((self.work / "wa.3mf").exists())
        self.assertNotIn("text.txt", by)

    def test_backup_folder_inside_watched_folder(self):
        self.settings.watch_subfolders = True
        self.settings.backup_dir = str(self.work / "Sicherung")
        self.start()
        make_3mf(self.work / "a.3mf")
        self.assertTrue(self.wait(1))
        time.sleep(1.2)
        self.assertEqual(self.count(), 1)
        self.assertEqual(len(list((self.work / "Sicherung").iterdir())), 1)

    def test_pause_and_scan(self):
        self.start()
        self.w.pause(3600)
        self.assertTrue(self.w.paused())
        make_3mf(self.work / "p.3mf")
        time.sleep(1.0)
        self.assertEqual(self.count(), 0)
        self.w.resume()
        self.assertFalse(self.w.paused())
        self.assertEqual(self.w.scan_now(), 1)
        self.assertTrue(self.wait(1))
        self.assertEqual(self.results[0].status, "cleaned")

    def test_waits_for_file_that_is_still_growing(self):
        self.start()
        src = self.dir / "voll.3mf"
        make_3mf(src)
        data = src.read_bytes()
        target = self.work / "wachsend.3mf"
        step = max(1, len(data) // 25)
        with open(target, "wb") as fh:
            for i in range(0, len(data), step):
                fh.write(data[i:i + step])
                fh.flush()
                time.sleep(0.02)
        self.assertTrue(self.wait(1))
        self.assertEqual(self.results[0].status, "cleaned", self.results[0].message)

    def test_subfolders_only_when_enabled(self):
        sub = self.work / "unter"
        sub.mkdir()
        self.start()
        make_3mf(sub / "x.3mf")
        time.sleep(1.0)
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.w.scan_now(), 0)
        self.settings.watch_subfolders = True
        self.start()
        self.assertEqual(self.w.scan_now(), 1)
        self.assertTrue(self.wait(1))

    def test_missing_folder_and_shutdown(self):
        self.settings.watch_folders = [str(self.dir / "gibtsnicht")]
        self.w.start()
        self.assertFalse(self.w.running)
        t0 = time.time()
        self.w.shutdown()
        self.assertLess(time.time() - t0, 5)

    def test_ignore_helper(self):
        self.start()
        p = self.work / "r.3mf"
        make_3mf(p)
        self.w.ignore(p)
        time.sleep(1.0)
        self.assertEqual(self.count(), 0)
        self.assertTrue(any(n.startswith("Metadata/") for n in names(p)))


class TestService(Base):
    def test_expand_paths_removes_duplicates(self):
        from threemf_cleaner import service

        make_3mf(self.work / "a.3mf")
        make_3mf(self.work / "b.zip")
        (self.work / "c.txt").write_text("x")
        got = service.expand_paths([str(self.work / "a.3mf"), str(self.work)])
        self.assertEqual([p.name for p in got], ["a.3mf", "b.zip"])
        only = service.expand_paths([str(self.work)], detect_zip=False)
        self.assertEqual([p.name for p in only], ["a.3mf"])


def _import_app():
    try:
        from threemf_cleaner import app
        return app
    except Exception:  # noqa: BLE001
        return None


@unittest.skipIf(_import_app() is None, "customtkinter/Tk ist nicht verfügbar")
class TestTrayMenu(unittest.TestCase):
    """Prüft die Verdrahtung des Tray-Menüs mit einem nachgebauten pystray (ohne echtes Tray)."""

    def setUp(self):
        i18n.set_language(i18n.DEFAULT)  # Menütexte sind deutsch erwartet

    def test_menu_wiring_with_fake_pystray(self):
        import queue
        import types
        from types import SimpleNamespace

        app = _import_app()

        class Item:
            def __init__(self, text, action=None, checked=None, default=False):
                self.text, self.action, self.checked, self.default = text, action, checked, default

        class Menu:
            SEPARATOR = object()

            def __init__(self, *items):
                self.items = items

        class Icon:
            def __init__(self, name, image, title, menu):
                self.menu, self.title = menu, title

        fake = types.ModuleType("pystray")
        fake.Menu, fake.MenuItem, fake.Icon = Menu, Item, Icon
        calls = []
        stub = SimpleNamespace(
            ui_q=queue.Queue(), tray=None, settings=config.Settings(watch_enabled=True),
            watcher=SimpleNamespace(pause=lambda s: calls.append(("pause", s)),
                                    resume=lambda: calls.append("resume")),
            refresh=lambda: calls.append("refresh"), show_main=lambda: calls.append("show"),
            toggle_watch_from_tray=lambda: calls.append("toggle"), scan_now=lambda: calls.append("scan"),
            open_settings=lambda: calls.append("settings"), open_info=lambda: calls.append("info"),
            quit=lambda: calls.append("quit"))
        with mock.patch.dict(sys.modules, {"pystray": fake}):
            app.App._build_tray(stub)
        self.assertIsNotNone(stub.tray)
        items = {i.text: i for i in stub.tray.menu.items if isinstance(i, Item)}
        self.assertEqual(list(items), ["Öffnen", "Ordnerüberwachung", "Pausieren", "Jetzt alle prüfen",
                                       "Einstellungen", "Info", "Beenden"])
        self.assertTrue(items["Öffnen"].default)
        self.assertTrue(items["Ordnerüberwachung"].checked(None))
        for text in ("Öffnen", "Jetzt alle prüfen", "Einstellungen", "Info", "Beenden", "Ordnerüberwachung"):
            items[text].action(None, None)  # pystray ruft mit (icon, item) auf
        sub = {i.text: i for i in items["Pausieren"].action.items}
        for text in ("1 Stunde", "Bis zum Neustart", "Fortsetzen"):
            sub[text].action()
        while not stub.ui_q.empty():
            stub.ui_q.get()()
        self.assertEqual(calls[:6], ["show", "scan", "settings", "info", "quit", "toggle"])
        self.assertIn(("pause", 3600), calls)
        self.assertIn(("pause", None), calls)
        self.assertIn("resume", calls)

    def test_icon_image(self):
        img = _import_app().make_icon_image()
        self.assertEqual(img.size, (64, 64))


class TestUpdates(unittest.TestCase):
    def test_parse_version(self):
        self.assertEqual(updates.parse_version("v0.2.1"), (0, 2, 1))
        self.assertEqual(updates.parse_version("0.2"), (0, 2, 0))
        self.assertEqual(updates.parse_version("1.10.0"), (1, 10, 0))

    def test_is_newer_numeric(self):
        self.assertTrue(updates.is_newer("v0.10.0", "0.9.0"))  # 10 > 9, nicht Zeichen-für-Zeichen
        self.assertTrue(updates.is_newer("1.0.0", "0.1.0"))
        self.assertFalse(updates.is_newer("0.1.0", "0.1.0"))  # gleiche Version -> nicht neuer
        self.assertFalse(updates.is_newer("v0.0.9", "0.1.0"))

    def test_check_returns_newer(self):
        with mock.patch.object(updates, "fetch_latest", return_value="v0.2.0"):
            self.assertEqual(updates.check("0.1.0"), "0.2.0")

    def test_check_none_when_current_or_missing(self):
        with mock.patch.object(updates, "fetch_latest", return_value="v0.1.0"):
            self.assertIsNone(updates.check("0.1.0"))
        with mock.patch.object(updates, "fetch_latest", return_value=None):
            self.assertIsNone(updates.check("0.1.0"))

    def test_check_raises_on_network_error(self):
        """Der Aufrufer entscheidet über Fehler -> check reicht sie weiter."""
        with mock.patch.object(updates, "fetch_latest", side_effect=OSError("kein Netz")):
            with self.assertRaises(OSError):
                updates.check("0.1.0")

    def test_no_network_by_default(self):
        self.assertFalse(config.Settings().check_updates)


if __name__ == "__main__":
    unittest.main()
