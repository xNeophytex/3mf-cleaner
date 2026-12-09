# 3MF Cleaner


<img width="657" height="439" alt="cleaner1" src="https://github.com/user-attachments/assets/b6386db4-4b59-46eb-8ccf-0f17cf22eb6e" />

<img width="655" height="560" alt="cleaner2" src="https://github.com/user-attachments/assets/48ac4fac-efad-4e29-a773-accebac2f8c0" />


**Sprache wählen / Choose language:** [<kbd>English</kbd>](#english) · [<kbd>Deutsch</kbd>](#deutsch)

## English

Removes slicer settings (`Metadata/`) from 3MF files so that your slicer loads **only the geometry** –
no printer, process or filament profiles and no filament colours from the file.
Folder watching, a tray app, Explorer integration and installers are included, and the interface is
available in German and English (see *Status*).

> Created by **xNeophytex**. Not affiliated with Anycubic, Bambu Lab or any other slicer vendor.

### Status

Version 0.2.0 – **stages 1 to 5: command line, window, tray, folder watching, context menu, installer, and Linux/macOS support** (Windows, Linux and macOS; the core is platform independent).
The interface is available in German and English – switch it in the settings or let it follow the system display language; changes take effect immediately.

| Stage | Content | State |
|---|---|---|
| 1 | Core, command line, drag & drop onto a script | **ready, tested on Windows** |
| 2 | Window, settings, tray, folder watching, autostart, undo | **ready, tested on Windows** |
| 3 | Explorer context menu, build script, portable version, installer | **ready, tested on Windows** |
| 4 | Mode "clean for sharing" (keep settings, remove personal data only) | discarded |
| 5 | Linux and macOS: autostart, file-manager menu, portable packages | **implemented** (built per system by GitHub Actions) |

### What it does

For every 3MF (or a ZIP that contains one, e.g. renamed by WhatsApp):

1. Copies the **original to a backup folder first** (never cleans without a verified backup).
2. Removes `Metadata/` (settings, profiles, filament assignments, local paths). The preview
   images inside `Metadata/` are kept by default, so the file still shows a thumbnail in the
   folder – this can be switched off.
3. Removes `Auxiliaries/` (creator pictures and manuals) only when switched on – it is kept by default.
4. Removes only those entries from `_rels/.rels` whose target no longer exists. Everything else stays.
5. Optionally removes painted colours and deletes third-party details (slicer, print profile, designer, account IDs, licence). Title and description are kept.
6. Writes a temporary file, verifies it, and only then replaces the original.
   The modification date of the original is kept. If anything fails, the original stays untouched.

It **skips** files that are already clean, files that contain G-code, and (with `--skip-own`) files saved by
Anycubic Slicer Next. Files with several plates get a hint: objects may lie outside the bed – press `A` in the slicer.

### Usage

Requires Python 3.9+. The command line needs no extra packages; the window needs:

```
pip install -r requirements.txt
```

Start the window with `python cleaner.py` (or double-click `cleaner.pyw`); `--tray` starts it minimized.
Drop files into the window works with the optional package `tkinterdnd2`.

```
python cleaner.py "Part.3mf"
python cleaner.py file1.3mf file2.3mf "D:\Downloads"
python cleaner.py --dry-run "Part.3mf"
```

On Windows you can also drag files or folders onto `drop.bat`. Options: `python cleaner.py --help`.
Right-click menu "3MF bereinigen": Settings → Explorer (Windows 11: under "Show more options").

Backups go to `Documents/3MF Cleaner/Sicherung` (change with `--backup-dir`, or `backup_dir` in `config.json`).
Settings, `protokoll.log` and `sicherungen.jsonl` (which backup belongs to which file) live in
`%APPDATA%\3MF Cleaner` (Windows), `~/Library/Application Support/3MF Cleaner` (macOS) or
`~/.config/3mf-cleaner` (Linux).
With a file `portable.txt` next to the program everything is stored next to the program instead.

On first start an unsigned build can trigger a SmartScreen/antivirus warning (Windows) or a
Gatekeeper warning (macOS) – choose "Run anyway" / "Open anyway". `protokoll.log` records full
file paths (they never leave your machine), so check the log before sharing it.
The program works completely offline by default; the only optional connection is an update
check you can enable under Settings → Program (or start manually from the Info window).

Tests: `python -m unittest discover -s tests -v`

### Build and packaging

PyInstaller builds only for the system it runs on, so each system is built on its own – the included
GitHub Actions workflow does that for all three.

| System | Command | Result in `dist/` |
|---|---|---|
| Windows | double-click `build.bat` | `3MF Cleaner\`, portable ZIP, installer `3MF-Cleaner-<version>-Setup.exe` (with [Inno Setup 6](https://jrsoftware.org/isinfo.php)) |
| Linux | `python3 tools/build.py` | `3MF Cleaner/`, portable `3MF-Cleaner-<version>-portable.tar.gz` |
| macOS | `python3 tools/build.py` | `3MF Cleaner.app`, `3MF-Cleaner-<version>.dmg` |

The build installs the needed packages, creates the icon and the version information, then calls PyInstaller
(`--onedir --windowed`). The portable package keeps settings, log and backups next to the program
(file `portable.txt`). The Windows installer works per user and needs no administrator rights.

### For developers

- Platform layer: everything that differs per system lives in `threemf_cleaner/integration/`
  (`windows.py`, `linux.py`, `macos.py`); the core and the UI only call the facades `autostart` and `shellmenu`.
- Tests: `python -m unittest discover -s tests -v` (GitHub Actions runs them on Linux, Windows and macOS).
- Release: raise `__version__` in `threemf_cleaner/__init__.py`, add an entry to `CHANGELOG.md`, then push a tag
  (`git tag v0.1.0` and `git push origin v0.1.0`). The workflow `release.yml` builds the Windows ZIP and installer,
  the Linux TAR.GZ and the macOS DMG, and attaches them to one GitHub release.

### Tested with

| Slicer | Result |
|---|---|
| Anycubic Slicer Next | cleaned files load as geometry only |
| Bambu Studio files (e.g. from MakerWorld) | cleaned with the tool, loaded in Anycubic Slicer Next |
| OrcaSlicer, PrusaSlicer, others | **not tested** – feedback welcome via Issues |

Operating systems: **Windows** (tested by the author). The Linux and macOS builds come from the same
source and are covered by automated tests, but have not been used on a real desktop yet – feedback welcome.

### Related

[3MFresh](https://github.com/brossow/3MFresh) cleans personal metadata but keeps the structure. 3MF Cleaner removes the settings completely.

### License

MIT – see `LICENSE`.

### Support

If this tool saved you some time or you enjoy using it, consider buying me a coffee!

[![Ko-fi](https://img.shields.io/badge/Ko--fi-Support%20me-FF5E5B?style=for-the-badge&logo=ko-fi&logoColor=white)](https://ko-fi.com/xneophytex)

---

## Deutsch

Entfernt Slicer-Einstellungen (`Metadata/`) aus 3MF-Dateien, damit dein Slicer **nur die Geometrie** lädt –
ohne Drucker-, Prozess- und Filamentprofile und ohne Filamentfarben aus der Datei.
Die Vorschaubilder in `Metadata/` bleiben standardmäßig erhalten, damit die Datei im Ordner weiterhin
ein Mini-Bild zeigt (abschaltbar).

**Stand:** Version 0.2.0, Stufen 1 bis 5 (Kommandozeile, Fenster, Tray, Ordnerüberwachung, Autostart,
Rückgängig, Rechtsklick-Menü, Installer, portable Version und Unterstützung für Linux und macOS).
Die Oberfläche gibt es auf Deutsch und Englisch – umschaltbar in den Einstellungen oder automatisch
nach der Systemsprache.

**Ablauf je Datei:** Original zuerst in den Sicherungsordner kopieren → `Metadata/` entfernen (auf Wunsch auch `Auxiliaries/`),
dabei die Vorschaubilder behalten → tote Verweise in `_rels/.rels` entfernen → in eine Temp-Datei schreiben,
prüfen → Original ersetzen. Bei jedem Fehler bleibt das Original unverändert.

**Aufruf:** `python cleaner.py "Halter.3mf"` oder Dateien/Ordner auf `drop.bat` ziehen. Hilfe: `python cleaner.py --help`.
Das Fenster startet mit `python cleaner.py` (ohne Dateien) oder per Doppelklick auf `cleaner.pyw`;
vorher einmal `pip install -r requirements.txt`.
**Bauen:** `build.bat` (Windows) bzw. `python3 tools/build.py` (Linux/macOS) erzeugt den Programmordner (läuft ohne
Python) und das portable Paket – unter Windows zusätzlich mit Inno Setup 6 den Installer, unter macOS ein `.dmg`.
Rechtsklick-Menü und Autostart richten sich je System an der passenden Stelle ein (Windows-Registry,
Linux-freedesktop, macOS-LaunchAgent/Finder).
Mit `--dry-run` wird nur angezeigt, was passieren würde.
Beim ersten Start kann eine unsignierte Ausgabe eine SmartScreen-/Antivirus-Warnung (Windows) oder
eine Gatekeeper-Warnung (macOS) zeigen – „Trotzdem ausführen/öffnen" wählen. Das Protokoll
`protokoll.log` enthält vollständige Dateipfade (sie verlassen den Rechner nicht); vor dem Weitergeben
des Protokolls daher prüfen.
Das Programm arbeitet standardmäßig vollständig offline; die einzige optionale Verbindung ist die
Update-Prüfung, die man unter Einstellungen → Programm einschalten (oder im Info-Fenster starten) kann.

### Unterstützung

Wenn dir dieses Tool Zeit gespart hat oder gefällt, freue ich mich über einen kleinen Kaffee!

[![Ko-fi](https://img.shields.io/badge/Ko--fi-Support%20me-FF5E5B?style=for-the-badge&logo=ko-fi&logoColor=white)](https://ko-fi.com/xneophytex)
