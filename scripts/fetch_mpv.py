"""Download latest libmpv-2.dll Windows build into third_party/mpv/ for development/building."""

from __future__ import annotations

import subprocess
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "third_party" / "mpv"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    dll = OUT_DIR / "libmpv-2.dll"
    if dll.exists():
        print("libmpv-2.dll already present:", dll)
        return
    resp = requests.get(
        "https://api.github.com/repos/shinchiro/mpv-winbuild-cmake/releases/latest",
        timeout=20,
    )
    resp.raise_for_status()
    assets = resp.json().get("assets", [])
    url = next(
        a["browser_download_url"]
        for a in assets
        if "mpv-dev-x86_64-" in a["name"] and "-v3-" not in a["name"]
    )
    archive = OUT_DIR / "mpv-dev.7z"
    print("Downloading:", url)
    with requests.get(url, stream=True, timeout=120) as dl:
        dl.raise_for_status()
        with archive.open("wb") as f:
            for chunk in dl.iter_content(chunk_size=1024 * 256):
                f.write(chunk)
    subprocess.run(["tar.exe", "-xf", str(archive), "-C", str(OUT_DIR)], check=True)
    archive.unlink()
    print("Extracted libmpv-2.dll into", OUT_DIR)


if __name__ == "__main__":
    main()
