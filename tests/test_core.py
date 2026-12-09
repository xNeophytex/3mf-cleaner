"""Tests mit selbst gebauten 3MF-Dateien (keine fremden Modelle noetig).

Start:  python -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from threemf_cleaner import cli, core, i18n  # noqa: E402
from threemf_cleaner.core import Options, clean_file  # noqa: E402

DT = (2025, 6, 22, 8, 41, 0)
MTIME = 1750581660


def make_3mf(path, *, meta=True, aux=False, gcode=False, paint=False, creator=True,
             own=False, plates=1, dangling=True, triangles=3):
    rels = ['<Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>']
    if dangling:
        rels += ['<Relationship Target="/Metadata/plate_1.png" Id="rel-2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"/>',
                 '<Relationship Target="/Metadata/plate_1_small.png" Id="rel-3" Type="x"/>']
    if aux:
        rels.append('<Relationship Target="/Auxiliaries/.thumbnails/cover.png" Id="rel-4" Type="x"/>')
    rels.append('<Relationship Target="https://example.com/x" TargetMode="External" Id="rel-5" Type="x"/>')
    rels_xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n '
                + "\n ".join(rels) + "\n</Relationships>")
    creator_xml = ('<metadata name="Title">Mein Titel</metadata>\n <metadata name="Designer">Jemand</metadata>\n'
                   ' <metadata name="Copyright"/>\n <metadata name="License">CC-BY</metadata>\n') if creator else ""
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06">\n'
             ' <metadata name="Application">BambuStudio-2.0.3</metadata>\n <metadata name="BambuStudio:3mfVersion">1</metadata>\n '
             + creator_xml + ' <resources><object id="1" type="model"><components><component p:path="/3D/Objects/object_1.model" objectid="1"/></components></object></resources>\n'
             ' <build><item objectid="1" transform="1 0 0 0 1 0 0 0 1 10 10 5"/></build>\n</model>')
    tris = "".join('<triangle v1="0" v2="1" v3="2"%s/>\n' % (' paint_color="4"' if paint else "") for _ in range(triangles))
    obj = ('<?xml version="1.0"?>\n<model><resources><object id="1"><mesh><vertices><vertex x="0" y="0" z="0"/>'
           '<vertex x="1" y="0" z="0"/><vertex x="0" y="1" z="0"/></vertices><triangles>\n' + tris + '</triangles></mesh></object></resources></model>')
    files = {
        "[Content_Types].xml": b'<Types xmlns="x"><Default Extension="png" ContentType="image/png"/></Types>',
        "_rels/.rels": rels_xml.encode(),
        "3D/3dmodel.model": model.encode(),
        "3D/_rels/3dmodel.model.rels": b'<Relationships><Relationship Target="/3D/Objects/object_1.model" Id="rel-1" Type="x"/></Relationships>',
        "3D/Objects/object_1.model": obj.encode(),
    }
    if meta:
        files["Metadata/plate_1.png"] = b"\x89PNG-fake-1"
        files["Metadata/project_settings.config"] = b'{"printer_model": "P1S"}'
        files["Metadata/model_settings.config"] = ("<config>" + "<plate><metadata key=\"plater_id\" value=\"1\"/></plate>" * plates + "</config>").encode()
        hdr = "X-ACNext-Client-Type" if own else "X-BBL-Client-Type"
        files["Metadata/slice_info.config"] = f'<config><header><header_item key="{hdr}" value="slicer"/></header></config>'.encode()
    if aux:
        files["Auxiliaries/.thumbnails/cover.png"] = b"cover"
        files["Auxiliaries/Model Pictures/a.png"] = b"photo"
    if gcode:
        files["Metadata/plate_1.gcode"] = b"G1 X0 Y0"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in files.items():
            zi = zipfile.ZipInfo(n, DT)
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, d)
    os.utime(path, (MTIME, MTIME))
    return files


def names(path):
    with zipfile.ZipFile(path) as z:
        return z.namelist()


def read(path, name):
    with zipfile.ZipFile(path) as z:
        return z.read(name)


class Base(unittest.TestCase):
    def setUp(self):
        i18n.set_language(i18n.DEFAULT)  # Tests pruefen deutsche Meldungen: Sprache festlegen
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.work = self.dir / "work"
        self.work.mkdir()
        self.bk = self.dir / "Sicherung"

    def opts(self, **kw):
        return Options(backup_dir=self.bk, **kw)

    def leftovers(self):
        return [p for p in self.work.iterdir() if p.name.startswith(".3mfclean")]


class TestClean(Base):
    def test_basic_clean(self):
        p = self.work / "a.3mf"
        files = make_3mf(p, aux=True)
        orig = p.read_bytes()
        r = clean_file(p, self.opts(remove_auxiliaries=True))  # Auxiliaries/ nur auf Wunsch entfernen
        self.assertEqual(r.status, "cleaned", r.message)
        n = names(p)
        self.assertFalse([x for x in n if x.lower().startswith("auxiliaries/")])
        # Standard: nur das Vorschaubild bleibt in Metadata/ (fuer das Mini-Bild im Ordner)
        self.assertEqual([x for x in n if x.lower().startswith("metadata/")], ["Metadata/plate_1.png"])
        self.assertIn("Vorschaubild", r.message)  # Meldung nennt die behaltenen Bilder
        for keep in ("3D/3dmodel.model", "3D/Objects/object_1.model", "3D/_rels/3dmodel.model.rels", "[Content_Types].xml"):
            self.assertEqual(read(p, keep), files[keep], keep)
        rels = read(p, "_rels/.rels").decode()
        self.assertIn("/3D/3dmodel.model", rels)
        self.assertIn("https://example.com/x", rels)
        self.assertIn("/Metadata/plate_1.png", rels)   # Vorschaubild bleibt verlinkt
        self.assertNotIn("plate_1_small.png", rels)    # tote Verweise sind entfernt
        self.assertNotIn("Auxiliaries", rels)
        ET.fromstring(rels)  # bleibt gültiges XML
        self.assertEqual(r.backup.read_bytes(), orig)
        self.assertEqual(r.backup.parent, self.bk)
        self.assertEqual(p.stat().st_mtime_ns, MTIME * 10 ** 9)
        self.assertEqual(self.leftovers(), [])
        self.assertLess(r.size_after, r.size_before)

    def test_preview_removed_when_switched_off(self):
        p = self.work / "a.3mf"
        make_3mf(p)
        r = clean_file(p, self.opts(keep_preview=False))
        self.assertEqual(r.status, "cleaned", r.message)
        self.assertFalse([x for x in names(p) if x.lower().startswith("metadata/")])
        self.assertNotIn("Metadata", read(p, "_rels/.rels").decode())

    def test_auxiliaries_kept_by_default(self):
        p = self.work / "a.3mf"
        make_3mf(p, aux=True)
        r = clean_file(p, self.opts())  # Standard: Auxiliaries/ bleibt erhalten
        self.assertEqual(r.status, "cleaned")
        n = names(p)
        self.assertTrue(any(x.startswith("Auxiliaries/") for x in n))
        self.assertIn("Auxiliaries/.thumbnails/cover.png", read(p, "_rels/.rels").decode())

    def test_idempotent_and_no_second_backup(self):
        p = self.work / "a.3mf"
        make_3mf(p)
        self.assertEqual(clean_file(p, self.opts()).status, "cleaned")
        r2 = clean_file(p, self.opts())
        self.assertEqual(r2.status, "skipped")
        self.assertEqual(len(list(self.bk.iterdir())), 1)

    def test_dangling_rels_alone_is_not_work(self):
        p = self.work / "a.3mf"
        make_3mf(p, meta=False, dangling=True)
        before = p.read_bytes()
        r = clean_file(p, self.opts())
        self.assertEqual(r.status, "skipped")
        self.assertEqual(p.read_bytes(), before)
        self.assertFalse(self.bk.exists())

    def test_gcode_is_protected(self):
        p = self.work / "a.gcode.3mf"
        make_3mf(p, gcode=True)
        before = p.read_bytes()
        r = clean_file(p, self.opts())
        self.assertEqual(r.status, "skipped")
        self.assertIn("G-Code", r.message)
        self.assertEqual(p.read_bytes(), before)

    def test_invalid_files(self):
        t = self.work / "x.3mf"
        t.write_text("kein zip")
        self.assertEqual(clean_file(t, self.opts()).status, "error")
        self.assertEqual(t.read_text(), "kein zip")
        z = self.work / "andere.zip"
        with zipfile.ZipFile(z, "w") as zz:
            zz.writestr("readme.txt", "hi")
        self.assertEqual(clean_file(z, self.opts()).status, "skipped")
        no_model = self.work / "leer.3mf"
        with zipfile.ZipFile(no_model, "w") as zz:
            zz.writestr("readme.txt", "hi")
        self.assertEqual(clean_file(no_model, self.opts()).status, "error")
        self.assertEqual(clean_file(self.work / "gibtsnicht.3mf", self.opts()).status, "error")
        o = self.work / "bild.png"
        o.write_bytes(b"x")
        self.assertEqual(clean_file(o, self.opts()).status, "skipped")

    def test_whatsapp_zip_becomes_3mf(self):
        z = self.work / "modell.3mf.zip"
        make_3mf(z)
        orig = z.read_bytes()
        (self.work / "modell.3mf").write_bytes(b"vorhanden")
        r = clean_file(z, self.opts())
        self.assertEqual(r.status, "cleaned", r.message)
        self.assertEqual(r.output.name, "modell (2).3mf")
        self.assertFalse(z.exists())
        self.assertEqual((self.work / "modell.3mf").read_bytes(), b"vorhanden")
        self.assertEqual(r.backup.read_bytes(), orig)
        self.assertEqual(r.backup.name, "modell.3mf.zip")
        # Einstellungen weg; nur das Vorschaubild bleibt (Standard)
        self.assertEqual([x for x in names(r.output) if x.startswith("Metadata/")], ["Metadata/plate_1.png"])
        z2 = self.work / "halter.zip"
        make_3mf(z2)
        r2 = clean_file(z2, self.opts())
        self.assertEqual(r2.output.name, "halter.3mf")
        z3 = self.work / "nochmal.zip"
        make_3mf(z3)
        self.assertEqual(clean_file(z3, self.opts(detect_zip=False)).status, "skipped")
        self.assertTrue(z3.exists())

    def test_backup_numbering_and_date_folders(self):
        d1, d2 = self.work / "1", self.work / "2"
        d1.mkdir(), d2.mkdir()
        make_3mf(d1 / "a.3mf"), make_3mf(d2 / "a.3mf")
        r1 = clean_file(d1 / "a.3mf", self.opts())
        r2 = clean_file(d2 / "a.3mf", self.opts())
        self.assertEqual((r1.backup.name, r2.backup.name), ("a.3mf", "a (2).3mf"))
        make_3mf(d1 / "b.3mf")
        r3 = clean_file(d1 / "b.3mf", self.opts(backup_date_folders=True))
        self.assertRegex(r3.backup.parent.name, r"^\d{4}-\d{2}-\d{2}$")

    def test_paint_and_creator(self):
        p = self.work / "a.3mf"
        make_3mf(p, paint=True, creator=True, meta=False)
        r = clean_file(p, self.opts())
        self.assertEqual(r.status, "skipped")  # Optionen aus -> nichts zu tun
        r = clean_file(p, self.opts(strip_paint=True, strip_creator=True))
        self.assertEqual(r.status, "cleaned", r.message)
        obj = read(p, "3D/Objects/object_1.model").decode()
        self.assertNotIn("paint_color", obj)
        self.assertEqual(obj.count("<triangle "), 3)
        ET.fromstring(obj)
        main = read(p, "3D/3dmodel.model").decode()
        ET.fromstring(main)
        self.assertIn('name="BambuStudio:3mfVersion">1<', main)
        self.assertNotIn("BambuStudio-2.0.3", main)
        self.assertIn('name="Title">Mein Titel<', main)  # Titel bleibt
        self.assertNotIn("Jemand", main)
        self.assertNotIn("CC-BY", main)
        self.assertNotIn("Copyright", main)
        self.assertNotIn('name="Application"', main)
        self.assertIn('transform="1 0 0 0 1 0 0 0 1 10 10 5"', main)
        self.assertEqual(clean_file(p, self.opts(strip_paint=True, strip_creator=True)).status, "skipped")

    def test_paint_removal_in_big_model_across_chunks(self):
        p = self.work / "big.3mf"
        make_3mf(p, paint=True, triangles=120000, meta=True)
        r = clean_file(p, self.opts(strip_paint=True))
        self.assertEqual(r.status, "cleaned", r.message)
        obj = read(p, "3D/Objects/object_1.model")
        self.assertGreater(len(obj), 2 * core.CHUNK)
        self.assertNotIn(b"paint_color", obj)
        self.assertEqual(obj.count(b"<triangle "), 120000)

    def test_own_file_protection(self):
        p = self.work / "own.3mf"
        make_3mf(p, own=True)
        before = p.read_bytes()
        r = clean_file(p, self.opts(skip_own=True))
        self.assertEqual(r.status, "skipped")
        self.assertEqual(p.read_bytes(), before)
        r = clean_file(p, self.opts(skip_own=False))
        self.assertEqual(r.status, "cleaned")
        self.assertTrue(any("Anycubic" in n for n in r.notes))

    def test_multi_plate_note(self):
        p = self.work / "m.3mf"
        make_3mf(p, plates=2)
        r = clean_file(p, self.opts())
        self.assertTrue(any("2 Platten" in n for n in r.notes))

    def test_dry_run_changes_nothing(self):
        p = self.work / "a.3mf"
        make_3mf(p, aux=True)
        before = p.read_bytes()
        r = clean_file(p, self.opts(dry_run=True))
        self.assertEqual(r.status, "would_clean")
        self.assertEqual(p.read_bytes(), before)
        self.assertFalse(self.bk.exists())


class TestSafety(Base):
    def test_failed_replace_rolls_back(self):
        p = self.work / "a.3mf"
        make_3mf(p)
        before = p.read_bytes()
        with mock.patch("threemf_cleaner.core.os.replace", side_effect=PermissionError("gesperrt")):
            r = clean_file(p, self.opts())
        self.assertEqual(r.status, "error")
        self.assertEqual(p.read_bytes(), before)
        self.assertEqual(list(self.bk.iterdir()), [])
        self.assertEqual(self.leftovers(), [])

    def test_backup_dir_unusable(self):
        p = self.work / "a.3mf"
        make_3mf(p)
        before = p.read_bytes()
        blocker = self.dir / "ich_bin_eine_datei"
        blocker.write_text("x")
        r = clean_file(p, Options(backup_dir=blocker))
        self.assertEqual(r.status, "error")
        self.assertEqual(p.read_bytes(), before)
        r = clean_file(p, Options(backup_dir=None))
        self.assertEqual(r.status, "error")
        self.assertEqual(p.read_bytes(), before)

    def test_file_changed_during_processing(self):
        p = self.work / "a.3mf"
        make_3mf(p)
        real = core._verify

        def touch_then_verify(*a, **k):
            real(*a, **k)
            with open(p, "ab") as fh:
                fh.write(b"\0")

        before = p.read_bytes()
        with mock.patch("threemf_cleaner.core._verify", touch_then_verify):
            r = clean_file(p, self.opts())
        self.assertEqual(r.status, "error")
        self.assertEqual(p.read_bytes(), before + b"\0")
        self.assertEqual(list(self.bk.iterdir()), [])
        self.assertEqual(self.leftovers(), [])

    def test_encrypted_archive_is_refused(self):
        p = self.work / "a.3mf"
        make_3mf(p)
        data = bytearray(p.read_bytes())
        # Flag "verschlüsselt" im ersten lokalen und im zentralen Header setzen
        i = data.find(b"PK\x03\x04"); data[i + 6] |= 1
        j = data.find(b"PK\x01\x02"); data[j + 8] |= 1
        p.write_bytes(bytes(data))
        before = p.read_bytes()
        r = clean_file(p, self.opts())
        self.assertEqual(r.status, "error")
        self.assertEqual(p.read_bytes(), before)

    def test_verification_catches_unclean_result(self):
        p = self.work / "a.3mf"
        make_3mf(p)
        before = p.read_bytes()
        # Ergebnis "nicht sauber" simulieren: _rewrite entfernt nichts
        real = core._rewrite

        def keep_all(src, dst, infos, remove, *a):
            return real(src, dst, infos, set(), *a)

        with mock.patch("threemf_cleaner.core._rewrite", keep_all):
            r = clean_file(p, self.opts())
        self.assertEqual(r.status, "error")
        self.assertEqual(p.read_bytes(), before)
        self.assertEqual(list(self.bk.iterdir()), [])


class TestHelpers(unittest.TestCase):
    def rels(self, xml, remaining):
        return core._clean_rels(xml.encode(), set(remaining))

    def test_rels_variants(self):
        xml = ('<Relationships>\n <Relationship Target="/Metadata/a b.png" Id="1"/>\n'
               ' <Relationship Target="Metadata/x.png" Id="2"/>\n'
               ' <Relationship Target="/3D/m.model" Id="3"/>\n'
               ' <Relationship Target="/3D/Objects/halter%20x.model" Id="4"/>\n'
               ' <Relationship Target="http://e.com/Metadata/x" TargetMode="External" Id="5"/>\n'
               ' <Relationship Target="/Gone/y.png" Id="6"></Relationship>\n</Relationships>')
        new, n = self.rels(xml, ["3d/m.model", "3d/objects/halter x.model"])
        s = new.decode()
        self.assertEqual(n, 2)
        self.assertNotIn("a b.png", s)
        self.assertNotIn("Metadata/x.png", s)
        self.assertIn("/3D/m.model", s)
        self.assertIn("halter%20x", s)
        self.assertIn("External", s)
        self.assertIn("/Gone/y.png", s)  # nicht selbstschliessend: unangetastet
        ET.fromstring(s)

    def test_foreign_regex_does_not_swallow(self):
        head = (b'<metadata name="Copyright"/>\n<metadata name="Title">X</metadata>\n'
                b'<metadata name="Application">Slicer</metadata>\n<resources/>')
        out = core._strip_foreign(head)
        self.assertNotIn(b"Copyright", out)
        self.assertIn(b'<metadata name="Title">X</metadata>', out)
        self.assertNotIn(b"Application", out)
        self.assertTrue(out.rstrip().endswith(b"<resources/>"))

    def test_zip_names(self):
        self.assertEqual(core._out_name_for_zip(Path("a.3mf.zip")), "a.3mf")
        self.assertEqual(core._out_name_for_zip(Path("a.ZIP")), "a.3mf")


class TestCli(Base):
    def run_cli(self, *args):
        env = {"THREEMF_CLEANER_HOME": str(self.dir / "data")}
        with mock.patch.dict(os.environ, env):
            return cli.main(list(args) + ["--no-pause"])

    def test_cli_folder_and_files(self):
        make_3mf(self.work / "a.3mf")
        make_3mf(self.work / "b.zip")
        (self.work / "c.txt").write_text("x")
        rc = self.run_cli(str(self.work), "--backup-dir", str(self.bk))
        self.assertEqual(rc, 0)
        self.assertTrue((self.work / "b.3mf").exists())
        self.assertEqual(len(list(self.bk.iterdir())), 2)
        data = self.dir / "data"
        self.assertTrue((data / "protokoll.log").is_file())
        lines = (data / "sicherungen.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2)

    def test_cli_error_exit_code(self):
        bad = self.work / "x.3mf"
        bad.write_text("nix")
        self.assertEqual(self.run_cli(str(bad), "--backup-dir", str(self.bk)), 1)

    def test_cli_without_args_starts_gui(self):
        fake = mock.MagicMock()
        fake.run_app.return_value = 0
        with mock.patch.dict(sys.modules, {"threemf_cleaner.app": fake}):
            self.assertEqual(self.run_cli(), 0)
        fake.run_app.assert_called_once_with(start_hidden=False)


if __name__ == "__main__":
    unittest.main()
