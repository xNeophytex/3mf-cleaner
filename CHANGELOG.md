# Changelog

## 0.2.0 – 2026-12-06

- "Delete third-party details" now removes what is actually third-party: slicer name and version (`Application`), print profile (`Profile…`), designer and account IDs (`Designer…`, `Design…`), licence, copyright and origin. Before, it only blanked title, description and author fields.
- The elements are removed completely instead of left behind empty. Title, description, dates and format hints are kept.

## 0.2.0 – 2026-12-06 (Deutsch)

- „Fremde Angaben löschen" entfernt jetzt wirklich Fremdes: Slicer und Version (`Application`), Druckprofil (`Profile…`), Designer- und Konto-Kennungen (`Designer…`, `Design…`), Lizenz, Copyright und Herkunft. Vorher wurden nur Titel, Beschreibung und Autorenfelder geleert.
- Die Elemente verschwinden ganz, statt leer stehen zu bleiben. Titel, Beschreibung, Datum und Format-Hinweise bleiben erhalten.

## 0.1.3 – 2026-11-30

- Main window: the icons (drop arrow, info, settings, theme, remove, status dot) are now drawn as images instead of special characters. This fixes the "?" box ("tofu") that appeared in the drop zone and makes the icons look identical on Windows, macOS and Linux.

## 0.1.3 – 2026-11-30 (Deutsch)

- Hauptfenster: Die Symbole (Ablage-Pfeil, Info, Einstellungen, Design, Entfernen, Status-Punkt) werden jetzt als Bilder gezeichnet statt als Sonderzeichen. Das behebt das „?"-Kästchen („Tofu") in der Ablage und lässt die Symbole auf Windows, macOS und Linux gleich aussehen.

## 0.1.2 – 2026-11-30

- Main window: the tooltip with the full file name is much larger (font size 9 → 16, more padding) and wraps so very long names stay readable.
- Main window: the three tiles (drop zone, folder watching, "recently edited") can now be resized with draggable separators. The sizes are remembered and restored on the next start.

## 0.1.2 – 2026-11-30 (Deutsch)

- Hauptfenster: Der Hinweis (Tooltip) mit dem vollständigen Dateinamen ist deutlich größer (Schrift 9 → 16, mehr Innenabstand) und bricht um, damit auch sehr lange Namen lesbar bleiben.
- Hauptfenster: Die drei Kacheln (Ablage, Ordnerüberwachung, „Zuletzt bearbeitet") lassen sich jetzt mit ziehbaren Trennern in der Größe verstellen. Die Größen werden gemerkt und beim nächsten Start wiederhergestellt.

## 0.1.1 – 2026-11-30

- "Recently edited" list: hovering over a shortened file name shows the full name.
- "Recently edited" list: remove single entries (×) or clear the whole list; both stay hidden after a restart without touching the journal/undo history.

## 0.1.1 – 2026-11-30 (Deutsch)

- Liste "Zuletzt bearbeitet": Beim Verweilen über einem gekürzten Dateinamen wird der vollständige Name angezeigt.
- Liste "Zuletzt bearbeitet": Einzelne Einträge entfernen (×) oder die ganze Liste leeren; beides bleibt nach einem Neustart ausgeblendet, ohne das Protokoll/„Rückgängig" zu verändern.

## 0.1.0 – 2026-11-29

First version.

- Removes `Metadata/` from 3MF files so the slicer loads only the geometry. `Auxiliaries/` (creator pictures and manuals) is only removed when switched on – it is kept by default.
- Keeps the preview images inside `Metadata/` by default, so the file still shows a thumbnail in the folder (can be switched off).
- Backup of every original before any change, verified result, original replaced only at the end, undo.
- Skips files that are already clean, contain G-code, or (folder watching) come from Anycubic Slicer Next.
- Recognizes ZIP files that contain a 3MF (for example renamed by WhatsApp).
- Window (dark and light), settings, info page.
- Interface in German and English (switch it in the settings or follow the system display language); changes take effect immediately.
- Tray icon, folder watching, pause, autostart.
- Explorer right-click menu, also "clean and open in slicer".
- Command line and drag & drop (`cleaner.py`, `drop.bat`).
- Windows installer (per user) and portable ZIP, built with `build.bat`.
- Optional update check (off by default): a button in the info window and a switch under
  Settings → Program. Without it the program works fully offline.
- Linux and macOS: same core and window, with autostart and file-manager context menu set up per system;
  built on each system by GitHub Actions (Linux TAR.GZ, macOS DMG).

---

## 0.1.0 – 2026-11-29 (Deutsch)

Erste Version: Entfernt `Metadata/` (auf Wunsch auch `Auxiliaries/`) aus 3MF-Dateien, sichert jedes Original vorher,
prüft das Ergebnis und kann die letzte Bereinigung rückgängig machen. `Auxiliaries/` bleibt standardmäßig erhalten
und wird nur auf Wunsch mit entfernt. Die Vorschaubilder in `Metadata/` bleiben
standardmäßig erhalten, damit die Datei im Ordner weiterhin ein Mini-Bild zeigt (abschaltbar). Mit Fenster, Tray, Ordnerüberwachung,
Autostart, Explorer-Rechtsklick-Menü, Kommandozeile, Installer und portabler Version. Für Linux und macOS gibt es
dasselbe Programm mit Autostart und Dateimanager-Menü je System; gebaut wird auf jedem System über GitHub Actions.
Die Oberfläche gibt es auf Deutsch und Englisch (umschaltbar in den Einstellungen oder automatisch nach der
Systemsprache). Auf Wunsch sucht das Programm nach Updates (Schalter, Standard aus); ohne diesen bleibt es
vollständig offline.
