# skplayer_videoandaudio — SK Player

**SK Player** is a local-first, hardware-accelerated Windows 10/11 (64-bit) desktop media player built with Python 3.12+, PySide6, and `libmpv`, featuring a classic VLC-style desktop interface, official SK Player branding, 0%–400% volume scaling, 10-band equalizer, subtitle sync/styling, media library, and Windows file associations.

## Included Windows Installer

Download and run [`SKPlayer_Setup.exe`](SKPlayer_Setup.exe) directly on Windows 10/11 (64-bit) — no Python installation required.

## Quick Start (From Source)

1. Create a Python 3.12+ virtual environment and install dependencies:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Fetch `libmpv-2.dll` into `third_party/mpv/`:
   ```powershell
   python scripts/fetch_mpv.py
   ```
3. Run SK Player:
   ```powershell
   python main.py
   ```

## Running Automated Tests

```powershell
python -m pytest -v
```

## Building Windows Distributions

```powershell
python build/build_windows.py
```

## Documentation
- [Feature Checklist](docs/FEATURE_CHECKLIST.md)
- [Troubleshooting Guide](docs/TROUBLESHOOTING.md)
- [Third-Party Licenses](docs/THIRD_PARTY_LICENSES.md)
