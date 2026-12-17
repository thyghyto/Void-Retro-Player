# Void Retro Player

A Linux-first retro-futuristic media player. The desktop interface is now written in Python with GTK4/PyGObject and Cairo. Rust is reserved for a possible future native media-engine component.

## 0.3.0 — Python interface migration

- Replaces the experimental Rust/GTK interface with a Python/GTK4 interface.
- Uses GTK4's asynchronous FileDialog API for selecting multiple files and folders.
- Recursively imports supported media from local folders; permission errors in individual subfolders do not cancel the whole import.
- Reads common audio tags and embedded artwork using Mutagen.
- Displays embedded artwork in a GTK Picture using ContentFit.CONTAIN (no cropping).
- Keeps the circular, borderless blue player design and the expanded black-background mode.
- Builds a Debian package using system Python/GTK dependencies.

## Runtime dependencies (Linux Mint 22.x)

    sudo apt update
    sudo apt install python3-gi python3-cairo gir1.2-gtk-4.0 python3-mutagen

## Run from source

    python3 app/main.py

## Debian package

Pushes to `testing` trigger the Linux .deb workflow. Download the `void-retro-player-deb` artifact from GitHub Actions, then install:

    sudo apt install ./void-retro-player_0.3.0_all.deb

## Media import

- Plus button: select one or more audio/video files.
- Folder button beside plus: select a local folder; supported media files are searched recursively.
- Supported extensions: MP3, FLAC, WAV, OGG, OPUS, M4A, AAC, MP4, MKV, AVI, WebM and MOV.
- Audio metadata: title, artist, album and embedded album art where the file format exposes them.

## Icons

Place custom SVG icons in `assets/icons/`. The current interface uses text glyphs as temporary controls; the icon assets can be connected to the GTK widgets in the next visual pass.

## Roadmap

- Connect the playback controls to a GStreamer playback backend.
- Improve the library and playlist views.
- Add video presentation inside the player window.
- Perform a full optimization pass after the UI and media features are stable.

Playback is not yet connected in this interface migration. Folder import, metadata extraction and cover display are implemented in the UI.
