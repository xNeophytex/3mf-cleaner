"""Übersetzungen: alle sichtbaren Texte an einer Stelle (Deutsch und Englisch).

Reiner Python-Code ohne Betriebssystem-Teile, damit auch der Kern (core.py) ihn
nutzen kann. Die Texte liegen als Wörterbuch im Programm; dadurch werden sie beim
Bauen mit PyInstaller automatisch mit eingepackt (keine Zusatzdateien nötig).

Verwendung:
    from . import i18n
    i18n.set_language("en")          # "de", "en" oder "system"
    text = i18n.t("app.status.off")  # -> "Off"
    text = i18n.t("core.note.plates", n=3)
"""
from __future__ import annotations

import os
import sys

SUPPORTED = ("de", "en")             # Sprachen mit eigener Übersetzung
LANGUAGES = ("de", "en", "system")   # mögliche Werte der Einstellung "Sprache"
DEFAULT = "de"

STRINGS: dict[str, dict[str, str]] = {
    # ------------------------------------------------------------ core.py
    "core.err.no_backup_name": {
        "de": "Kein freier Dateiname für die Sicherung gefunden.",
        "en": "No free file name for the backup was found.",
    },
    "core.err.encrypted": {
        "de": "Das Archiv ist verschlüsselt.",
        "en": "The archive is encrypted.",
    },
    "core.err.too_big": {
        "de": "Das Archiv ist unplausibel groß (entpackt über 16 GB).",
        "en": "The archive is implausibly large (over 16 GB unpacked).",
    },
    "core.err.verify_entry": {
        "de": "Prüfung fehlgeschlagen (defekter Eintrag: {name}).",
        "en": "Verification failed (corrupt entry: {name}).",
    },
    "core.err.verify_list": {
        "de": "Prüfung fehlgeschlagen (Dateiliste weicht ab).",
        "en": "Verification failed (file list differs).",
    },
    "core.err.verify_content": {
        "de": "Prüfung fehlgeschlagen (Inhalt von {name} weicht ab).",
        "en": "Verification failed (content of {name} differs).",
    },
    "core.err.verify_badzip": {
        "de": "Prüfung fehlgeschlagen (kein gültiges Archiv): {err}",
        "en": "Verification failed (not a valid archive): {err}",
    },
    "core.err.verify_no_main": {
        "de": "Prüfung fehlgeschlagen (3D/3dmodel.model fehlt im Ergebnis).",
        "en": "Verification failed (3D/3dmodel.model is missing in the result).",
    },
    "core.err.verify_dirty": {
        "de": "Prüfung fehlgeschlagen (Ergebnis wäre nicht sauber). Nichts wurde verändert.",
        "en": "Verification failed (the result would not be clean). Nothing was changed.",
    },
    "core.err.no_file": {
        "de": "Datei nicht gefunden.",
        "en": "File not found.",
    },
    "core.err.bad_archive": {
        "de": "Beschädigtes Archiv: {err}",
        "en": "Corrupt archive: {err}",
    },
    "core.err.file_error": {
        "de": "Dateifehler: {err}",
        "en": "File error: {err}",
    },
    "core.skip.not_3mf": {
        "de": "keine .3mf-Datei",
        "en": "not a .3mf file",
    },
    "core.skip.zip_off": {
        "de": "ZIP-Erkennung ist ausgeschaltet",
        "en": "ZIP detection is switched off",
    },
    "core.err.not_zip": {
        "de": "keine gültige ZIP-Datei",
        "en": "not a valid ZIP file",
    },
    "core.err.not_3mf_zip": {
        "de": "keine gültige 3MF (kein ZIP-Archiv)",
        "en": "not a valid 3MF (not a ZIP archive)",
    },
    "core.skip.zip_no_3mf": {
        "de": "ZIP ohne 3MF-Inhalt (3D/3dmodel.model fehlt)",
        "en": "ZIP without 3MF content (3D/3dmodel.model is missing)",
    },
    "core.err.no_main": {
        "de": "keine gültige 3MF (3D/3dmodel.model fehlt)",
        "en": "not a valid 3MF (3D/3dmodel.model is missing)",
    },
    "core.skip.gcode": {
        "de": "enthält G-Code ({name}); unverändert gelassen",
        "en": "contains G-code ({name}); left unchanged",
    },
    "core.skip.clean": {
        "de": "bereits bereinigt, nichts zu tun",
        "en": "already clean, nothing to do",
    },
    "core.skip.own": {
        "de": "stammt aus Anycubic Slicer Next und wird nicht angefasst",
        "en": "comes from Anycubic Slicer Next and is left alone",
    },
    "core.note.own": {
        "de": "Die Datei stammt aus Anycubic Slicer Next (eigene Datei) und wurde auf Anforderung bereinigt.",
        "en": "The file comes from Anycubic Slicer Next (your own file) and was cleaned on request.",
    },
    "core.note.plates": {
        "de": "Die Datei hatte {n} Platten. Objekte können außerhalb des Druckbetts liegen: "
              "im Slicer mit A anordnen.",
        "en": "The file had {n} plates. Objects may lie outside the print bed: use Arrange (A) "
              "in the slicer.",
    },
    "core.err.no_backup_dir": {
        "de": "Kein Sicherungsordner angegeben.",
        "en": "No backup folder given.",
    },
    "core.err.backup_dir": {
        "de": "Sicherungsordner nicht verfügbar: {err}",
        "en": "Backup folder not available: {err}",
    },
    "core.err.backup": {
        "de": "Sicherung nicht möglich: {err}",
        "en": "Backup not possible: {err}",
    },
    "core.err.backup_mismatch": {
        "de": "Die Sicherung stimmt nicht mit dem Original überein.",
        "en": "The backup does not match the original.",
    },
    "core.err.changed": {
        "de": "Die Datei wurde während der Bereinigung verändert. Nichts wurde verändert.",
        "en": "The file changed during cleaning. Nothing was changed.",
    },
    "core.err.replace": {
        "de": "Die Datei konnte nicht ersetzt werden (vermutlich in einem anderen Programm "
              "geöffnet): {err}",
        "en": "The file could not be replaced (probably open in another program): {err}",
    },
    "core.note.zip_delete": {
        "de": "Die ursprüngliche ZIP-Datei konnte nicht gelöscht werden: {err}",
        "en": "The original ZIP file could not be deleted: {err}",
    },
    "core.part.meta": {
        "de": "Metadata/ entfernt ({n} Dateien)",
        "en": "Metadata/ removed ({n} files)",
    },
    "core.part.preview": {
        "de": "{n} Vorschaubild(er) behalten",
        "en": "{n} preview image(s) kept",
    },
    "core.part.aux": {
        "de": "Auxiliaries/ entfernt ({n} Dateien)",
        "en": "Auxiliaries/ removed ({n} files)",
    },
    "core.part.rels": {
        "de": "{n} tote Verweise in _rels/.rels entfernt",
        "en": "{n} dead references in _rels/.rels removed",
    },
    "core.part.paint": {
        "de": "aufgemalte Farben entfernt",
        "en": "painted colours removed",
    },
    "core.part.creator": {
        "de": "fremde Angaben (Slicer, Profil, Designer) entfernt",
        "en": "third-party details removed (slicer, profile, designer)",
    },
    "core.msg.would_clean": {
        "de": "würde bereinigen: {parts}",
        "en": "would clean: {parts}",
    },
    "core.msg.cleaned": {
        "de": "bereinigt: {parts}; {before} -> {after}",
        "en": "cleaned: {parts}; {before} -> {after}",
    },
    "core.msg.rezip": {
        "de": "; neu: {name}",
        "en": "; new: {name}",
    },

    # ------------------------------------------------------------ watcher.py
    "watch.err.no_watchdog": {
        "de": "Das Paket watchdog fehlt (pip install watchdog).",
        "en": "The watchdog package is missing (pip install watchdog).",
    },
    "watch.err.folder": {
        "de": "Ordner nicht überwachbar ({path}): {err}",
        "en": "Folder cannot be watched ({path}): {err}",
    },
    "watch.err.start": {
        "de": "Die Ordnerüberwachung konnte nicht gestartet werden: {err}",
        "en": "Folder watching could not be started: {err}",
    },

    # ------------------------------------------------------------ undo.py
    "undo.err.incomplete": {
        "de": "Der Eintrag in der Merkliste ist unvollständig.",
        "en": "The entry in the list is incomplete.",
    },
    "undo.err.no_backup": {
        "de": "Die Sicherung wurde nicht gefunden:\n{path}",
        "en": "The backup was not found:\n{path}",
    },
    "undo.err.no_folder": {
        "de": "Der Ordner existiert nicht mehr:\n{path}",
        "en": "The folder no longer exists:\n{path}",
    },
    "undo.err.unreadable": {
        "de": "Die Datei ist nicht lesbar: {err}",
        "en": "The file is not readable: {err}",
    },
    "undo.err.changed": {
        "de": "Die bereinigte Datei wurde seitdem verändert. Aus Sicherheit wird nichts "
              "überschrieben. Das Original liegt hier:\n{path}",
        "en": "The cleaned file has been changed since. For safety nothing is overwritten. "
              "The original is here:\n{path}",
    },
    "undo.err.exists": {
        "de": "Am ursprünglichen Ort liegt bereits eine Datei:\n{path}",
        "en": "A file already exists at the original location:\n{path}",
    },
    "undo.err.restore": {
        "de": "Wiederherstellen nicht möglich: {err}",
        "en": "Restoring not possible: {err}",
    },
    "undo.note.delete": {
        "de": "\nHinweis: Die bereinigte Datei konnte nicht gelöscht werden: {err}",
        "en": "\nNote: The cleaned file could not be deleted: {err}",
    },
    "undo.ok": {
        "de": "Wiederhergestellt: {name}{note}",
        "en": "Restored: {name}{note}",
    },

    # ------------------------------------------------------------ shellmenu.py
    "menu.clean": {
        "de": "3MF bereinigen",
        "en": "Clean 3MF",
    },
    "menu.clean_open": {
        "de": "3MF bereinigen und im Slicer öffnen",
        "en": "Clean 3MF and open in slicer",
    },
    "menu.err.unsupported": {
        "de": "Das Datei-Menü wird auf diesem System nicht unterstützt.",
        "en": "The file menu is not supported on this system.",
    },
    "linux.comment": {
        "de": "Slicer-Einstellungen aus 3MF-Dateien entfernen",
        "en": "Remove slicer settings from 3MF files",
    },

    # ------------------------------------------------------------ autostart.py
    "autostart.err.unsupported": {
        "de": "Autostart wird auf diesem System nicht unterstützt.",
        "en": "Autostart is not supported on this system.",
    },

    # ------------------------------------------------------------ app.py
    "app.status.off": {"de": "Aus", "en": "Off"},
    "app.status.paused": {"de": "Pausiert", "en": "Paused"},
    "app.status.active": {"de": "Aktiv · {n} Ordner", "en": "Active · {n} folders"},
    "app.status.no_folder": {"de": "Kein Ordner eingetragen", "en": "No folder added"},
    "app.err.settings_save": {
        "de": "Die Einstellungen konnten nicht gespeichert werden:\n{err}",
        "en": "The settings could not be saved:\n{err}",
    },
    "app.err.autostart": {
        "de": "Der Autostart konnte nicht geändert werden:\n{err}",
        "en": "Autostart could not be changed:\n{err}",
    },
    "app.err.menu": {
        "de": "Das Explorer-Menü konnte nicht geändert werden:\n{err}",
        "en": "The Explorer menu could not be changed:\n{err}",
    },
    "app.info.no_folder_first": {
        "de": "Trage zuerst in den Einstellungen mindestens einen Ordner ein.",
        "en": "First add at least one folder in the settings.",
    },
    "app.info.no_files": {"de": "Keine 3MF-Dateien gefunden.", "en": "No 3MF files found."},
    "app.summary.counts": {
        "de": "{cleaned} bereinigt, {skipped} übersprungen, {errors} Fehler.",
        "en": "{cleaned} cleaned, {skipped} skipped, {errors} errors.",
    },
    "app.summary.backups": {"de": "\nOriginale: {path}", "en": "\nOriginals: {path}"},
    "app.notify.cleaned": {"de": "Bereinigt", "en": "Cleaned"},
    "app.notify.error": {"de": "Fehler", "en": "Error"},
    "app.notify.scan": {"de": "Ordner prüfen", "en": "Check folders"},
    "app.scan.found": {"de": "{n} Datei(en) werden geprüft.", "en": "{n} file(s) will be checked."},
    "app.scan.none": {
        "de": "Keine passenden Dateien in den überwachten Ordnern.",
        "en": "No matching files in the watched folders.",
    },
    "app.undo.none": {
        "de": "Es gibt keine Bereinigung, die sich rückgängig machen lässt.",
        "en": "There is no cleaning that can be undone.",
    },
    "app.undo.ask": {
        "de": "Das Original von „{name}“ aus der Sicherung wiederherstellen?\n"
              "Die bereinigte Datei wird dabei ersetzt.",
        "en": "Restore the original of \"{name}\" from the backup?\n"
              "The cleaned file will be replaced.",
    },
    "app.already_running": {
        "de": "Das Programm läuft bereits (siehe Tray-Symbol).",
        "en": "The program is already running (see the tray icon).",
    },
    "app.already_running_cli": {
        "de": "Das Programm läuft bereits.",
        "en": "The program is already running.",
    },
    "tray.pause.1h": {"de": "1 Stunde", "en": "1 hour"},
    "tray.pause.restart": {"de": "Bis zum Neustart", "en": "Until restart"},
    "tray.pause.resume": {"de": "Fortsetzen", "en": "Resume"},
    "tray.open": {"de": "Öffnen", "en": "Open"},
    "tray.watch": {"de": "Ordnerüberwachung", "en": "Folder watching"},
    "tray.pause": {"de": "Pausieren", "en": "Pause"},
    "tray.scan": {"de": "Jetzt alle prüfen", "en": "Check all now"},
    "tray.settings": {"de": "Einstellungen", "en": "Settings"},
    "tray.info": {"de": "Info", "en": "Info"},
    "tray.quit": {"de": "Beenden", "en": "Quit"},

    # ------------------------------------------------------------ menurun.py
    "menu.err.no_slicer": {
        "de": "Kein Slicer-Programm eingetragen (Einstellungen → Explorer).",
        "en": "No slicer program set (Settings → Explorer).",
    },
    "menu.err.slicer_start": {
        "de": "Der Slicer konnte nicht gestartet werden: {err}",
        "en": "The slicer could not be started: {err}",
    },

    # ------------------------------------------------------------ cli.py
    "cli.desc": {
        "de": "{app} {ver} (von {author}): entfernt Slicer-Einstellungen (Metadata/) aus "
              "3MF-Dateien, damit dein Slicer nur die Geometrie lädt.",
        "en": "{app} {ver} (by {author}): removes slicer settings (Metadata/) from 3MF files "
              "so your slicer loads only the geometry.",
    },
    "cli.epilog": {
        "de": "Beispiele:\n"
              "  python cleaner.py \"Halter.3mf\"\n"
              "  python cleaner.py Datei1.3mf Datei2.3mf \"D:\\Downloads\"\n"
              "  python cleaner.py --dry-run \"Halter.3mf\"        (nur anzeigen, nichts ändern)\n"
              "\n"
              "Das Original wird vor jeder Änderung in den Sicherungsordner kopiert.\n"
              "Projekt: {url}\n",
        "en": "Examples:\n"
              "  python cleaner.py \"Bracket.3mf\"\n"
              "  python cleaner.py file1.3mf file2.3mf \"D:\\Downloads\"\n"
              "  python cleaner.py --dry-run \"Bracket.3mf\"       (show only, change nothing)\n"
              "\n"
              "The original is copied to the backup folder before any change.\n"
              "Project: {url}\n",
    },
    "cli.arg.paths": {
        "de": "3MF-Dateien (auch WhatsApp-ZIPs) oder Ordner",
        "en": "3MF files (also WhatsApp ZIPs) or folders",
    },
    "cli.arg.backup_dir": {
        "de": "Sicherungsordner (Standard: siehe Einstellungen)",
        "en": "Backup folder (default: see settings)",
    },
    "cli.arg.date_folders": {
        "de": "Sicherungen in Unterordnern nach Datum",
        "en": "Backups in date subfolders",
    },
    "cli.arg.remove_aux": {
        "de": "Ordner Auxiliaries/ zusätzlich entfernen (Standard aus)",
        "en": "Also remove the Auxiliaries/ folder (off by default)",
    },
    "cli.arg.no_preview": {
        "de": "Vorschaubilder mit entfernen (dann kein Mini-Bild im Ordner)",
        "en": "also remove preview images (then no thumbnail in the folder)",
    },
    "cli.arg.strip_paint": {
        "de": "aufgemalte Farben zusätzlich entfernen",
        "en": "also remove painted colours",
    },
    "cli.arg.strip_creator": {
        "de": "Slicer-, Profil- und Designer-Angaben im Modell entfernen "
              "(Titel und Beschreibung bleiben)",
        "en": "remove slicer, profile and designer details from the model "
              "(title and description are kept)",
    },
    "cli.arg.no_zip": {
        "de": "ZIP-Dateien nicht als 3MF behandeln",
        "en": "do not treat ZIP files as 3MF",
    },
    "cli.arg.skip_own": {
        "de": "Dateien aus Anycubic Slicer Next überspringen (wie die Ordnerüberwachung)",
        "en": "skip files from Anycubic Slicer Next (like folder watching)",
    },
    "cli.arg.dry_run": {
        "de": "nur anzeigen, was passieren würde",
        "en": "only show what would happen",
    },
    "cli.arg.no_pause": {
        "de": "am Ende nicht auf Enter warten",
        "en": "do not wait for Enter at the end",
    },
    "cli.arg.tray": {
        "de": "Fenster minimiert im Tray starten (wird vom Autostart benutzt)",
        "en": "start minimised in the tray (used by autostart)",
    },
    "cli.arg.from_menu": {
        "de": "Aufruf aus dem Explorer-Menü (sammelt mehrere Dateien, zeigt eine Meldung)",
        "en": "call from the Explorer menu (collects several files, shows one message)",
    },
    "cli.arg.open": {
        "de": "mit --from-menu: danach im eingetragenen Slicer öffnen",
        "en": "with --from-menu: afterwards open in the configured slicer",
    },
    "cli.tag.error": {"de": "[FEHLER]", "en": "[ERROR]"},
    "cli.hint": {"de": "Hinweis: {n}", "en": "Note: {n}"},
    "cli.err.no_gui": {
        "de": "Für das Fenster fehlen Pakete ({err}).\nInstallieren mit:\n"
              "  pip install customtkinter pystray pillow watchdog\n\n"
              "Dateien lassen sich weiterhin auf der Kommandozeile bereinigen (siehe --help).",
        "en": "Packages for the window are missing ({err}).\nInstall with:\n"
              "  pip install customtkinter pystray pillow watchdog\n\n"
              "You can still clean files on the command line (see --help).",
    },
    "cli.done": {
        "de": "{total} Datei(en): {done} {word}, {skipped} übersprungen, {errors} Fehler.",
        "en": "{total} file(s): {done} {word}, {skipped} skipped, {errors} errors.",
    },
    "cli.word.checked": {"de": "geprüft", "en": "checked"},
    "cli.word.cleaned": {"de": "bereinigt", "en": "cleaned"},
    "cli.backups": {"de": "Originale liegen in: {path}", "en": "Originals are in: {path}"},
    "cli.none": {"de": "Keine 3MF-Dateien gefunden.", "en": "No 3MF files found."},
    "cli.press_enter": {"de": "\nZum Beenden Enter drücken ...", "en": "\nPress Enter to exit ..."},

    # ------------------------------------------------------------ ui.py (Hauptfenster)
    "ui.common.ok": {"de": "OK", "en": "OK"},
    "ui.main.drop.title_dnd": {"de": "3MF-Dateien hier ablegen", "en": "Drop 3MF files here"},
    "ui.main.drop.title": {"de": "3MF-Dateien auswählen", "en": "Select 3MF files"},
    "ui.main.drop.hint": {
        "de": "Beliebig viele Dateien oder Ordner. Das Original landet automatisch in der Sicherung.",
        "en": "Any number of files or folders. The original is backed up automatically.",
    },
    "ui.main.drop.hint_no_dnd": {
        "de": "Beliebig viele Dateien oder Ordner. Das Original landet automatisch in der "
              "Sicherung.\nZum Ablegen im Fenster: pip install tkinterdnd2",
        "en": "Any number of files or folders. The original is backed up automatically.\n"
              "To drop into the window: pip install tkinterdnd2",
    },
    "ui.main.pick_files": {"de": "Dateien auswählen", "en": "Select files"},
    "ui.main.pick_folder": {"de": "Ordner auswählen", "en": "Select folder"},
    "ui.main.watch": {"de": "Ordnerüberwachung", "en": "Folder watching"},
    "ui.main.recent": {"de": "Zuletzt bearbeitet", "en": "Recently processed"},
    "ui.main.recent.none": {"de": "Noch nichts bearbeitet", "en": "Nothing processed yet"},
    "ui.main.recent.clear": {"de": "Liste leeren", "en": "Clear list"},
    "ui.main.recent.remove": {"de": "Eintrag entfernen", "en": "Remove entry"},
    "ui.main.recent.cleaned": {"de": "Bereinigt", "en": "Cleaned"},
    "ui.main.recent.skipped": {"de": "Übersprungen", "en": "Skipped"},
    "ui.main.recent.error": {"de": "Fehler", "en": "Error"},
    "ui.main.folders.more": {"de": "+ {n} weitere", "en": "+ {n} more"},
    "ui.main.folders.none": {"de": "Noch kein Ordner eingetragen", "en": "No folder added yet"},
    "ui.main.backup": {"de": "Sicherung: {path}", "en": "Backup: {path}"},
    "ui.main.undo": {"de": "Letzte Bereinigung rückgängig", "en": "Undo last cleaning"},
    "ui.main.dialog.pick_files": {"de": "3MF-Dateien auswählen", "en": "Select 3MF files"},
    "ui.main.dialog.pick_folder": {
        "de": "Ordner mit 3MF-Dateien auswählen",
        "en": "Select folder with 3MF files",
    },
    "ui.main.drop.error": {"de": "Ablegen nicht möglich: {err}", "en": "Dropping not possible: {err}"},
    "ui.filetype.3mf_zip": {"de": "3MF und ZIP", "en": "3MF and ZIP"},
    "ui.filetype.all": {"de": "Alle Dateien", "en": "All files"},
    "ui.filetype.programs": {"de": "Programme", "en": "Programs"},

    # ------------------------------------------------------------ ui.py (Einstellungen)
    "ui.set.title": {"de": "Einstellungen", "en": "Settings"},
    "ui.set.page.auto": {"de": "Automatik", "en": "Automation"},
    "ui.set.page.clean": {"de": "Bereinigen", "en": "Cleaning"},
    "ui.set.page.program": {"de": "Programm", "en": "Program"},
    "ui.set.page.explorer": {"de": "Explorer", "en": "Explorer"},
    "ui.set.page.log": {"de": "Protokoll", "en": "Log"},
    "ui.set.save": {"de": "Speichern", "en": "Save"},
    "ui.set.cancel": {"de": "Abbrechen", "en": "Cancel"},
    "ui.set.location": {
        "de": "Einstellungen liegen in {path}",
        "en": "Settings are stored in {path}",
    },
    # Automatik
    "ui.set.auto.watch.title": {
        "de": "Ordner automatisch überwachen",
        "en": "Watch folders automatically",
    },
    "ui.set.auto.watch.desc": {
        "de": "Neue 3MF-Dateien werden sofort bereinigt.",
        "en": "New 3MF files are cleaned immediately.",
    },
    "ui.set.auto.subfolders": {"de": "Unterordner mitüberwachen", "en": "Also watch subfolders"},
    "ui.set.auto.zip.title": {"de": "WhatsApp-ZIPs erkennen", "en": "Detect WhatsApp ZIPs"},
    "ui.set.auto.zip.desc": {
        "de": "ZIP-Dateien mit einer 3MF darin werden behandelt.",
        "en": "ZIP files that contain a 3MF are processed.",
    },
    "ui.set.auto.skipown.title": {"de": "Eigene Dateien überspringen", "en": "Skip own files"},
    "ui.set.auto.skipown.desc": {
        "de": "Dateien aus Anycubic Slicer Next bleiben unberührt.",
        "en": "Files from Anycubic Slicer Next are left untouched.",
    },
    "ui.set.auto.folder.remove": {"de": "Entfernen", "en": "Remove"},
    "ui.set.auto.folder.add": {"de": "Ordner hinzufügen …", "en": "Add folder …"},
    "ui.set.auto.folder.dialog": {
        "de": "Ordner zum Überwachen auswählen",
        "en": "Select folder to watch",
    },
    # Bereinigen
    "ui.set.clean.aux.title": {"de": "Auxiliaries-Ordner entfernen", "en": "Remove Auxiliaries folder"},
    "ui.set.clean.aux.desc": {
        "de": "Ersteller-Bilder und Anleitungen (standardmäßig aus).",
        "en": "Creator pictures and manuals (off by default).",
    },
    "ui.set.clean.preview.title": {"de": "Vorschaubild behalten", "en": "Keep preview image"},
    "ui.set.clean.preview.desc": {
        "de": "Die Bilder in Metadata/ bleiben, damit der Ordner weiterhin ein Mini-Bild zeigt.",
        "en": "The images in Metadata/ are kept so the folder still shows a thumbnail.",
    },
    "ui.set.clean.paint.title": {"de": "Aufgemalte Farben entfernen", "en": "Remove painted colours"},
    "ui.set.clean.creator.title": {"de": "Fremde Angaben löschen", "en": "Delete third-party details"},
    "ui.set.clean.creator.desc": {
        "de": "Slicer, Druckprofil, Designer und Konto-Kennungen im Modell. "
              "Titel und Beschreibung bleiben.",
        "en": "Slicer, print profile, designer and account IDs inside the model. "
              "Title and description are kept.",
    },
    "ui.set.clean.backup.title": {"de": "Sicherungsordner", "en": "Backup folder"},
    "ui.set.clean.backup.change": {"de": "Ändern …", "en": "Change …"},
    "ui.set.clean.backup.dialog": {"de": "Sicherungsordner auswählen", "en": "Select backup folder"},
    "ui.set.clean.dates.title": {"de": "Unterordner nach Datum", "en": "Date subfolders"},
    # Programm
    "ui.set.prog.autostart.title": {"de": "Mit Windows starten", "en": "Start with Windows"},
    "ui.set.prog.autostart.desc": {
        "de": "Startet minimiert im Tray.",
        "en": "Starts minimised in the tray.",
    },
    "ui.set.prog.autostart.disabled": {"de": "Nur unter Windows verfügbar.", "en": "Only available on Windows."},
    "ui.set.prog.notify.title": {"de": "Benachrichtigungen", "en": "Notifications"},
    "ui.set.prog.notify.desc": {
        "de": "Meldung, wenn die Überwachung eine Datei bereinigt hat.",
        "en": "Message when watching has cleaned a file.",
    },
    "ui.set.prog.updates.title": {"de": "Nach Updates suchen", "en": "Check for updates"},
    "ui.set.prog.updates.desc": {
        "de": "Beim Start still auf GitHub prüfen (Standard aus; dabei wird eine Verbindung aufgebaut).",
        "en": "Silently check GitHub at start (off by default; this opens a connection).",
    },
    "ui.set.prog.lang.title": {"de": "Sprache", "en": "Language"},
    "ui.set.prog.lang.desc": {"de": "Deutsch, Englisch oder wie Windows.", "en": "German, English or like Windows."},
    "ui.set.prog.theme.title": {"de": "Darstellung", "en": "Appearance"},
    "ui.set.prog.theme.desc": {"de": "Dunkel, Hell oder wie Windows.", "en": "Dark, light or like Windows."},
    "ui.set.prog.tray_note": {
        "de": "Beim Schließen läuft das Programm im Tray weiter, solange die Überwachung an ist "
              "(Rechtsklick auf das Symbol: Beenden).",
        "en": "When you close the window the program keeps running in the tray while watching is on "
              "(right-click the icon: Quit).",
    },
    # Explorer
    "ui.set.exp.menu.title": {"de": "Rechtsklick-Menü", "en": "Right-click menu"},
    "ui.set.exp.menu.desc": {
        "de": "Eintrag „3MF bereinigen“ im Explorer (unter Windows 11 bei „Weitere Optionen anzeigen“).",
        "en": "“Clean 3MF” entry in Explorer (on Windows 11 under “Show more options”).",
    },
    "ui.set.exp.menu.disabled": {"de": "Nur unter Windows verfügbar.", "en": "Only available on Windows."},
    "ui.set.exp.slicer.title": {"de": "Slicer-Programm", "en": "Slicer program"},
    "ui.set.exp.slicer.desc": {
        "de": "Für den zweiten Eintrag „Bereinigen und im Slicer öffnen“: {path}",
        "en": "For the second entry “Clean and open in slicer”: {path}",
    },
    "ui.set.exp.slicer.notset": {"de": "nicht festgelegt", "en": "not set"},
    "ui.set.exp.slicer.pick": {"de": "Auswählen …", "en": "Select …"},
    "ui.set.exp.slicer.clear": {"de": "Leeren", "en": "Clear"},
    "ui.set.exp.slicer.dialog": {"de": "Slicer-Programm auswählen", "en": "Select slicer program"},
    # Protokoll
    "ui.set.log.title": {"de": "Protokoll", "en": "Log"},
    "ui.set.log.desc": {"de": "Was wann bearbeitet wurde.", "en": "What was processed when."},
    "ui.set.log.show": {"de": "Anzeigen", "en": "Show"},
    "ui.set.log.data.title": {"de": "Datenordner", "en": "Data folder"},
    "ui.set.log.backup.title": {"de": "Sicherungsordner", "en": "Backup folder"},
    "ui.set.open": {"de": "Öffnen", "en": "Open"},
    # Sprach-/Darstellungsauswahl (Reihenfolge = Werte)
    "ui.set.lang.de": {"de": "Deutsch", "en": "German"},
    "ui.set.lang.en": {"de": "Englisch", "en": "English"},
    "ui.set.lang.system": {"de": "System", "en": "System"},
    "ui.set.theme.dark": {"de": "Dunkel", "en": "Dark"},
    "ui.set.theme.light": {"de": "Hell", "en": "Light"},
    "ui.set.theme.system": {"de": "System", "en": "System"},

    # ------------------------------------------------------------ ui.py (Sonstiges/Info)
    "ui.open.error": {
        "de": "Konnte nicht geöffnet werden:\n{path}\n\n{err}",
        "en": "Could not be opened:\n{path}\n\n{err}",
    },
    "ui.info.title": {"de": "Info – {app}", "en": "Info – {app}"},
    "ui.info.tagline": {"de": "Version {ver} · erstellt von {author}", "en": "Version {ver} · created by {author}"},
    "ui.info.desc": {
        "de": "Entfernt Slicer-Einstellungen aus 3MF-Dateien, damit dein Slicer nur die "
              "Geometrie lädt.",
        "en": "Removes slicer settings from 3MF files so your slicer loads only the geometry.",
    },
    "ui.info.step1": {
        "de": "Dateien oder Ordner auf das Fenster ziehen oder über „Dateien auswählen“ wählen.",
        "en": "Drag files or folders onto the window, or choose them via “Select files”.",
    },
    "ui.info.step2": {
        "de": "Das Original wandert in die Sicherung, die Datei wird bereinigt.",
        "en": "The original goes to the backup, the file is cleaned.",
    },
    "ui.info.step3": {
        "de": "Im Slicer öffnen: Es wird nur die Geometrie geladen.",
        "en": "Open in the slicer: only the geometry is loaded.",
    },
    "ui.info.step4": {
        "de": "Fehler passiert? „Letzte Bereinigung rückgängig“ holt das Original zurück.",
        "en": "Something went wrong? “Undo last cleaning” brings the original back.",
    },
    "ui.info.github": {"de": "GitHub-Projekt", "en": "GitHub project"},
    "ui.info.licenses": {"de": "Lizenzhinweise", "en": "Licence notices"},
    "ui.info.open_backup": {"de": "Sicherungsordner öffnen", "en": "Open backup folder"},
    "ui.info.update_btn": {"de": "Nach Updates suchen", "en": "Check for updates"},
    "ui.update.none": {
        "de": "Du nutzt bereits die neueste Version ({cur}).",
        "en": "You already have the latest version ({cur}).",
    },
    "ui.update.available": {
        "de": "Version {ver} ist verfügbar – du hast {cur}.\n\nDownload-Seite im Browser öffnen?",
        "en": "Version {ver} is available – you have {cur}.\n\nOpen the download page in your browser?",
    },
    "ui.update.error": {
        "de": "Nach Updates konnte nicht gesucht werden (keine Verbindung?).",
        "en": "Could not check for updates (no connection?).",
    },
    "ui.info.footer": {
        "de": "{lic}-Lizenz · nicht mit Anycubic oder Bambu Lab verbunden",
        "en": "{lic} licence · not affiliated with Anycubic or Bambu Lab",
    },
    "ui.info.third_party": {
        "de": "Verwendete Bibliotheken:\n\ncustomtkinter (MIT)\npystray (LGPL-3.0)\nPillow (HPND)\n"
              "watchdog (Apache-2.0)\ntkinterdnd2 (MIT, optional)\n\n"
              "{app} selbst steht unter der {lic}-Lizenz.\n"
              "Nicht mit Anycubic, Bambu Lab oder anderen Slicer-Herstellern verbunden.",
        "en": "Libraries used:\n\ncustomtkinter (MIT)\npystray (LGPL-3.0)\nPillow (HPND)\n"
              "watchdog (Apache-2.0)\ntkinterdnd2 (MIT, optional)\n\n"
              "{app} itself is under the {lic} licence.\n"
              "Not affiliated with Anycubic, Bambu Lab or other slicer vendors.",
    },
}

_requested = DEFAULT  # "de", "en" oder "system"


def system_language() -> str:
    """Sprache des Betriebssystems auf 'de' oder 'en' abbilden (alles andere -> 'en')."""
    if sys.platform == "win32":
        try:
            import ctypes

            langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            if (langid & 0x3FF) == 0x07:  # 0x07 = Deutsch
                return "de"
            return "en"
        except Exception:  # noqa: BLE001
            pass
    for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        value = os.environ.get(var)
        if value and value.lower().startswith("de"):
            return "de"
    return "en"


def resolve(lang: str) -> str:
    """Einstellungswert ('de', 'en', 'system') in eine echte Sprache umsetzen."""
    if lang == "system":
        return system_language()
    return lang if lang in SUPPORTED else DEFAULT


def set_language(lang: str) -> None:
    global _requested
    _requested = lang if lang in LANGUAGES else DEFAULT


def requested_language() -> str:
    """Der eingestellte Wert, z. B. 'system'."""
    return _requested


def language() -> str:
    """Die gerade wirksame Sprache ('de' oder 'en')."""
    return resolve(_requested)


def decimal_separator() -> str:
    return "," if language() == "de" else "."


def t(key: str, **kwargs) -> str:
    """Übersetzten Text holen. Unbekannter Schlüssel -> Schlüssel selbst."""
    entry = STRINGS.get(key)
    if entry is None:
        return key
    text = entry.get(language()) or entry.get(DEFAULT) or key
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, IndexError):
            return text
    return text
