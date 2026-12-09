"""Tests für Stufe 3: Explorer-Menü, Sammeln mehrerer Dateien, Symbol, Build-Werkzeuge.

Start:  python -m unittest discover -s tests -v
"""
import importlib.util
import os
import socket
import sys
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "tools"))

from test_core import Base, make_3mf, names  # noqa: E402
from test_stage2 import HomeMixin  # noqa: E402
from threemf_cleaner import cli, config, i18n, icon, menurun, shellmenu  # noqa: E402
from threemf_cleaner.integration import windows as win_backend  # noqa: E402

import make_icon  # noqa: E402
import make_portable  # noqa: E402
import make_version_info  # noqa: E402


def load_build_module():
    spec = importlib.util.spec_from_file_location("tools_build", HERE.parent / "tools" / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeWinreg:
    """Kleine Registry im Speicher, damit die Menü-Logik auch ohne Windows prüfbar ist."""
    HKEY_CURRENT_USER = "HKCU"
    KEY_WRITE = 2
    REG_SZ = 1

    class _Key:
        def __init__(self, store, path):
            self.store, self.path = store, path

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def __init__(self):
        self.keys = {}

    def CreateKeyEx(self, root, path, reserved, access):
        self.keys.setdefault(path, {})
        return FakeWinreg._Key(self.keys, path)

    def SetValueEx(self, key, name, res, typ, value):
        key.store[key.path][name] = value

    def OpenKey(self, root, path, *a):
        if path not in self.keys:
            raise FileNotFoundError(path)
        return FakeWinreg._Key(self.keys, path)

    def CloseKey(self, key):
        pass

    def DeleteKey(self, root, path):
        if path not in self.keys:
            raise FileNotFoundError(path)
        if any(k.startswith(path + "\\") for k in self.keys):
            raise OSError("Schlüssel hat Unterschlüssel")
        del self.keys[path]


class TestShellMenu(unittest.TestCase):
    def setUp(self):
        i18n.set_language(i18n.DEFAULT)  # Menüeintrag ist deutsch erwartet
        self.fake = FakeWinreg()
        for p in (mock.patch.object(sys, "platform", "win32"),
                  mock.patch.dict(sys.modules, {"winreg": self.fake})):
            p.start()
            self.addCleanup(p.stop)
        self.clean = f"{win_backend.BASE}\\{win_backend.CLEAN}"
        self.open = f"{win_backend.BASE}\\{win_backend.OPEN}"

    def test_install_and_uninstall(self):
        self.assertFalse(shellmenu.is_installed())
        shellmenu.install(with_slicer=False)
        self.assertTrue(shellmenu.is_installed())
        self.assertEqual(self.fake.keys[self.clean][""], "3MF bereinigen")
        cmd = self.fake.keys[self.clean + "\\command"][""]
        self.assertTrue(cmd.endswith('--from-menu "%1"'), cmd)
        self.assertNotIn(self.open, self.fake.keys)
        shellmenu.install(with_slicer=True)
        self.assertIn("--open", self.fake.keys[self.open + "\\command"][""])
        shellmenu.install(with_slicer=False)
        self.assertNotIn(self.open, self.fake.keys)
        self.assertIn(self.clean, self.fake.keys)
        shellmenu.uninstall()
        self.assertEqual(self.fake.keys, {})
        self.assertFalse(shellmenu.is_installed())
        shellmenu.uninstall()  # zweimal ist harmlos

    def test_frozen_command_and_icon(self):
        exe = "C:\\Programme\\3MF Cleaner\\3MF Cleaner.exe"
        with mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(sys, "executable", exe):
            shellmenu.install(with_slicer=False)
        self.assertEqual(self.fake.keys[self.clean + "\\command"][""], f'"{exe}" --from-menu "%1"')
        self.assertEqual(self.fake.keys[self.clean]["Icon"], f'"{exe}",0')

    def test_script_command_points_to_cleaner_py(self):
        shellmenu.install()
        cmd = self.fake.keys[self.clean + "\\command"][""]
        self.assertIn("cleaner.py", cmd)
        self.assertTrue(cmd.startswith('"'))

    def test_not_supported_elsewhere(self):
        with mock.patch.object(sys, "platform", "freebsd"):  # kein Backend vorhanden
            self.assertFalse(shellmenu.supported())
            self.assertFalse(shellmenu.is_installed())
            with self.assertRaises(OSError):
                shellmenu.install()
            with self.assertRaises(OSError):
                shellmenu.uninstall()


class TestMenuRun(HomeMixin, Base):
    def setUp(self):
        super().setUp()
        for p in (mock.patch.object(menurun, "LEADER_PORT", 47391),
                  mock.patch.object(menurun, "COLLECT_SECONDS", 0.6)):
            p.start()
            self.addCleanup(p.stop)
        self.shown = []

    def show(self, text, warn):
        self.shown.append((text, warn))

    def test_several_calls_give_one_summary(self):
        files = []
        for n in ("a.3mf", "b.3mf", "c.3mf"):
            p = self.work / n
            make_3mf(p)
            files.append(p)
        codes = []
        threads = [threading.Thread(target=lambda f=f: codes.append(menurun.run([f], show=self.show)))
                   for f in files]
        for t in threads:
            t.start()
            time.sleep(0.08)
        for t in threads:
            t.join(15)
        self.assertEqual(len(self.shown), 1)
        text, warn = self.shown[0]
        self.assertIn("3 bereinigt", text)
        self.assertFalse(warn)
        for p in files:
            # Einstellungen weg; nur das Vorschaubild bleibt (Standard)
            self.assertEqual([n for n in names(p) if n.startswith("Metadata/")], ["Metadata/plate_1.png"])
        self.assertEqual(len(list((self.dir / "data" / "Sicherung").iterdir())), 3)
        self.assertEqual(menurun._take(), [])
        self.assertEqual(codes, [0, 0, 0])

    def test_single_file_text(self):
        p = self.work / "a.3mf"
        make_3mf(p, plates=2)
        self.assertEqual(menurun.run([p], show=self.show), 0)
        text, warn = self.shown[0]
        self.assertTrue(text.startswith("a.3mf: bereinigt"), text)
        self.assertIn("2 Platten", text)

    def test_error_is_a_warning(self):
        bad = self.work / "x.3mf"
        bad.write_text("kein zip")
        self.assertEqual(menurun.run([bad], show=self.show), 1)
        self.assertTrue(self.shown[0][1])
        self.assertEqual(bad.read_text(), "kein zip")

    def test_stale_queue_entries_are_dropped(self):
        old = self.work / "alt.3mf"
        make_3mf(old)
        menurun._add([str(old)])
        entry = next(menurun.queue_dir().glob("*.txt"))
        os.utime(entry, (time.time() - 3600, time.time() - 3600))
        new = self.work / "neu.3mf"
        make_3mf(new)
        menurun.run([new], show=self.show)
        self.assertTrue(any(n.startswith("Metadata/") for n in names(old)))  # unberührt
        self.assertEqual([n for n in names(new) if n.startswith("Metadata/")], ["Metadata/plate_1.png"])
        self.assertFalse(entry.exists())

    def test_open_in_slicer(self):
        slicer = self.dir / "slicer.exe"
        slicer.write_bytes(b"x")
        config.save(config.Settings(slicer_path=str(slicer)))
        p = self.work / "a.3mf"
        make_3mf(p)
        with mock.patch.object(menurun.subprocess, "Popen") as popen:
            menurun.run([p], open_after=True, show=self.show)
        popen.assert_called_once()
        self.assertEqual(popen.call_args[0][0], [str(slicer), str(p)])

    def test_open_without_slicer_adds_note(self):
        p = self.work / "a.3mf"
        make_3mf(p)
        with mock.patch.object(menurun.subprocess, "Popen") as popen:
            menurun.run([p], open_after=True, show=self.show)
        popen.assert_not_called()
        self.assertIn("Kein Slicer-Programm", self.shown[0][0])

    def test_follower_returns_immediately_and_leaves_entry(self):
        leader = socket.socket()
        leader.bind(("127.0.0.1", menurun.LEADER_PORT))
        try:
            p = self.work / "a.3mf"
            make_3mf(p)
            t0 = time.time()
            self.assertEqual(menurun.run([p], show=self.show), 0)
            self.assertLess(time.time() - t0, 0.5)
            self.assertEqual(self.shown, [])
            self.assertEqual(menurun._take(), [str(p)])
        finally:
            leader.close()


class TestCliRouting(HomeMixin, Base):
    def test_from_menu_flag(self):
        with mock.patch.object(menurun, "run", return_value=0) as run:
            self.assertEqual(cli.main(["--from-menu", "--open", "x.3mf"]), 0)
        run.assert_called_once_with(["x.3mf"], open_after=True)

    def test_no_console_uses_dialog_mode(self):
        with mock.patch.object(menurun, "run", return_value=0) as run, mock.patch.object(sys, "stdout", None):
            self.assertEqual(cli.main(["a.3mf", "b.3mf"]), 0)
        run.assert_called_once_with(["a.3mf", "b.3mf"], open_after=False)


class TestIconAndTools(unittest.TestCase):
    def test_icon(self):
        self.assertEqual(icon.make_icon_image().size, (64, 64))
        self.assertEqual(icon.make_icon_image(256).size, (256, 256))

    def test_ico_file(self):
        from PIL import Image

        import tempfile

        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "app.ico"
            icon.save_ico(p)
            with Image.open(p) as im:
                sizes = im.info.get("sizes")
            self.assertIn((256, 256), sizes)
            self.assertIn((16, 16), sizes)

    def test_version_info(self):
        text = make_version_info.render("1.2.3", year=2026)
        self.assertIn("filevers=(1, 2, 3, 0)", text)
        self.assertIn("'CompanyName', 'xNeophytex'", text)
        self.assertIn("Copyright (c) 2026 xNeophytex", text)
        try:
            from PyInstaller.utils.win32 import versioninfo as vi
        except Exception:  # noqa: BLE001
            return
        obj = eval(text, {n: getattr(vi, n) for n in (
            "VSVersionInfo", "FixedFileInfo", "StringFileInfo", "StringTable", "StringStruct",
            "VarFileInfo", "VarStruct")})
        self.assertIsInstance(obj.toRaw(), bytes)

    def test_portable_zip(self):
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            app = Path(d) / "3MF Cleaner"
            (app / "_internal").mkdir(parents=True)
            (app / "3MF Cleaner.exe").write_bytes(b"exe")
            (app / "_internal" / "x.dll").write_bytes(b"dll")
            out = make_portable.make_portable(app, Path(d) / "out" / "p.zip")
            with zipfile.ZipFile(out) as z:
                self.assertEqual(sorted(z.namelist()), ["3MF Cleaner/3MF Cleaner.exe",
                                                        "3MF Cleaner/_internal/x.dll",
                                                        "3MF Cleaner/portable.txt"])
                self.assertEqual(z.read("3MF Cleaner/3MF Cleaner.exe"), b"exe")
            with self.assertRaises(FileNotFoundError):
                make_portable.make_portable(Path(d) / "gibtsnicht", Path(d) / "q.zip")

    def test_iconset(self):
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            out = make_icon.save_iconset(Path(d) / "app.iconset")
            self.assertEqual(len(list(out.glob("*.png"))), len(make_icon.ICONSET))
            self.assertTrue((out / "icon_512x512@2x.png").is_file())
            self.assertTrue((out / "icon_16x16.png").is_file())

    def test_portable_tar_gz(self):
        import tarfile
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            app = Path(d) / "3MF Cleaner"
            (app / "_internal").mkdir(parents=True)
            (app / "3MF Cleaner").write_bytes(b"bin")
            (app / "_internal" / "x.dll").write_bytes(b"dll")
            out = make_portable.make_tar_gz(app, Path(d) / "out" / "p.tar.gz")
            with tarfile.open(out) as t:
                self.assertEqual(sorted(t.getnames()), ["3MF Cleaner/3MF Cleaner",
                                                        "3MF Cleaner/_internal/x.dll",
                                                        "3MF Cleaner/portable.txt"])
            with self.assertRaises(FileNotFoundError):
                make_portable.make_tar_gz(Path(d) / "gibtsnicht", Path(d) / "q.tar.gz")

    def test_build_helpers(self):
        b = load_build_module()
        with mock.patch.object(b.shutil, "which", return_value=None), \
                mock.patch.dict(os.environ, {"ProgramFiles(x86)": "", "ProgramFiles": "", "LOCALAPPDATA": ""}):
            self.assertIsNone(b.find_iscc())
        with mock.patch.object(sys, "platform", "linux"):
            cmd = b.pyinstaller_command(None, None)
        self.assertIn("customtkinter", cmd)
        self.assertEqual(Path(cmd[-1]).name, "cleaner.py")
        self.assertNotIn("pystray._win32", cmd)
        self.assertIn("pystray._xorg", cmd)
        with mock.patch.object(sys, "platform", "darwin"):
            cmd = b.pyinstaller_command(None, None)
        self.assertIn("pystray._darwin", cmd)
        self.assertNotIn("pystray._win32", cmd)
        with mock.patch.object(sys, "platform", "win32"):
            cmd = b.pyinstaller_command(Path("app.ico"), Path("v.txt"))
        self.assertIn("pystray._win32", cmd)
        self.assertIn("--icon", cmd)
        self.assertIn("--version-file", cmd)

    def test_installer_script_sanity(self):
        iss = (HERE.parent / "installer" / "setup.iss").read_bytes()
        text = iss.decode("ascii")  # bewusst nur ASCII
        for needle in ("AppId={{", "PrivilegesRequired=lowest", '--from-menu ""%1""', "--tray",
                       "OutputBaseFilename=3MF-Cleaner-{#MyAppVersion}-Setup", "AppPublisher=xNeophytex"):
            self.assertIn(needle, text)

    def test_build_bat(self):
        bat = (HERE.parent / "build.bat").read_text(encoding="utf-8")
        self.assertIn("tools\\build.py", bat)


if __name__ == "__main__":
    unittest.main()
