# Void Retro Player

Linux-first retro-futuristic audio and video player built with Rust and GTK4.

## 0.2.1 — Interface fixes and media metadata

- Fixes Cairo path reuse that caused unwanted lines between circular controls.
- Adds a separate folder-import control; selected folders are scanned recursively for supported media.
- Reads common embedded audio tags (title, artist and album) and embedded album artwork with Lofty.
- Displays album art in the central player screen using contain-fit, preserving the complete image.
- Keeps the Debian package workflow on the testing branch.

## Stack

- Rust 2024, GTK4 and Cairo.
- Lofty for embedded audio metadata and artwork.
- GStreamer playback backend planned for a later milestone.
- SQLite library/history planned for a later milestone.
- No Python, Electron or Chromium runtime.

## Build

    sudo apt update
    sudo apt install build-essential pkg-config libgtk-4-dev
    cargo run

    cargo build --release

## Debian package

Pushes to testing trigger GitHub Actions. Download the `void-retro-player-deb` artifact from the workflow run:

    sudo apt install ./void-retro-player_0.2.1_amd64.deb

## Controls

- Plus: choose individual audio/video files.
- Folder icon beside plus: recursively import supported media from a folder.
- Left buttons: media library and visualizer preview.
- Bottom row: library, previous, play/pause, stop, next and visualizer.
- Top-right square: expanded layout.
- Top-right X: close.

Playback decoding is not active yet; GStreamer integration is a subsequent milestone. Metadata and embedded cover extraction are enabled for supported tagged files.
