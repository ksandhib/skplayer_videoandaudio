"""Generates Windows PE version resource file for PyInstaller."""

from __future__ import annotations

from pathlib import Path

from sk_player.version import (
    APP_DESCRIPTION,
    APP_NAME,
    APP_ORG,
    APP_VERSION,
)

_PARTS = [int(p) for p in APP_VERSION.split(".") if p.isdigit()]
while len(_PARTS) < 4:
    _PARTS.append(0)
APP_VERSION_TUPLE = tuple(_PARTS[:4])

VERSION_INFO_TEMPLATE = """# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({maj}, {min}, {pat}, {bld}),
    prodvers=({maj}, {min}, {pat}, {bld}),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo(
      [
        StringTable(
          u'040904B0',
          [
            StringStruct(u'CompanyName', u'{publisher}'),
            StringStruct(u'FileDescription', u'{description}'),
            StringStruct(u'FileVersion', u'{version}'),
            StringStruct(u'InternalName', u'SKPlayer'),
            StringStruct(u'LegalCopyright', u'Copyright (C) 2026 {publisher}'),
            StringStruct(u'OriginalFilename', u'SKPlayer.exe'),
            StringStruct(u'ProductName', u'{app_name}'),
            StringStruct(u'ProductVersion', u'{version}')
          ]
        )
      ]
    ),
    VarFileInfo([VarStruct(u'Translation', [1033, 1200])])
  ]
)
"""


def write_version_info(target: Path) -> Path:
    maj, min_, pat, bld = APP_VERSION_TUPLE
    content = VERSION_INFO_TEMPLATE.format(
        maj=maj,
        min=min_,
        pat=pat,
        bld=bld,
        publisher=APP_ORG,
        description=APP_DESCRIPTION,
        version=APP_VERSION,
        app_name=APP_NAME,
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target
