"""Erzeugt die Versionsangaben für die .exe (Dateieigenschaften unter Windows, für PyInstaller).

Aufruf:  python tools/make_version_info.py [Zieldatei]     (Standard: build/version_info.txt)
"""
import datetime
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from threemf_cleaner import APP_NAME, AUTHOR, LICENSE_NAME, __version__  # noqa: E402

TEMPLATE = """# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({v0}, {v1}, {v2}, {v3}),
    prodvers=({v0}, {v1}, {v2}, {v3}),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('040704B0', [
        StringStruct('CompanyName', '{author}'),
        StringStruct('FileDescription', '{name}'),
        StringStruct('FileVersion', '{ver}'),
        StringStruct('InternalName', '{name}'),
        StringStruct('LegalCopyright', 'Copyright (c) {year} {author}. {lic}-Lizenz.'),
        StringStruct('OriginalFilename', '{name}.exe'),
        StringStruct('ProductName', '{name}'),
        StringStruct('ProductVersion', '{ver}')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [1031, 1200])])
  ]
)
"""


def render(version: str = __version__, year: int = 0) -> str:
    nums = (list(map(int, re.findall(r"\d+", version))) + [0, 0, 0, 0])[:4]
    return TEMPLATE.format(
        v0=nums[0], v1=nums[1], v2=nums[2], v3=nums[3], ver=".".join(map(str, nums)),
        author=AUTHOR, name=APP_NAME, lic=LICENSE_NAME, year=year or datetime.date.today().year)


def main(argv=None) -> Path:
    argv = sys.argv[1:] if argv is None else argv
    target = Path(argv[0]) if argv else ROOT / "build" / "version_info.txt"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render(), encoding="utf-8")
    return target


if __name__ == "__main__":
    print(main())
