"""Kommandozeile und Drag & Drop (mehrere Dateien oder Ordner nacheinander)."""
from __future__ import annotations

import argparse
import sys
from typing import List, Optional

from . import AUTHOR, APP_NAME, PROJECT_URL, __version__, i18n, paths
from . import config, service
from .core import Result


def epilog() -> str:
    return i18n.t("cli.epilog", url=PROJECT_URL)


def tags() -> dict:
    return {"cleaned": "[OK]    ", "would_clean": "[TEST]  ", "skipped": "[--]    ",
            "error": i18n.t("cli.tag.error")}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="cleaner",
        description=i18n.t("cli.desc", app=APP_NAME, ver=__version__, author=AUTHOR),
        epilog=epilog(),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("pfade", nargs="*", metavar="DATEI_ODER_ORDNER", help=i18n.t("cli.arg.paths"))
    p.add_argument("--backup-dir", metavar="ORDNER", help=i18n.t("cli.arg.backup_dir"))
    p.add_argument("--date-folders", action="store_true", help=i18n.t("cli.arg.date_folders"))
    p.add_argument("--remove-auxiliaries", action="store_true", help=i18n.t("cli.arg.remove_aux"))
    p.add_argument("--no-preview", action="store_true", help=i18n.t("cli.arg.no_preview"))
    p.add_argument("--strip-paint", action="store_true", help=i18n.t("cli.arg.strip_paint"))
    p.add_argument("--strip-creator", action="store_true", help=i18n.t("cli.arg.strip_creator"))
    p.add_argument("--no-zip", action="store_true", help=i18n.t("cli.arg.no_zip"))
    p.add_argument("--skip-own", action="store_true", help=i18n.t("cli.arg.skip_own"))
    p.add_argument("--dry-run", action="store_true", help=i18n.t("cli.arg.dry_run"))
    p.add_argument("--no-pause", action="store_true", help=i18n.t("cli.arg.no_pause"))
    p.add_argument("--tray", action="store_true", help=i18n.t("cli.arg.tray"))
    p.add_argument("--from-menu", action="store_true", help=i18n.t("cli.arg.from_menu"))
    p.add_argument("--open", action="store_true", help=i18n.t("cli.arg.open"))
    p.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    return p


def _print_result(res: Result) -> None:
    print(f"{tags().get(res.status, '[?]')} {res.source.name}: {res.message}")
    for n in res.notes:
        print(f"           {i18n.t('cli.hint', n=n)}")


def main(argv: Optional[List[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass
    i18n.set_language(config.load().language)
    args = build_parser().parse_args(argv)
    if args.pfade and (args.from_menu or sys.stdout is None):
        # Explorer-Menü oder Programm ohne Konsole (.exe): Meldung als Fenster statt als Text
        from .menurun import run as run_menu
        return run_menu(args.pfade, open_after=args.open)
    if not args.pfade:
        try:
            from .app import run_app
        except ImportError as e:
            print(i18n.t("cli.err.no_gui", err=e))
            return 1
        return run_app(start_hidden=args.tray)

    s = config.load()
    if args.remove_auxiliaries:
        s.remove_auxiliaries = True
    if args.no_preview:
        s.keep_preview = False
    if args.strip_paint:
        s.strip_paint = True
    if args.strip_creator:
        s.strip_creator = True
    if args.date_folders:
        s.backup_date_folders = True
    if args.no_zip:
        s.detect_zip = False
    if args.backup_dir:
        s.backup_dir = args.backup_dir
    opts = config.to_options(s, skip_own=args.skip_own, dry_run=args.dry_run)

    results = service.process(args.pfade, opts)
    for r in results:
        _print_result(r)
    counts = {k: sum(1 for r in results if r.status == k) for k in tags()}
    done = counts["cleaned"] + counts["would_clean"]
    word = i18n.t("cli.word.checked") if args.dry_run else i18n.t("cli.word.cleaned")
    print("\n" + i18n.t("cli.done", total=len(results), done=done, word=word,
                        skipped=counts["skipped"], errors=counts["error"]))
    if counts["cleaned"]:
        print(i18n.t("cli.backups", path=opts.backup_dir))
    if not results:
        print(i18n.t("cli.none"))
    if not args.no_pause and sys.stdin is not None and sys.stdin.isatty():
        try:
            input(i18n.t("cli.press_enter"))
        except EOFError:
            pass
    return 1 if counts["error"] else 0
