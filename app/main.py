#!/usr/bin/python3
"""Void Retro Player — Python GTK4 widgets and CSS; no Cairo canvas."""
from __future__ import annotations
import os
from pathlib import Path
from dataclasses import dataclass
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk
try:
    from mutagen import File as MutagenFile
except ImportError:
    MutagenFile = None

APP_ID = "org.iceveil.VoidRetroPlayer"
MEDIA_EXTENSIONS = {".mp3", ".flac", ".wav", ".ogg", ".opus", ".m4a", ".aac", ".mp4", ".mkv", ".avi", ".webm", ".mov"}
AUDIO_EXTENSIONS = {".mp3", ".flac", ".wav", ".ogg", ".opus", ".m4a", ".aac"}
CSS = """
window.retro-window { background: #071126; color: #e7f3ff; }
.main-frame { background: radial-gradient(ellipse at 50% 8%, #294f91, #102b5c 48%, #07142f); border: 3px solid #9ac9ff; border-radius: 42px; box-shadow: 0 0 24px #398cff, inset 0 0 22px #91caff55; padding: 18px; }
.brand { color: #f0f8ff; font-size: 23px; font-weight: 900; letter-spacing: 5px; }
.brand-subtitle { color: #a9d5ff; font-size: 9px; font-weight: 700; letter-spacing: 4px; }
.screen { background: linear-gradient(160deg, #07152c, #0b2344 65%, #061329); border: 2px solid #78baff; border-radius: 22px; padding: 15px; }
.screen-kicker { color: #75baff; font-size: 10px; font-weight: 800; letter-spacing: 2px; }
.track-title { color: #f2f8ff; font-size: 16px; font-weight: 800; }
.track-detail { color: #a7c9ed; font-size: 11px; }
.status { color: #78baff; font-size: 9px; letter-spacing: 1px; }
.control-button { min-width: 42px; min-height: 42px; padding: 8px; color: #08204a; background: linear-gradient(145deg, #f1faff, #83b9f5 55%, #3972bd); border: 1px solid #d9efff; border-radius: 999px; box-shadow: 0 3px 8px #020916aa, inset 0 1px 2px #ffffff; }
.control-button:hover { background: linear-gradient(145deg, #fff, #b8dcff 55%, #5795e5); }
.primary-control { min-width: 54px; min-height: 54px; padding: 10px; }
.section-button { color: #d8edff; background: #102d5b; border: 1px solid #6da9e9; border-radius: 14px; padding: 8px 12px; }
.section-button:checked { background: #397ac5; color: white; }
.track-row { background: #0c2141; border: 1px solid #244d7c; border-radius: 10px; padding: 8px; margin: 3px 0; }
.track-row:hover { background: #1b4779; }
.muted { color: #8fb7df; font-size: 10px; }
"""
@dataclass
class Track:
    path: Path
    title: str
    artist: str = "Artista desconhecido"
    album: str = "Álbum desconhecido"
    cover: Gdk.Texture | None = None

def tag_text(tags, key, fallback):
    value = tags.get(key) if tags is not None else None
    if isinstance(value, (list, tuple)): value = value[0] if value else fallback
    if isinstance(value, bytes): value = value.decode("utf-8", errors="replace")
    return str(value) if value else fallback

def read_track(path):
    track = Track(path=path, title=path.stem)
    if MutagenFile is None or path.suffix.lower() not in AUDIO_EXTENSIONS: return track
    try:
        media = MutagenFile(str(path))
        if media is None: return track
        tags = getattr(media, "tags", None)
        track.title = tag_text(tags, "title", track.title)
        track.artist = tag_text(tags, "artist", track.artist)
        track.album = tag_text(tags, "album", track.album)
        art = None
        getall = getattr(tags, "getall", None)
        if callable(getall):
            pics = getall("APIC")
            if pics: art = bytes(pics[0].data)
        pics = getattr(media, "pictures", None)
        if not art and pics: art = bytes(pics[0].data)
        covers = tags.get("covr") if tags is not None and hasattr(tags, "get") else None
        if not art and covers: art = bytes(covers[0])
        if art: track.cover = Gdk.Texture.new_from_bytes(GLib.Bytes.new(art))
    except (OSError, ValueError, TypeError, GLib.Error) as error:
        print(f"Falha ao ler metadados de {path}: {error}")
    return track

def collect_media(folder):
    found, inaccessible = [], 0
    def on_error(_error):
        nonlocal inaccessible
        inaccessible += 1
    for root, _dirs, files in os.walk(folder, onerror=on_error):
        for filename in files:
            path = Path(root) / filename
            if path.suffix.lower() in MEDIA_EXTENSIONS: found.append(path)
    found.sort(key=lambda p: str(p).casefold())
    return found, inaccessible

def icon_button(icon_name, tooltip, style="control-button"):
    button = Gtk.Button()
    image = Gtk.Image.new_from_icon_name(icon_name)
    image.set_pixel_size(18)
    button.set_child(image)
    button.set_tooltip_text(tooltip)
    button.add_css_class(style)
    return button

class VoidRetroPlayer(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.tracks = []
        self.current_index = 0
        self.window = self.cover = self.title = self.artist = self.album = self.status = None
        self.library_box = self.stack = self.library_toggle = self.visualizer_toggle = None

    def do_activate(self):
        if self.window:
            self.window.present()
            return
        self.window = Gtk.ApplicationWindow(application=self)
        self.window.set_title("Void Retro Player")
        self.window.set_default_size(760, 820)
        self.window.set_size_request(620, 680)
        self.window.add_css_class("retro-window")
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS.encode())
        display = Gdk.Display.get_default()
        if display: Gtk.StyleContext.add_provider_for_display(display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(18); root.set_margin_bottom(18); root.set_margin_start(18); root.set_margin_end(18)
        root.set_halign(Gtk.Align.CENTER); root.set_valign(Gtk.Align.CENTER)
        root.set_size_request(580, 650); root.add_css_class("main-frame")

        brand = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        brand.set_halign(Gtk.Align.CENTER)
        name = Gtk.Label(label="VOID"); name.add_css_class("brand")
        subtitle = Gtk.Label(label="RETRO PLAYER"); subtitle.add_css_class("brand-subtitle")
        brand.append(name); brand.append(subtitle); root.append(brand)

        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        toolbar.set_halign(Gtk.Align.CENTER)
        add = icon_button("list-add-symbolic", "Adicionar arquivos"); add.connect("clicked", self.open_files)
        folder = icon_button("folder-open-symbolic", "Importar uma pasta"); folder.connect("clicked", self.open_folder)
        toolbar.append(add); toolbar.append(folder); root.append(toolbar)

        screen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        screen.set_hexpand(True); screen.set_vexpand(True); screen.add_css_class("screen")
        self.stack = Gtk.Stack(); self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(160); self.stack.set_vexpand(True); screen.append(self.stack)

        now = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7); now.set_valign(Gtk.Align.CENTER)
        kicker = Gtk.Label(label="NOW PLAYING"); kicker.add_css_class("screen-kicker"); now.append(kicker)
        self.cover = Gtk.Picture(); self.cover.set_size_request(170, 170); self.cover.set_can_shrink(True)
        self.cover.set_content_fit(Gtk.ContentFit.CONTAIN); self.cover.set_halign(Gtk.Align.CENTER); now.append(self.cover)
        self.title = Gtk.Label(label="Nenhuma música selecionada"); self.title.set_ellipsize(3)
        self.title.add_css_class("track-title"); now.append(self.title)
        self.artist = Gtk.Label(label="Adicione músicas usando + ou a pasta")
        self.artist.add_css_class("track-detail"); now.append(self.artist)
        self.album = Gtk.Label(label=""); self.album.add_css_class("muted"); now.append(self.album)
        self.stack.add_named(now, "now")

        library = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        heading = Gtk.Label(label="MEDIA LIBRARY"); heading.add_css_class("screen-kicker"); library.append(heading)
        scroll = Gtk.ScrolledWindow(); scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); scroll.set_vexpand(True)
        self.library_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        scroll.set_child(self.library_box); library.append(scroll); self.stack.add_named(library, "library")

        visualizer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); visualizer.set_valign(Gtk.Align.CENTER)
        viz_icon = Gtk.Image.new_from_icon_name("audio-speakers-symbolic"); viz_icon.set_pixel_size(64); visualizer.append(viz_icon)
        viz_label = Gtk.Label(label="VISUALIZER"); viz_label.add_css_class("screen-kicker"); visualizer.append(viz_label)
        viz_note = Gtk.Label(label="O visualizador será conectado ao motor de áudio."); viz_note.add_css_class("muted"); visualizer.append(viz_note)
        self.stack.add_named(visualizer, "visualizer"); root.append(screen)

        self.status = Gtk.Label(label="ADD MEDIA WITH + OR FOLDER"); self.status.add_css_class("status")
        self.status.set_ellipsize(3); root.append(self.status)
        sections = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8); sections.set_halign(Gtk.Align.CENTER)
        self.library_toggle = Gtk.ToggleButton(label="Biblioteca"); self.library_toggle.add_css_class("section-button")
        self.library_toggle.connect("toggled", self.on_library_toggled)
        self.visualizer_toggle = Gtk.ToggleButton(label="Visualizador"); self.visualizer_toggle.add_css_class("section-button")
        self.visualizer_toggle.connect("toggled", self.on_visualizer_toggled)
        sections.append(self.library_toggle); sections.append(self.visualizer_toggle); root.append(sections)

        controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12); controls.set_halign(Gtk.Align.CENTER)
        previous = icon_button("media-skip-backward-symbolic", "Faixa anterior")
        previous.connect("clicked", lambda _b: self.select_track(self.current_index - 1))
        play = icon_button("media-playback-start-symbolic", "Motor de reprodução ainda não conectado", "control-button primary-control")
        play.connect("clicked", self.on_play_clicked)
        stop = icon_button("media-playback-stop-symbolic", "Parar"); stop.connect("clicked", self.on_stop_clicked)
        nxt = icon_button("media-skip-forward-symbolic", "Próxima faixa")
        nxt.connect("clicked", lambda _b: self.select_track(self.current_index + 1))
        for button in (previous, play, stop, nxt): controls.append(button)
        root.append(controls)
        footer = Gtk.Label(label="ICEVEIL STUDIOS  •  LINUX EDITION"); footer.add_css_class("muted"); root.append(footer)
        self.window.set_child(root)
        self.refresh_library(); self.refresh_track(); self.window.present()

    def set_status(self, message):
        if self.status: self.status.set_text(message)

    def open_files(self, _button=None):
        dialog = Gtk.FileChooserNative.new("Adicionar músicas e vídeos", self.window, Gtk.FileChooserAction.OPEN, "Adicionar", "Cancelar")
        dialog.set_select_multiple(True)
        media_filter = Gtk.FileFilter(); media_filter.set_name("Áudio e vídeo")
        for ext in sorted(MEDIA_EXTENSIONS): media_filter.add_pattern("*" + ext)
        dialog.add_filter(media_filter); dialog.connect("response", self.on_files_response); dialog.show()

    def on_files_response(self, dialog, response):
        if response == Gtk.ResponseType.ACCEPT:
            paths = []
            files = dialog.get_files()
            for i in range(files.get_n_items()):
                path = files.get_item(i).get_path()
                if path and Path(path).suffix.lower() in MEDIA_EXTENSIONS: paths.append(Path(path))
            self.add_paths(paths)
        dialog.destroy()

    def open_folder(self, _button=None):
        dialog = Gtk.FileChooserNative.new("Escolher pasta da biblioteca", self.window, Gtk.FileChooserAction.SELECT_FOLDER, "Importar pasta", "Cancelar")
        dialog.connect("response", self.on_folder_response); dialog.show()

    def on_folder_response(self, dialog, response):
        if response == Gtk.ResponseType.ACCEPT:
            selected = dialog.get_file()
            folder = selected.get_path() if selected else None
            if folder:
                paths, inaccessible = collect_media(Path(folder))
                self.add_paths(paths)
                if inaccessible: self.set_status(f"{len(paths)} arquivo(s) importado(s); {inaccessible} pasta(s) sem permissão.")
        dialog.destroy()

    def add_paths(self, paths):
        known = {t.path.resolve() for t in self.tracks}; added = 0
        for path in paths:
            try: resolved = path.resolve()
            except OSError: continue
            if resolved in known: continue
            self.tracks.append(read_track(resolved)); known.add(resolved); added += 1
        self.tracks.sort(key=lambda t: (t.artist.casefold(), t.title.casefold()))
        if added:
            self.current_index = 0; self.refresh_library(); self.refresh_track()
            self.set_status(f"{added} ARQUIVO(S) ADICIONADO(S) À BIBLIOTECA")
        elif paths: self.set_status("OS ARQUIVOS SELECIONADOS JÁ ESTÃO NA BIBLIOTECA")
        else: self.set_status("NENHUM ARQUIVO COMPATÍVEL ENCONTRADO")

    def refresh_library(self):
        if not self.library_box: return
        child = self.library_box.get_first_child()
        while child:
            nxt = child.get_next_sibling(); self.library_box.remove(child); child = nxt
        if not self.tracks:
            empty = Gtk.Label(label="Sua biblioteca está vazia.\nUse + ou escolha uma pasta.")
            empty.add_css_class("muted"); self.library_box.append(empty); return
        for index, track in enumerate(self.tracks):
            row = Gtk.Button(); row.add_css_class("track-row")
            content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            kind = "video-x-generic-symbolic" if track.path.suffix.lower() not in AUDIO_EXTENSIONS else "audio-x-generic-symbolic"
            icon = Gtk.Image.new_from_icon_name(kind); icon.set_pixel_size(20)
            details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            title = Gtk.Label(label=track.title, xalign=0); title.set_ellipsize(3); title.add_css_class("track-title")
            artist = Gtk.Label(label=f"{track.artist}  •  {track.album}", xalign=0)
            artist.set_ellipsize(3); artist.add_css_class("muted")
            details.append(title); details.append(artist); content.append(icon); content.append(details)
            row.set_child(content); row.connect("clicked", self.on_track_row_clicked, index); self.library_box.append(row)

    def on_track_row_clicked(self, _button, index):
        self.select_track(index)
        if self.library_toggle: self.library_toggle.set_active(False)

    def refresh_track(self):
        if not self.tracks:
            if self.cover: self.cover.set_paintable(None)
            if self.title: self.title.set_text("Nenhuma música selecionada")
            if self.artist: self.artist.set_text("Adicione músicas usando + ou a pasta")
            if self.album: self.album.set_text("")
            return
        track = self.tracks[self.current_index]
        self.cover.set_paintable(track.cover); self.title.set_text(track.title)
        self.artist.set_text(track.artist); self.album.set_text(track.album)

    def select_track(self, index):
        if not self.tracks: self.set_status("ADICIONE MÚSICAS À BIBLIOTECA PRIMEIRO"); return
        self.current_index = max(0, min(index, len(self.tracks) - 1))
        self.refresh_track(); self.set_status("SELECIONADA: " + self.tracks[self.current_index].title)

    def on_library_toggled(self, button):
        if button.get_active():
            if self.visualizer_toggle: self.visualizer_toggle.set_active(False)
            self.stack.set_visible_child_name("library")
        else: self.stack.set_visible_child_name("now")

    def on_visualizer_toggled(self, button):
        if button.get_active():
            if self.library_toggle: self.library_toggle.set_active(False)
            self.stack.set_visible_child_name("visualizer")
        else: self.stack.set_visible_child_name("now")

    def on_play_clicked(self, _button): self.set_status("O MOTOR DE REPRODUÇÃO AINDA NÃO FOI CONECTADO")
    def on_stop_clicked(self, _button): self.set_status("REPRODUÇÃO NÃO INICIADA")

def main():
    return VoidRetroPlayer().run(None)

if __name__ == "__main__":
    raise SystemExit(main())
