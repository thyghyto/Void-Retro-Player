# Void Retro Player

Linux-first retro-futuristic audio and video player built with Rust and GTK4.

## 0.2.0 — Interface prototype

- Custom glossy blue circular player shell, without window decorations.
- Expand mode with a black background around the circular player.
- Add-media dialog for common audio and video file formats.
- Library and visualizer preview panels.
- Transport controls wired to interface state. Real decoding/playback is the next milestone.

Transparent circular corners depend on compositor support. Initial target: Linux Mint XFCE on X11; Wayland will be tested separately.

## Stack

- Rust 2024, GTK4 and Cairo.
- GStreamer playback backend planned for 0.3.0.
- SQLite library/history planned for 0.4.0.
- No Python, Electron or Chromium runtime.

## Build

    sudo apt update
    sudo apt install build-essential pkg-config libgtk-4-dev
    cargo run

    cargo build --release

## Debian package

Pushes to testing trigger GitHub Actions. Download the void-retro-player-deb artifact from the workflow run:

    sudo apt install ./void-retro-player_0.1.0_amd64.deb

## Controls

- Plus: choose audio/video files.
- Left buttons: media library and visualizer preview.
- Bottom row: library, previous, play/pause, stop, next and visualizer.
- Top-right square: expanded layout.
- Top-right X: close.

Playback is not active in this interface prototype; GStreamer integration follows in 0.3.0.
