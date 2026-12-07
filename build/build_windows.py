"""Build orchestration script for packaging SKPlayer.exe, SKPlayer_Setup.exe, and portable ZIP."""

from __future__ import annotations

import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from build.version_info import write_version_info  # noqa: E402
from sk_player.version import APP_VERSION  # noqa: E402

NSIS_URL = "https://sourceforge.net/projects/nsis/files/NSIS%203/3.10/nsis-3.10.zip/download"


def find_makensis() -> Path | None:
    for candidate in (
        Path(r"C:\Program Files (x86)\NSIS\makensis.exe"),
        Path(r"C:\Program Files\NSIS\makensis.exe"),
        ROOT / "tools" / "nsis" / "nsis-3.10" / "makensis.exe",
    ):
        if candidate.exists():
            return candidate
    found = shutil.which("makensis")
    return Path(found) if found else None


def ensure_portable_nsis() -> Path:
    existing = find_makensis()
    if existing:
        return existing
    tools_dir = ROOT / "tools" / "nsis"
    tools_dir.mkdir(parents=True, exist_ok=True)
    zip_path = tools_dir / "nsis-3.10.zip"
    if not zip_path.exists():
        print("Downloading portable NSIS 3.10...")
        req = urllib.request.Request(NSIS_URL, headers={"User-Agent": "SKPlayer-Builder"})
        with urllib.request.urlopen(req, timeout=180) as resp:
            zip_path.write_bytes(resp.read())
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(tools_dir)
    makensis = find_makensis()
    if not makensis:
        raise FileNotFoundError("makensis.exe not found after extracting NSIS")
    return makensis


def run_build(skip_installer: bool = False) -> None:
    write_version_info(ROOT / "build" / "pyinstaller" / "version_info.txt")

    mpv_dll = ROOT / "third_party" / "mpv" / "libmpv-2.dll"
    if not mpv_dll.exists():
        subprocess.check_call([sys.executable, str(ROOT / "scripts" / "fetch_mpv.py")], cwd=str(ROOT))

    pyinstaller_exe = Path(sys.executable).parent / "pyinstaller.exe"
    cmd = [
        str(pyinstaller_exe if pyinstaller_exe.exists() else sys.executable),
    ]
    if not pyinstaller_exe.exists():
        cmd.extend(["-m", "PyInstaller"])
    cmd.extend([
        "--noconfirm",
        "--clean",
        "--workpath",
        str(ROOT / "build" / "pyinstaller" / "work"),
        "--distpath",
        str(ROOT / "dist"),
        str(ROOT / "build" / "pyinstaller" / "skplayer.spec"),
    ])
    subprocess.check_call(cmd, cwd=str(ROOT))

    dist_app = ROOT / "dist" / "SKPlayer"
    portable_zip = ROOT / "dist" / f"SKPlayer_Portable_{APP_VERSION}_win64.zip"
    with zipfile.ZipFile(portable_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in dist_app.rglob("*"):
            if file_path.is_file():
                zf.write(file_path, arcname=Path("SKPlayer") / file_path.relative_to(dist_app))
        zf.writestr("SKPlayer/portable.flag", "SK Player portable mode\n")
    print(f"Created portable archive: {portable_zip}")

    if not skip_installer:
        makensis = ensure_portable_nsis()
        subprocess.check_call([str(makensis), str(ROOT / "build" / "nsis" / "skplayer.nsi")], cwd=str(ROOT))
        print(f"Created Windows installer: {ROOT / 'SKPlayer_Setup.exe'}")


if __name__ == "__main__":
    run_build(skip_installer="--no-installer" in sys.argv)
