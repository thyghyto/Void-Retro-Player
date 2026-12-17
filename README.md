# Void Retro Player

Linux-first retro-futuristic media player. The desktop interface is written in Python using native GTK4/PyGObject widgets and CSS. It does not use Cairo or a custom drawing canvas.

## 0.4.0 — Native Python/GTK interface

- Rebuilds the UI with real GTK widgets instead of a Cairo drawing surface.
- Uses the system GTK icon theme for controls and media types.
- Adds multi-file audio/video selection and recursive folder import.
- Skips inaccessible subfolders without cancelling the full import.
- Displays a selectable library, metadata and embedded album artwork.
- Adds a GTK startup smoke test to the Linux package workflow.

## Runtime dependencies (Linux Mint 22.x)

    sudo apt update
    sudo apt install python3-gi gir1.2-gtk-4.0 python3-mutagen

## Run from source

    python3 app/main.py

## Debian package

Pushes to `testing` trigger the Linux .deb workflow. Download the `void-retro-player-deb` artifact from GitHub Actions, then install:

    sudo apt install ./void-retro-player_0.4.0_all.deb

## Media import

- Plus button: select one or more audio/video files.
- Folder button: select a local folder; supported files are searched recursively.
- Supported: MP3, FLAC, WAV, OGG, OPUS, M4A, AAC, MP4, MKV, AVI, WebM and MOV.
- Audio tags: title, artist, album and embedded artwork when exposed by the file format.

## Playback

The controls and track selection are present, but actual playback is not connected yet. GStreamer integration is a separate milestone.
