"""Tests für Stufe 5: Linux- und macOS-Integration (Autostart und Datei-Menü).

Die Backends werden mit nachgestelltem `sys.platform` und umgebogenen Ordnern
geprüft. Dadurch läuft die Prüfung auf jedem System (Windows, Linux, macOS) und
es werden keine echten Einträge des laufenden Rechners angefasst.

Start:  python -m unittest discover -s tests -v
"""
import os
import plistlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from threemf_cleaner import autostart, i18n, paths, shellmenu  # noqa: E402
from threemf_cleaner.integration import backend, linux, macos, windows  # noqa: E402


class TestBackendSelection(unittest.TestCase):
    """Die Auswahl des Backends geschieht bei jedem Aufruf über sys.platform."""

    def test_matches_platform(self):
        for platform, module in (("win32", windows), ("linux", linux), ("darwin", macos)):
            with mock.patch.object(sys, "platform", platform):
                self.assertIs(backend(), module, platform)

    def test_none_on_unknown_platform(self):
        with mock.patch.object(sys, "platform", "freebsd"):
            self.assertIsNone(backend())

    def test_facades_follow_backend(self):
        for platform in ("win32", "linux", "darwin"):
            with mock.patch.object(sys, "platform", platform):
                self.assertTrue(autostart.supported(), platform)
                self.assertTrue(shellmenu.supported(), platform)
        with mock.patch.object(sys, "platform", "freebsd"):
            self.assertFalse(autostart.supported())
            self.assertFalse(shellmenu.supported())


class LinuxMixin(unittest.TestCase):
    """Setzt Linux vor und lenkt die XDG-Ordner in ein temporäres Verzeichnis."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        env = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(base / "config"),
                                           "XDG_DATA_HOME": str(base / "data")})
        env.start()
        self.addCleanup(env.stop)
        plat = mock.patch.object(sys, "platform", "linux")
        plat.start()
        self.addCleanup(plat.stop)
        i18n.set_language("de")
        self.addCleanup(i18n.set_language, i18n.DEFAULT)


class TestLinuxAutostart(LinuxMixin):
    def test_enable_and_disable(self):
        self.assertFalse(autostart.is_enabled())
        autostart.set_enabled(True)
        path = linux.autostart_path()
        self.assertTrue(path.is_file())
        text = path.read_text(encoding="utf-8")
        self.assertIn("[Desktop Entry]", text)
        self.assertIn("--tray", text)
        self.assertIn("X-GNOME-Autostart-enabled=true", text)
        self.assertTrue(autostart.is_enabled())
        autostart.set_enabled(False)
        self.assertFalse(path.exists())
        self.assertFalse(autostart.is_enabled())
        autostart.set_enabled(False)  # zweimal ist harmlos

    def test_command_is_quoted(self):
        cmd = autostart.command()
        self.assertTrue(cmd.startswith('"'), cmd)
        self.assertIn("--tray", cmd)

    def test_escape_for_desktop_file(self):
        self.assertEqual(linux._escape("a%b"), "a%%b")
        self.assertEqual(linux._escape('x"y'), 'x\\"y')
        self.assertEqual(linux._escape("a$b"), "a\\$b")
        self.assertEqual(linux._escape("a\\b"), "a\\\\b")
        self.assertEqual(linux._escape("ach`"), "ach\\`")


class TestLinuxMenu(LinuxMixin):
    def test_install_and_uninstall(self):
        self.assertFalse(shellmenu.is_installed())
        shellmenu.install()
        self.assertTrue(shellmenu.is_installed())
        self.assertTrue(linux.applications_path().is_file())
        self.assertTrue(linux.servicemenu_path().is_file())
        script = linux._nautilus_file(False)
        self.assertTrue(script.is_file())
        if os.name == "posix":
            self.assertTrue(os.stat(script).st_mode & 0o111)  # ausführbar
        self.assertNotIn("clean_open", linux.servicemenu_path().read_text(encoding="utf-8"))
        shellmenu.uninstall()
        for path in (linux.applications_path(), linux.servicemenu_path(), script):
            self.assertFalse(path.exists())
        self.assertFalse(shellmenu.is_installed())
        shellmenu.uninstall()  # zweimal ist harmlos

    def test_with_slicer_adds_second_entry(self):
        shellmenu.install(with_slicer=True)
        service = linux.servicemenu_path().read_text(encoding="utf-8")
        self.assertIn("clean_open", service)
        self.assertTrue(linux._nautilus_file(True).is_file())
        shellmenu.install(with_slicer=False)
        self.assertNotIn("clean_open", linux.servicemenu_path().read_text(encoding="utf-8"))
        self.assertFalse(linux._nautilus_file(True).exists())
        self.assertTrue(linux._nautilus_file(False).is_file())


class MacMixin(unittest.TestCase):
    """Setzt macOS vor und lenkt das Benutzerverzeichnis in ein temporäres Verzeichnis."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        home = mock.patch.object(paths, "home_dir", return_value=self.home)
        home.start()
        self.addCleanup(home.stop)
        plat = mock.patch.object(sys, "platform", "darwin")
        plat.start()
        self.addCleanup(plat.stop)
        i18n.set_language("de")
        self.addCleanup(i18n.set_language, i18n.DEFAULT)


class TestMacAutostart(MacMixin):
    def test_enable_and_disable(self):
        self.assertFalse(autostart.is_enabled())
        autostart.set_enabled(True)
        path = macos.agent_path()
        self.assertTrue(path.is_file())
        with open(path, "rb") as fh:
            data = plistlib.load(fh)
        self.assertEqual(data["Label"], macos.LABEL)
        self.assertEqual(data["ProgramArguments"][-1], "--tray")
        self.assertTrue(data["RunAtLoad"])
        self.assertTrue(autostart.is_enabled())
        autostart.set_enabled(False)
        self.assertFalse(path.exists())
        self.assertFalse(autostart.is_enabled())
        autostart.set_enabled(False)  # zweimal ist harmlos


class TestMacMenu(MacMixin):
    def test_install_and_uninstall(self):
        self.assertFalse(shellmenu.is_installed())
        shellmenu.install()
        bundle = macos.workflow_path(False)
        self.assertTrue(bundle.is_dir())
        self.assertTrue((bundle / "Contents" / "document.wflow").is_file())
        self.assertTrue((bundle / "Contents" / "Info.plist").is_file())
        self.assertTrue(shellmenu.is_installed())
        self.assertFalse(macos.workflow_path(True).exists())
        shellmenu.uninstall()
        self.assertFalse(bundle.exists())
        self.assertFalse(shellmenu.is_installed())
        shellmenu.uninstall()  # zweimal ist harmlos

    def test_workflow_content(self):
        shellmenu.install()
        bundle = macos.workflow_path(False)
        with open(bundle / "Contents" / "document.wflow", "rb") as fh:
            doc = plistlib.load(fh)
        self.assertEqual(doc["workflowMetaData"]["workflowTitle"], i18n.t("menu.clean"))
        command = doc["actions"][0]["action"]["ActionParameters"]["COMMAND_STRING"]
        self.assertIn("--from-menu", command)
        self.assertNotIn("--open", command)

    def test_with_slicer_adds_second_action(self):
        shellmenu.install(with_slicer=True)
        self.assertTrue(macos.workflow_path(True).is_dir())
        self.assertTrue(macos.workflow_path(False).is_dir())
        with open(macos.workflow_path(True) / "Contents" / "document.wflow", "rb") as fh:
            doc = plistlib.load(fh)
        command = doc["actions"][0]["action"]["ActionParameters"]["COMMAND_STRING"]
        self.assertIn("--open", command)
        shellmenu.uninstall()
        self.assertFalse(macos.workflow_path(False).exists())
        self.assertFalse(macos.workflow_path(True).exists())


if __name__ == "__main__":
    unittest.main()
