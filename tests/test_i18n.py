"""Tests fuer die Uebersetzungen: Vollstaendigkeit, Platzhalter, Umschalten und Nutzung im Code.

Start:  python -m unittest discover -s tests -v
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from threemf_cleaner import i18n  # noqa: E402

PLACEHOLDER = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")
CALL = re.compile(r"i18n\.t\(\s*[\"']([^\"']+)[\"']")


class TestStrings(unittest.TestCase):
    def test_languages_are_complete(self):
        self.assertEqual(i18n.SUPPORTED, ("de", "en"))
        for key, entry in i18n.STRINGS.items():
            for lang in i18n.SUPPORTED:
                self.assertIn(lang, entry, key)
                self.assertTrue(entry[lang].strip(), key)

    def test_placeholders_match(self):
        """Beide Sprachen muessen dieselben Platzhalter ({name}) haben."""
        for key, entry in i18n.STRINGS.items():
            de = set(PLACEHOLDER.findall(entry["de"]))
            en = set(PLACEHOLDER.findall(entry["en"]))
            self.assertEqual(de, en, key)

    def test_keys_used_in_code_exist(self):
        """Jeder im Programm benutzte Schluessel muss im Woerterbuch stehen."""
        package = Path(i18n.__file__).resolve().parent
        used = set()
        for path in package.glob("*.py"):
            if path.name == "i18n.py":
                continue
            used.update(CALL.findall(path.read_text(encoding="utf-8")))
        # dynamisch gebildete Schluessel ergaenzen (Sprache, Darstellung, Seiten)
        for code in i18n.LANGUAGES:
            used.add(f"ui.set.lang.{code}")
        for code in ("dark", "light", "system"):
            used.add(f"ui.set.theme.{code}")
        for page in ("auto", "clean", "program", "explorer", "log"):
            used.add(f"ui.set.page.{page}")
        missing = sorted(k for k in used if k not in i18n.STRINGS)
        self.assertEqual(missing, [], f"Fehlende Uebersetzungen: {missing}")


class TestBehaviour(unittest.TestCase):
    def setUp(self):
        i18n.set_language(i18n.DEFAULT)
        self.addCleanup(i18n.set_language, i18n.DEFAULT)

    def test_switch_language(self):
        i18n.set_language("en")
        self.assertEqual(i18n.t("tray.open"), "Open")
        self.assertEqual(i18n.language(), "en")
        i18n.set_language("de")
        self.assertEqual(i18n.t("tray.open"), "Öffnen")

    def test_resolve(self):
        self.assertIn(i18n.resolve("system"), i18n.SUPPORTED)
        self.assertEqual(i18n.resolve("de"), "de")
        self.assertEqual(i18n.resolve("en"), "en")
        self.assertEqual(i18n.resolve("quatsch"), i18n.DEFAULT)

    def test_invalid_setting_falls_back(self):
        i18n.set_language("xx")
        self.assertEqual(i18n.requested_language(), i18n.DEFAULT)

    def test_unknown_key_returns_key(self):
        self.assertEqual(i18n.t("gibt.es.nicht"), "gibt.es.nicht")

    def test_formatting(self):
        i18n.set_language("de")
        self.assertEqual(i18n.t("app.status.active", n=2), "Aktiv · 2 Ordner")
        self.assertEqual(i18n.t("app.status.active"), "Aktiv · {n} Ordner")  # fehlend -> roh
        i18n.set_language("en")
        self.assertEqual(i18n.t("app.status.active", n=1), "Active · 1 folders")

    def test_decimal_separator(self):
        i18n.set_language("de")
        self.assertEqual(i18n.decimal_separator(), ",")
        i18n.set_language("en")
        self.assertEqual(i18n.decimal_separator(), ".")


if __name__ == "__main__":
    unittest.main()
