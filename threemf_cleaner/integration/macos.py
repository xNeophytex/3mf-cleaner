"""System-Backend für macOS.

Autostart:  ein LaunchAgent (~/Library/LaunchAgents/<label>.plist). macOS lädt
            diese Dateien beim Anmelden; keine Systemrechte nötig.

Datei-Menü: macOS kennt keine einfache Eintragsliste wie Windows. Deshalb wird
            eine Finder-Schnellaktion (Automator-Workflow) unter ~/Library/Services
            abgelegt; sie erscheint im Finder-Rechtsklick unter "Schnellaktionen".
            Das fertige .app-Programm meldet zugleich .3mf als zulässigen
            Dateityp an, sodass auch "Öffnen mit" funktioniert.
"""
from __future__ import annotations

import plistlib
import shutil
import uuid
from pathlib import Path

from .. import i18n, paths

LABEL = "dev.xneophytex.3mf-cleaner"


# ----------------------------------------------------------------- Ordner
def launch_agents_dir() -> Path:
    return paths.home_dir() / "Library" / "LaunchAgents"


def agent_path() -> Path:
    return launch_agents_dir() / f"{LABEL}.plist"


def services_dir() -> Path:
    return paths.home_dir() / "Library" / "Services"


def workflow_path(open_after: bool = False) -> Path:
    name = i18n.t("menu.clean_open") if open_after else i18n.t("menu.clean")
    return services_dir() / f"{name}.workflow"


# ----------------------------------------------------------------- Autostart
def autostart_command() -> str:
    return paths.program_command("--tray")


def autostart_is_enabled() -> bool:
    return agent_path().is_file()


def autostart_set_enabled(on: bool) -> None:
    path = agent_path()
    if not on:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "Label": LABEL,
        "ProgramArguments": paths.program_argv(["--tray"]),
        "RunAtLoad": True,
    }
    with open(path, "wb") as fh:
        plistlib.dump(data, fh)


# ----------------------------------------------------------------- Datei-Menü
def menu_is_installed() -> bool:
    return workflow_path(False).is_dir()


def _shell_workflow(command: str, title: str) -> dict:
    return {
        "AMApplicationBuild": "521",
        "AMApplicationVersion": "2.10",
        "AMDocumentVersion": "2",
        "actions": [
            {
                "action": {
                    "AMAccepts": {"Container": "List", "Optional": False,
                                  "Types": ["com.apple.cocoa.string"]},
                    "AMActionVersion": "2.0.3",
                    "AMApplication": ["Automator"],
                    "AMParameterProperties": {
                        "COMMAND_STRING": {},
                        "CheckedForUserDefaultShell": {},
                        "inputMethod": {},
                        "shell": {},
                        "source": {},
                    },
                    "AMProvides": {"Container": "List", "Types": ["com.apple.cocoa.string"]},
                    "ActionBundlePath": "/System/Library/Automator/Run Shell Script.action",
                    "ActionName": "Run Shell Script",
                    "ActionParameters": {
                        "COMMAND_STRING": command,
                        "CheckedForUserDefaultShell": True,
                        "inputMethod": 1,  # 1 = Eingabe als Argumente ($@)
                        "shell": "/bin/sh",
                        "source": "",
                    },
                    "BundleIdentifier": "com.apple.Automator.RunShellScript",
                    "CFBundleVersion": "2.0.3",
                    "CanShowSelectedItemsWhenRun": False,
                    "CanShowWhenRun": True,
                    "Category": ["AMCategoryUtilities"],
                    "Class Name": "RunShellScript",
                    "InputUUID": str(uuid.uuid4()).upper(),
                    "Keywords": ["Shell", "Script", "Command", "Run", "Unix"],
                    "Location": "/System/Library/Automator/Run Shell Script.action",
                    "Name": "Run Shell Script",
                    "OutputUUID": str(uuid.uuid4()).upper(),
                    "Outputs": {},
                    "Parameters": {},
                    "RequiredResources": {},
                    "ShowSelectedItemsWhenRun": False,
                    "ShowWhenRun": True,
                    "UUID": str(uuid.uuid4()).upper(),
                    "UnlocalizedApplications": ["Automator"],
                    "Version": "2.0.3",
                },
                "isViewVisible": 1,
            }
        ],
        "workflowMetaData": {
            "serviceInputTypeIdentifier": "com.apple.Automator.fileSystemObject",
            "serviceOutputTypeIdentifier": "com.apple.Automator.nothing",
            "serviceProcessesInput": 0,
            "workflowTypeIdentifier": "com.apple.Automator.servicesMenu",
            "workflowTitle": title,
        },
    }


def _write_workflow(open_after: bool) -> None:
    bundle = workflow_path(open_after)
    contents = bundle / "Contents"
    shutil.rmtree(bundle, ignore_errors=True)
    contents.mkdir(parents=True, exist_ok=True)
    args = '--from-menu --open "$@"' if open_after else '--from-menu "$@"'
    title = i18n.t("menu.clean_open") if open_after else i18n.t("menu.clean")
    with open(contents / "document.wflow", "wb") as fh:
        plistlib.dump(_shell_workflow(paths.program_command(args), title), fh)
    info = {
        "NSServices": [
            {
                "NSMenuItem": {"default": title},
                "NSMessage": "runWorkflowAsService",
                "NSRequiredContext": {"NSApplicationIdentifier": "com.apple.finder"},
            }
        ]
    }
    with open(contents / "Info.plist", "wb") as fh:
        plistlib.dump(info, fh)


def menu_install(with_slicer: bool = False) -> None:
    _write_workflow(False)
    if with_slicer:
        _write_workflow(True)
    else:
        shutil.rmtree(workflow_path(True), ignore_errors=True)


def menu_uninstall() -> None:
    for open_after in (False, True):
        shutil.rmtree(workflow_path(open_after), ignore_errors=True)
