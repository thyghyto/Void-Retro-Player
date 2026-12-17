# Void Retro Player

A lightweight, retro-futuristic audio and video player for Linux.

Built from the ground up with **Rust** and **GTK4**. The visual identity will be custom-designed: a compact oval/circular player inspired by glossy Y2K media hardware.

## Current status — 0.1.0 Foundation

- Initial Rust + GTK4 application.
- Linux-first development.
- Debian package (.deb) generated automatically by GitHub Actions.
- Custom interface, playback engine and media library are planned for later milestones.

## Technology

- Rust 2024
- GTK4 (gtk4-rs)
- GStreamer (planned playback backend)
- SQLite (planned local library and history)

No Python, Electron or Chromium runtime is used.

## Build on Linux Mint / Ubuntu

Install native GTK4 development packages:

    sudo apt update
    sudo apt install build-essential pkg-config libgtk-4-dev

Build and run:

    cargo run

Optimized build:

    cargo build --release

## Debian package

Every push to the testing branch triggers the Linux package workflow. Download the void-retro-player-deb artifact from the completed workflow run.

Install:

    sudo apt install ./void-retro-player_0.1.0_amd64.deb

The package uses the system GTK4 runtime (libgtk-4-1), rather than bundling GTK.

## Roadmap

- [x] 0.1.0 — Project foundation
- [ ] 0.2.0 — Custom retro interface
- [ ] 0.3.0 — GStreamer playback engine
- [ ] 0.4.0 — Library, playlists and history
- [ ] 0.5.0 — Visualizer and visual effects
- [ ] 0.6.0 — Performance and packaging optimization
- [ ] 1.0.0 — First stable release
