# SK Player Feature Checklist

- [x] Universal 4K / 8K hardware-accelerated playback via `libmpv` (`auto-safe` D3D11VA/DXVA2)
- [x] Classic VLC Light default UI (`vlc_light`), native title bar, 8-menu `QMenuBar`, bottom `ControlBar`
- [x] Official transparent SK Player logo (`SKLogoWidget`) centered on black canvas & embedded as multi-size `.ico`
- [x] 0% to 400% VLC-style wedge volume meter (`VlcVolumeWidget`), slider + mouse wheel + hotkeys
- [x] No right-side playlist column (`PlaylistPanel` opens on demand inside center `QStackedWidget`)
- [x] Full MP4 / MKV / WebM / AVI / MOV / FLAC / MP3 / OGG / WAV / stream playback
- [x] 10-band Audio Equalizer, presets, loudness normalization, audio delay sync (`Ctrl+E`)
- [x] Video brightness / contrast / saturation / gamma / hue, aspect ratio, crop, rotate, flip, snapshot
- [x] Subtitles (SRT/ASS/VTT/PGS), external load, encoding selector, font scaling, delay sync
- [x] SQLite-backed playlists (M3U/M3U8 import & export), playback history, bookmarks, favorites
- [x] Single-instance IPC (`QLocalServer`), customizable shortcuts, Windows file associations
- [x] Standalone `SKPlayer.exe`, Portable ZIP, and `SKPlayer_Setup.exe` Windows Installer
