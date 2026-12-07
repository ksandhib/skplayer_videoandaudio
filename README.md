# SK Player (`skplayer_videoandaudio`)

> **Author:** Sandhib K  
> **Version:** `1.0.0`  
> **Platform:** Windows 10 / Windows 11 (64-bit)  
> **Repository:** https://github.com/ksandhib/skplayer_videoandaudio

**SK Player** is a local-first, hardware-accelerated Windows desktop video and audio player built with **Python 3.12+**, **PySide6 (Qt 6)**, **libmpv**, and **SQLite**. It pairs a familiar, distraction-free **Classic VLC-style interface** with custom **SK Player branding**, smooth **4K/8K hardware decoding**, full raw audio support, **0%–400% volume amplification**, a 10-band equalizer, subtitle sync/styling, persistent playlists, and one-click Windows installation.

---

## Table of Contents
1. [Key Features](#key-features)
2. [Supported Media Formats](#supported-media-formats)
3. [Interface & Layout](#interface--layout)
4. [Quick Install for Users (Windows Setup `.exe`)](#quick-install-for-users-windows-setup-exe)
5. [Default Keyboard Shortcuts & Mouse Controls](#default-keyboard-shortcuts--mouse-controls)
6. [Developer Setup (Run From Source)](#developer-setup-run-from-source)
7. [Automated Test Suite](#automated-test-suite)
8. [Building the Executable & Installer](#building-the-executable--installer)
9. [Project Structure](#project-structure)
10. [Troubleshooting & Documentation](#troubleshooting--documentation)
11. [Author & License Notes](#author--license-notes)

---

## Key Features

### Playback & Video Engine
- **Powered by `libmpv`:** Handles high-bitrate local 4K/8K media, variable frame rates, chapters, multi-track containers, and network stream URLs (`http://`, `https://`, etc.).
- **Hardware Acceleration:** Supports `auto-safe` (default), `auto`, `d3d11va`, `dxva2-copy`, and software decoding (`no`).
- **Real-Time Video Adjustments (`Ctrl+E`):** Brightness, contrast, saturation, gamma, hue, aspect ratio presets (`auto`, `original`, `16:9`, `4:3`, `21:9`, `1:1`), crop presets, rotation (`0°`, `90°`, `180°`, `270°`), horizontal/vertical mirror flip, and deinterlacing.
- **Precision Navigation:** Elapsed/total time scrubbing, short/long seek steps, frame-by-frame stepping, A-B loop points, playback speed (`0.25x` to `4.00x`), and instant PNG/JPG frame snapshots.

### Audio & 400% Volume Boost
- **0% to 400% Wedge Volume Meter:** Classic rising VLC-style triangle volume bar with color gradient and numeric readout (`0%–400%`) plus mute toggle via bar, mouse scroll wheel, menus, or hotkeys.
- **10-Band Audio Equalizer:** Adjustable frequency bands (`31`, `62`, `125`, `250`, `500`, `1K`, `2K`, `4K`, `8K`, `16K Hz`) with 9 built-in presets (`Flat`, `Rock`, `Pop`, `Classical`, `Jazz`, `Movie`, `Bass Boost`, `Vocal`, `Custom`).
- **Channel & Sync Control:** Switch stereo/mono/left/right channels, select Windows audio output devices dynamically, and adjust audio delay (`-30s` to `+30s`).

### Subtitles
- Embedded and external subtitle tracks (`.srt`, `.ass`, `.ssa`, `.vtt`, and more).
- Automatic matching subtitle detection in the media folder.
- Custom font family, size, colors, outline, vertical position, character encoding (`UTF-8`, `UTF-16`, `CP1252`, `ISO-8859-1`, `CP1251`, `CP1256`, `Shift_JIS`, `GBK`), and live delay sync.

### Playlists, History & Library
- **On-Demand Playlist View (`Ctrl+L`):** Switches cleanly inside the main center canvas (no permanent right-side panel taking up screen space). Supports multiple named SQLite playlists plus **M3U / M3U8** import and export.
- **Playback Memory:** Automatically remembers resume positions per file, playback speed, recent media history, bookmarks, and favorites in a WAL-mode SQLite database.
- **Media Library Scanner:** Watches local media folders (`watchdog`), indexes video/audio metadata (`ffprobe`/`mutagen`), detects duplicates, and generates cached thumbnails (`ffmpeg`).

### Windows Desktop Integration
- **Single-Instance IPC:** Opening media files from Windows Explorer sends them cleanly to the running SK Player window via `QLocalServer` / `QLocalSocket` (supports `--enqueue`).
- **Drag-and-Drop:** Drop individual video/audio files or entire folders onto the player canvas to load and play immediately.
- **HKCU File Associations:** Registers supported video and audio extensions via **Tools -> Preferences -> Windows & Diagnostics** or installer (`--register-assoc`).

---

## Supported Media Formats

| Category | Supported Extensions |
| :--- | :--- |
| **Video Containers** | `.mp4`, `.mkv`, `.avi`, `.mov`, `.wmv`, `.flv`, `.webm`, `.m4v`, `.mpeg`, `.mpg`, `.ts`, `.mts`, `.3gp`, `.vob` |
| **Raw Audio** | `.mp3`, `.wav`, `.flac`, `.aac`, `.m4a`, `.ogg`, `.opus`, `.wma` |
| **Playlists & Subtitles** | `.m3u`, `.m3u8`, `.srt`, `.ass`, `.ssa`, `.vtt` |

> **MP4 & Audio Support Note:** Because playback runs directly on `libmpv` / FFmpeg demuxers and decoders, SK Player plays H.264, H.265/HEVC, VP9, AV1, AAC, MP3, Opus, and FLAC inside `.mp4` containers as well as standalone raw audio files such as `.mp3`, `.flac`, and `.wav`.

---

## Interface & Layout

SK Player is designed around a classic VLC desktop experience branded with the official **SK Player** emblem:

- **Themes:** Defaults to **Classic VLC Light (`vlc_light`)**, with optional **Dark Obsidian (`obsidian`)** and **Midnight Slate (`midnight`)** themes selectable in Preferences.
- **Top Menu Bar (8 Menus):** `Media` · `Playback` · `Audio` · `Video` · `Subtitle` · `Tools` · `View` · `Help`
- **Center Area (`QStackedWidget`):**
  1. **Video Canvas:** Pure black background (`#000000`) displaying the centered transparent SK Player logo when idle or playing raw audio.
  2. **Playlist View (`Ctrl+L`):** Full-width queue manager on demand (no docked right-hand column).
  3. **Media Library (`View -> Media Library`):** Searchable local library browser.
- **Bottom Control Bar:** Full-width seek slider with timestamps, transport buttons (`Play/Pause`, `Previous`, `Stop`, `Next`), utility buttons (`Fullscreen`, `Effects`, `Playlist`, `Loop`, `Random`), and the `0%–400%` wedge volume control.
- **Extra Modes:** Floating **Fullscreen HUD** (auto-hides on inactivity), **Minimal Interface (`Ctrl+H`)**, and compact **Always-on-Top Mini Player (`Ctrl+Shift+M`)**.

---

## Quick Install for Users (Windows Setup `.exe`)

If you just want to install and use SK Player on Windows 10/11 (64-bit) — or share it with friends — **Python is not required**:

1. Download [`SKPlayer_Setup.exe`](SKPlayer_Setup.exe) directly from this repository.
2. Double-click `SKPlayer_Setup.exe` and complete the setup wizard (installs to `Program Files\SK Player`, creates Start Menu & Desktop shortcuts, and registers file associations).
3. Launch **SK Player** from your Desktop or Start Menu, or right-click any video/audio file -> **Open with -> SK Player**.
4. To share the app with a friend, simply send them `SKPlayer_Setup.exe` — it contains everything needed to install and run SK Player offline.

---

## Default Keyboard Shortcuts & Mouse Controls

### Keyboard Shortcuts

| Action | Default Shortcut |
| :--- | :--- |
| Play / Pause | `Space` |
| Stop | `S` (Menu) |
| Fullscreen / Exit Fullscreen | `F` / `Escape` (or `F11`) |
| Open File / Multiple Files | `Ctrl+O` / `Ctrl+Shift+O` |
| Open Folder | `Ctrl+F` |
| Open Network Stream | `Ctrl+N` / `Ctrl+L` |
| Toggle Playlist View | `Ctrl+L` |
| Effects & Filters (EQ, Video, Sync) | `Ctrl+E` |
| Media Information (Codecs / Resolution) | `Ctrl+I` |
| Messages / Diagnostic Logs | `Ctrl+M` |
| Preferences | `Ctrl+P` |
| Volume Up / Down | `Ctrl+Up` / `Ctrl+Down` |
| Mute / Unmute | `M` / `Ctrl+M` |
| Seek Backward / Forward | `Left` / `Right` |
| Next / Previous Item | `N` / `P` |
| Increase / Decrease / Reset Speed | `]` / `[` / `Backspace` |
| Next Frame / Previous Frame | `E` (or `.`) / `,` |
| Toggle Minimal Interface | `Ctrl+H` |
| Mini Player Bar | `Ctrl+Shift+M` |
| About SK Player | `Shift+F1` |

### Mouse Controls on Video Canvas
- **Left Double-Click:** Toggle Fullscreen
- **Mouse Wheel:** Increase / decrease volume (`0%–400%`)
- **Right-Click:** Context menu (Playback, Audio/Subtitle tracks, Effects, Preferences)
- **Drag & Drop:** Drop files or folders directly onto the window

---

## Developer Setup (Run From Source)

### Prerequisites
- Windows 10 / 11 (64-bit)
- **Python 3.12+**
- *(Optional)* `ffmpeg` / `ffprobe` on `PATH` for background media thumbnail generation and fast metadata probing

### Steps
1. Clone this repository:
   ```powershell
   git clone https://github.com/ksandhib/skplayer_videoandaudio.git
   cd skplayer_videoandaudio
   ```
2. Create and activate a virtual environment, then install dependencies:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Download `libmpv-2.dll` into `third_party/mpv/`:
   ```powershell
   python scripts/fetch_mpv.py
   ```
   *(Note: `third_party/mpv/libmpv-2.dll` is ~123 MB, which exceeds GitHub's 100 MB file size limit, so it is excluded via `.gitignore` and fetched automatically by this script.)*
4. Launch the application:
   ```powershell
   python main.py
   ```

---

## Automated Test Suite

Run the `pytest` suite (verifies SQLite history/bookmarks, settings & i18n translations, playlists & M3U import/export, media library scanning, keyboard/mouse handlers, Windows file association metadata, `libmpv` MP4 & raw MP3 playback, `0%–400%` volume scaling, UI layout smoke tests, and single-instance IPC):

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Building the Executable & Installer

To bundle the standalone folder (`dist/SKPlayer/SKPlayer.exe`), portable ZIP (`dist/SKPlayer_Portable_1.0.0_win64.zip`), and Windows installer (`SKPlayer_Setup.exe`):

```powershell
.\.venv\Scripts\python.exe build\build_windows.py
```

Pass `--no-installer` if you only want the PyInstaller build + portable ZIP without compiling the NSIS installer:

```powershell
.\.venv\Scripts\python.exe build\build_windows.py --no-installer
```

---

## Project Structure

```text
skplayer_videoandaudio/
├── main.py                         # Application entry point
├── SKPlayer_Setup.exe              # Ready-to-install Windows 64-bit NSIS setup installer
├── requirements.txt                # Python dependencies (PySide6, python-mpv, Pillow, etc.)
├── pyproject.toml                  # Pytest configuration
├── assets/
│   ├── branding/                   # Official transparent SK Player logo, mark, and app_icon.ico
│   └── i18n/                       # Translations (en, ta, lt, de, fr, es)
├── build/
│   ├── build_windows.py            # Automated PyInstaller + portable ZIP + NSIS build script
│   ├── version_info.py             # Windows PE version metadata generator
│   ├── pyinstaller/skplayer.spec   # PyInstaller bundle specification
│   └── nsis/skplayer.nsi           # NSIS Windows installer script
├── docs/
│   ├── FEATURE_CHECKLIST.md
│   ├── TROUBLESHOOTING.md
│   └── THIRD_PARTY_LICENSES.md
├── scripts/
│   └── fetch_mpv.py                # Downloads latest 64-bit libmpv-2.dll for local/build use
├── sk_player/
│   ├── version.py                  # App metadata and version constants
│   ├── app/                        # Bootstrapper, MainWindow, SingleInstanceManager (IPC)
│   ├── core/                       # Branding, SQLite DB, history, settings, i18n, logging, updater
│   ├── media/                      # libmpv engine, audio EQ/400% gain, video filters, subtitles, playlists, library
│   ├── input/                      # Configurable keyboard shortcuts & mouse handler
│   ├── platform/                   # Windows HKCU file association registration
│   └── ui/                         # Classic VLC Light/Dark themes, dialogs, views, widgets
└── tests/                          # Automated pytest unit & integration tests
```

---

## Troubleshooting & Documentation

- [Feature Checklist](docs/FEATURE_CHECKLIST.md)
- [Troubleshooting Guide](docs/TROUBLESHOOTING.md) (4K/HEVC hardware decoding tips, 400% audio boost, diagnostic logs)
- [Third-Party Licenses](docs/THIRD_PARTY_LICENSES.md)

---

## Author & License Notes

- **Author:** **Sandhib K**
- **Built With Open-Source Components:** PySide6 (LGPL v3 / GPL v3), libmpv (LGPL v2.1+ / GPL v2+), python-mpv, Pillow, and NSIS. See [Third-Party Licenses](docs/THIRD_PARTY_LICENSES.md) for component attribution.
