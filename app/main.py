#!/usr/bin/python3
"""Void Retro Player — GTK4 interface prototype.

The UI is Python/PyGObject. Media metadata is read with Mutagen.
Playback-engine integration is kept separate for a later milestone.
"""
from __future__ import annotations

import os
from pathlib import Path
from dataclasses import dataclass

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk

try:
    from mutagen import File as MutagenFile
except ImportError:
    MutagenFile = None

APP_ID = "org.iceveil.VoidRetroPlayer"
WINDOW_SIZE = 540
MEDIA_EXTENSIONS = {
    ".mp3", ".flac", ".wav", ".ogg", ".opus", ".m4a", ".aac",
    ".mp4", ".mkv", ".avi", ".webm", ".mov",
}
AUDIO_EXTENSIONS = {".mp3", ".flac", ".wav", ".ogg", ".opus", ".m4a", ".aac"}


@dataclass
class Track:
    path: Path
    title: str
    artist: str = "Unknown artist"
    album: str = "Unknown album"
    cover: Gdk.Texture | None = None


class PlayerState:
    def __init__(self) -> None:
        self.tracks: list[Track] = []
        self.current = 0
        self.expanded = False
        self.library_visible = False
        self.visualizer_visible = False
        self.playing = False
        self.status = "ADD MEDIA WITH + OR FOLDER"


def first_text(tags, key: str, fallback: str) -> str:
    if tags is None:
        return fallback
    value = tags.get(key)
    if value is None:
        return fallback
    if isinstance(value, (list, tuple)):
        value = value[0] if value else fallback
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    return str(value) if value else fallback


def embedded_artwork(media) -> bytes | None:
    tags = getattr(media, "tags", None)
    if tags is None:
        return None

    # ID3 (MP3)
    getall = getattr(tags, "getall", None)
    if callable(getall):
        pictures = getall("APIC")
        if pictures:
            return bytes(pictures[0].data)

    # FLAC and Ogg FLAC
    pictures = getattr(media, "pictures", None)
    if pictures:
        return bytes(pictures[0].data)

    # MP4/M4A
    covers = tags.get("covr") if hasattr(tags, "get") else None
    if covers:
        return bytes(covers[0])

    # Some Mutagen containers expose a generic front-cover key.
    for key in ("metadata_block_picture", "coverart"):
        value = tags.get(key) if hasattr(tags, "get") else None
        if value:
            candidate = value[0] if isinstance(value, (list, tuple)) else value
            if isinstance(candidate, bytes):
                return candidate
    return None


def read_track(path: Path) -> Track:
    track = Track(path=path, title=path.stem)
    if MutagenFile is None or path.suffix.lower() not in AUDIO_EXTENSIONS:
        return track

    try:
        media = MutagenFile(str(path))
        if media is None:
            return track
        tags = getattr(media, "tags", None)
        track.title = first_text(tags, "title", track.title)
        track.artist = first_text(tags, "artist", track.artist)
        track.album = first_text(tags, "album", track.album)
        artwork = embedded_artwork(media)
        if artwork:
            texture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(artwork))
            track.cover = texture
    except (OSError, ValueError, TypeError, GLib.Error) as error:
        print(f"Metadata read failed for {path}: {error}")
    return track


def collect_media(folder: Path) -> tuple[list[Path], int]:
    found: list[Path] = []
    unreadable = 0
    # os.walk handles inaccessible subfolders without aborting the whole import.
    def on_error(_error: OSError) -> None:
        nonlocal unreadable
        unreadable += 1

    for root, _dirs, files in os.walk(folder, onerror=on_error):
        for filename in files:
            path = Path(root) / filename
            if path.suffix.lower() in MEDIA_EXTENSIONS and path.is_file():
                found.append(path)
    found.sort(key=lambda item: str(item).casefold())
    return found, unreadable


class VoidRetroPlayer(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id=APP_ID)
        self.state = PlayerState()
        self.window: Gtk.ApplicationWindow | None = None
        self.area: Gtk.DrawingArea | None = None
        self.cover: Gtk.Picture | None = None

    def do_activate(self) -> None:
        if self.window:
            self.window.present()
            return

        self.window = Gtk.ApplicationWindow(application=self)
        self.window.set_title("Void Retro Player")
        self.window.set_default_size(WINDOW_SIZE, WINDOW_SIZE)
        self.window.set_decorated(False)
        self.window.set_resizable(False)
        self.window.add_css_class("retro-window")

        overlay = Gtk.Overlay()
        self.area = Gtk.DrawingArea()
        self.area.set_content_width(WINDOW_SIZE)
        self.area.set_content_height(WINDOW_SIZE)
        self.area.set_hexpand(True)
        self.area.set_vexpand(True)
        self.area.set_draw_func(self.draw_interface)
        overlay.set_child(self.area)

        # Real GTK image widget: complete cover art, never cropped.
        fixed = Gtk.Fixed()
        fixed.set_size_request(WINDOW_SIZE, WINDOW_SIZE)
        fixed.set_halign(Gtk.Align.CENTER)
        fixed.set_valign(Gtk.Align.CENTER)
        self.cover = Gtk.Picture()
        self.cover.set_size_request(112, 112)
        self.cover.set_can_shrink(True)
        self.cover.set_content_fit(Gtk.ContentFit.CONTAIN)
        self.cover.set_halign(Gtk.Align.CENTER)
        self.cover.set_valign(Gtk.Align.CENTER)
        self.cover.set_visible(False)
        fixed.put(self.cover, 214, 160)
        overlay.add_overlay(fixed)
        overlay.set_overlay_pass_through(fixed, True)

        self.window.set_child(overlay)
        self.install_css()

        click = Gtk.GestureClick()
        click.connect("pressed", self.on_canvas_pressed)
        self.area.add_controller(click)
        self.window.present()

    def install_css(self) -> None:
        css = Gtk.CssProvider()
        css.load_from_data(b"""
            window.retro-window { background: transparent; }
            drawingarea { background: transparent; }
        """)
        display = Gdk.Display.get_default()
        if display:
            Gtk.StyleContext.add_provider_for_display(
                display, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

    @staticmethod
    def hit(x: float, y: float, tx: float, ty: float, radius: float) -> bool:
        return (x - tx) ** 2 + (y - ty) ** 2 <= radius ** 2

    def on_canvas_pressed(self, _gesture, _presses, x: float, y: float) -> None:
        if not self.area or not self.window:
            return
        px = x - self.area.get_width() / 2
        py = y - self.area.get_height() / 2

        if self.hit(px, py, 180, -205, 21):
            self.quit()
        elif self.hit(px, py, 210, -205, 21):
            self.state.expanded = not self.state.expanded
            self.window.set_resizable(self.state.expanded)
            self.window.set_default_size(
                (900, 650) if self.state.expanded else (WINDOW_SIZE, WINDOW_SIZE)
            )
            self.area.queue_draw()
        elif self.hit(px, py, 170, -120, 24):
            self.open_files()
        elif self.hit(px, py, 120, -120, 24):
            self.open_folder()
        elif self.hit(px, py, -205, -35, 25) or self.hit(px, py, -120, 185, 24):
            self.state.library_visible = not self.state.library_visible
            self.state.visualizer_visible = False
            self.refresh_cover()
            self.area.queue_draw()
        elif self.hit(px, py, -205, 25, 25) or self.hit(px, py, 120, 185, 24):
            self.state.visualizer_visible = not self.state.visualizer_visible
            self.state.library_visible = False
            self.refresh_cover()
            self.area.queue_draw()
        elif self.hit(px, py, -65, 185, 23):
            self.select_track(max(0, self.state.current - 1))
        elif self.hit(px, py, -20, 185, 23):
            self.state.playing = not self.state.playing
            self.state.status = "PLAYBACK ENGINE IS NEXT" if self.state.playing else "PAUSED"
            self.area.queue_draw()
        elif self.hit(px, py, 25, 185, 23):
            self.state.playing = False
            self.state.status = "STOPPED"
            self.area.queue_draw()
        elif self.hit(px, py, 70, 185, 23):
            self.select_track(min(len(self.state.tracks) - 1, self.state.current + 1))

    def open_files(self) -> None:
        dialog = Gtk.FileDialog.new()
        dialog.set_title("Add music and videos")
        dialog.open_multiple(self.window, None, self.on_files_selected)

    def on_files_selected(self, dialog, result) -> None:
        try:
            files = dialog.open_multiple_finish(result)
        except GLib.Error as error:
            if error.matches(Gio.io_error_quark(), Gio.IOErrorEnum.CANCELLED):
                return
            self.set_status(f"Could not open files: {error.message}")
            return

        paths = []
        for index in range(files.get_n_items()):
            file = files.get_item(index)
            path = file.get_path()
            if path and Path(path).suffix.lower() in MEDIA_EXTENSIONS:
                paths.append(Path(path))
        self.add_paths(paths)

    def open_folder(self) -> None:
        dialog = Gtk.FileDialog.new()
        dialog.set_title("Choose a music or video folder")
        dialog.select_folder(self.window, None, self.on_folder_selected)

    def on_folder_selected(self, dialog, result) -> None:
        try:
            folder = dialog.select_folder_finish(result)
        except GLib.Error as error:
            # A user cancellation is normal; do not report it as an import failure.
            if error.matches(Gio.io_error_quark(), Gio.IOErrorEnum.CANCELLED):
                return
            self.set_status(f"Could not select folder: {error.message}")
            return

        folder_path = folder.get_path()
        if not folder_path:
            self.set_status("This folder is not available as a local path.")
            return

        paths, unreadable = collect_media(Path(folder_path))
        if not paths:
            message = "No supported media files found."
            if unreadable:
                message += f" {unreadable} folder(s) could not be read."
            self.set_status(message)
            return
        self.add_paths(paths)
        if unreadable:
            self.set_status(
                f"Imported {len(paths)} file(s); {unreadable} folder(s) were inaccessible."
            )

    def add_paths(self, paths: list[Path]) -> None:
        known = {track.path for track in self.state.tracks}
        added = 0
        for path in paths:
            if path in known:
                continue
            self.state.tracks.append(read_track(path))
            known.add(path)
            added += 1

        if self.state.tracks and added and len(self.state.tracks) == added:
            self.state.current = 0
        if added:
            self.state.status = f"{added} MEDIA FILE(S) IMPORTED"
            self.refresh_cover()
        elif paths:
            self.state.status = "THE SELECTED FILES ARE ALREADY IN THE LIBRARY"
        else:
            self.state.status = "NO SUPPORTED MEDIA FILES FOUND"
        if self.area:
            self.area.queue_draw()

    def select_track(self, index: int) -> None:
        if not self.state.tracks:
            self.set_status("ADD MEDIA WITH + OR FOLDER")
            return
        self.state.current = max(0, min(index, len(self.state.tracks) - 1))
        track = self.state.tracks[self.state.current]
        self.state.status = f"{track.title} — {track.artist}"
        self.refresh_cover()
        if self.area:
            self.area.queue_draw()

    def set_status(self, message: str) -> None:
        self.state.status = message
        if self.area:
            self.area.queue_draw()

    def refresh_cover(self) -> None:
        if not self.cover:
            return
        track = self.state.tracks[self.state.current] if self.state.tracks else None
        if track and track.cover and not (
            self.state.library_visible or self.state.visualizer_visible
        ):
            self.cover.set_paintable(track.cover)
            self.cover.set_visible(True)
        else:
            self.cover.set_paintable(None)
            self.cover.set_visible(False)

    def draw_interface(self, _area, cr, width: int, height: int) -> None:
        state = self.state
        cx, cy = width / 2, height / 2
        if state.expanded:
            cr.set_source_rgb(0.008, 0.012, 0.035)
            cr.paint()

        cr.save()
        cr.translate(cx, cy)

        # Main circular shell.
        cr.new_path()
        shell = cr.pattern_create_linear(-220, -240, 220, 240) if hasattr(cr, "pattern_create_linear") else None
        gradient = __import__("cairo").LinearGradient(-220, -240, 220, 240)
        gradient.add_color_stop_rgb(0.0, 0.92, 0.96, 1.0)
        gradient.add_color_stop_rgb(0.22, 0.43, 0.60, 0.98)
        gradient.add_color_stop_rgb(0.62, 0.10, 0.22, 0.70)
        gradient.add_color_stop_rgb(1.0, 0.025, 0.05, 0.24)
        cr.arc(0, 0, 250, 0, 6.28318)
        cr.set_source(gradient)
        cr.fill()

        cr.new_path()
        cr.arc(0, 0, 240, 3.25, 5.95)
        cr.set_line_width(4)
        cr.set_source_rgba(0.88, 0.95, 1.0, 0.8)
        cr.stroke()

        cr.new_path()
        inner = __import__("cairo").LinearGradient(0, -225, 0, 225)
        inner.add_color_stop_rgb(0.0, 0.32, 0.48, 0.91)
        inner.add_color_stop_rgb(0.65, 0.10, 0.20, 0.61)
        inner.add_color_stop_rgb(1.0, 0.025, 0.05, 0.24)
        cr.arc(0, 0, 224, 0, 6.28318)
        cr.set_source(inner)
        cr.fill()

        self.label(cr, "VOID", -25, -190, 19, (0.98, 0.99, 1.0))
        self.label(cr, "RETRO PLAYER", -50, -169, 9, (0.78, 0.88, 1.0))

        cr.new_path()
        self.rounded(cr, -188, -145, 376, 270, 22)
        screen = __import__("cairo").LinearGradient(0, -145, 0, 125)
        screen.add_color_stop_rgb(0.0, 0.015, 0.04, 0.13)
        screen.add_color_stop_rgb(1.0, 0.035, 0.11, 0.22)
        cr.set_source(screen)
        cr.fill_preserve()
        cr.set_line_width(3)
        cr.set_source_rgba(0.62, 0.80, 1.0, 0.9)
        cr.stroke()

        if state.visualizer_visible:
            for index in range(34):
                bar_x = -158 + index * 9.5
                bar_h = 18 + ((index * 17 + 23) % 75)
                cr.new_path()
                cr.rectangle(bar_x, 75 - bar_h, 5, bar_h)
                cr.set_source_rgba(0.45, 0.78, 1.0, 0.85)
                cr.fill()
            self.label(cr, "VISUALIZER", -43, -105, 13, (0.78, 0.91, 1.0))
        elif state.library_visible:
            self.label(cr, "MEDIA LIBRARY", -63, -105, 14, (0.82, 0.92, 1.0))
            if not state.tracks:
                self.label(cr, "YOUR COLLECTION IS EMPTY", -75, -68, 9, (0.55, 0.72, 0.9))
            else:
                for index, track in enumerate(state.tracks[:7]):
                    self.label(cr, track.title[:30], -158, -72 + index * 23, 10, (0.84, 0.91, 1.0))
        else:
            self.label(cr, "NOW PLAYING", -48, -91, 11, (0.60, 0.78, 1.0))
            if state.tracks:
                track = state.tracks[state.current]
                self.label(cr, track.title[:34], -145, 93, 10, (0.95, 0.98, 1.0))
                self.label(cr, track.artist[:34], -145, 108, 8, (0.72, 0.84, 1.0))
                self.label(cr, track.album[:34], -145, 121, 7, (0.55, 0.72, 0.95))
            else:
                self.label(cr, "NO MEDIA SELECTED", -65, 8, 10, (0.75, 0.85, 1.0))
                self.label(cr, "ADD MUSIC WITH + OR FOLDER", -78, 93, 8, (0.57, 0.75, 0.95))
                self.label(cr, "♪", -12, 45, 42, (0.72, 0.87, 1.0))
            self.label(cr, state.status[:46], -145, 137, 7, (0.57, 0.75, 0.95))

        self.button(cr, -205, -35, "▤", state.library_visible)
        self.button(cr, -205, 25, "▥", state.visualizer_visible)
        self.button(cr, 170, -120, "+", False)
        self.button(cr, 120, -120, "▱", False)
        self.button(cr, -120, 185, "▣", False)
        self.button(cr, -65, 185, "◂", False)
        self.button(cr, -20, 185, "Ⅱ" if state.playing else "▶", state.playing)
        self.button(cr, 25, 185, "■", False)
        self.button(cr, 70, 185, "▸", False)
        self.button(cr, 120, 185, "✳", state.visualizer_visible)
        self.button(cr, 210, -205, "↙" if state.expanded else "□", False)
        self.button(cr, 180, -205, "×", False)
        cr.restore()

    @staticmethod
    def rounded(cr, x, y, width, height, radius) -> None:
        cr.new_path()
        cr.arc(x + width - radius, y + radius, radius, -1.5708, 0)
        cr.arc(x + width - radius, y + height - radius, radius, 0, 1.5708)
        cr.arc(x + radius, y + height - radius, radius, 1.5708, 3.14159)
        cr.arc(x + radius, y + radius, radius, 3.14159, 4.71239)
        cr.close_path()

    @classmethod
    def button(cls, cr, x, y, text, active=False) -> None:
        cr.new_path()
        gradient = __import__("cairo").LinearGradient(x - 15, y - 18, x + 15, y + 18)
        if active:
            gradient.add_color_stop_rgb(0, 0.98, 0.99, 1.0)
            gradient.add_color_stop_rgb(1, 0.28, 0.55, 1.0)
        else:
            gradient.add_color_stop_rgb(0, 0.95, 0.98, 1.0)
            gradient.add_color_stop_rgb(0.55, 0.54, 0.70, 1.0)
            gradient.add_color_stop_rgb(1, 0.16, 0.30, 0.72)
        cr.arc(x, y, 19, 0, 6.28318)
        cr.set_source(gradient)
        cr.fill_preserve()
        cr.set_line_width(1.5)
        cr.set_source_rgba(0.92, 0.97, 1.0, 0.9)
        cr.stroke()
        cls.label(cr, text, x - 7, y + 5, 14, (0.04, 0.12, 0.35))

    @staticmethod
    def label(cr, text, x, y, size, color) -> None:
        cr.select_font_face("Sans", 0, 1)
        cr.set_font_size(size)
        cr.set_source_rgb(*color)
        cr.move_to(x, y)
        cr.show_text(text)


def main() -> int:
    app = VoidRetroPlayer()
    return app.run(None)


if __name__ == "__main__":
    raise SystemExit(main())
