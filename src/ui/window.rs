use gtk4::cairo::{Context, LinearGradient};
use gtk4::gio;
use gtk4::prelude::*;
use gtk4::{
    Application, ApplicationWindow, DrawingArea, FileChooserAction, FileChooserNative,
    FileFilter, GestureClick, Overlay, Picture, ResponseType,
};
use lofty::prelude::*;
use std::{
    cell::RefCell,
    fs,
    path::{Path, PathBuf},
    rc::Rc,
};

#[derive(Clone, Default)]
struct Track {
    path: PathBuf,
    title: String,
    artist: String,
    album: String,
    cover: Option<gtk4::gdk::Texture>,
}

#[derive(Default)]
struct State {
    expanded: bool,
    playing: bool,
    visualizer: bool,
    library: bool,
    tracks: Vec<Track>,
    current: usize,
    status: String,
}

pub fn build(app: &Application) {
    let state = Rc::new(RefCell::new(State {
        status: "ADD MEDIA WITH + OR FOLDER".into(),
        ..Default::default()
    }));

    let area = DrawingArea::builder()
        .content_width(540)
        .content_height(540)
        .hexpand(true)
        .vexpand(true)
        .build();
    let overlay = Overlay::new();
    overlay.set_child(Some(&area));

    // Album artwork is a real GTK image widget layered over the Cairo shell.
    // ContentFit::Contain preserves the complete cover without cropping.
    let cover = Picture::new();
    cover.set_size_request(112, 112);
    cover.set_can_shrink(true);
    cover.set_keep_aspect_ratio(true);
    cover.set_halign(gtk4::Align::Center);
    cover.set_valign(gtk4::Align::Center);
    cover.set_visible(false);
    overlay.add_overlay(&cover);

    let window = ApplicationWindow::builder()
        .application(app)
        .title("Void Retro Player")
        .default_width(540)
        .default_height(540)
        .decorated(false)
        .resizable(false)
        .child(&overlay)
        .build();
    window.add_css_class("retro-window");
    install_css();

    let draw_state = state.clone();
    area.set_draw_func(move |_, cr, w, h| {
        draw(cr, w as f64, h as f64, &draw_state.borrow())
    });

    let gesture = GestureClick::new();
    let click_state = state.clone();
    let click_area = area.clone();
    let click_window = window.clone();
    let click_cover = cover.clone();
    gesture.connect_pressed(move |_, _, x, y| {
        let px = x - click_area.width() as f64 / 2.0;
        let py = y - click_area.height() as f64 / 2.0;
        if px.abs() > 250.0 || py.abs() > 250.0 {
            return;
        }

        if hit(px, py, 180.0, -205.0, 18.0) {
            click_window.close();
            return;
        }
        if hit(px, py, 170.0, -120.0, 24.0) {
            add_media(&click_window, &click_area, &click_cover, &click_state);
            return;
        }
        if hit(px, py, 120.0, -120.0, 22.0) {
            choose_folder(&click_window, &click_area, &click_cover, &click_state);
            return;
        }

        let mut s = click_state.borrow_mut();
        if hit(px, py, -205.0, -35.0, 25.0) {
            s.library = !s.library;
            s.visualizer = false;
        } else if hit(px, py, -205.0, 25.0, 25.0) {
            s.visualizer = !s.visualizer;
            s.library = false;
        } else if hit(px, py, -120.0, 185.0, 22.0) {
            s.library = !s.library;
            s.visualizer = false;
        } else if hit(px, py, -65.0, 185.0, 22.0) {
            if s.current > 0 {
                s.current -= 1;
            }
            s.status = "PREVIOUS TRACK SELECTED".into();
        } else if hit(px, py, -20.0, 185.0, 23.0) {
            s.playing = !s.playing;
            s.status = if s.playing {
                "PLAYBACK ENGINE COMING IN 0.3.0".into()
            } else {
                "PAUSED".into()
            };
        } else if hit(px, py, 25.0, 185.0, 22.0) {
            s.playing = false;
            s.status = "STOPPED".into();
        } else if hit(px, py, 70.0, 185.0, 22.0) {
            if s.current + 1 < s.tracks.len() {
                s.current += 1;
            }
            s.status = "NEXT TRACK SELECTED".into();
        } else if hit(px, py, 120.0, 185.0, 22.0) {
            s.visualizer = !s.visualizer;
            s.library = false;
        } else if hit(px, py, 210.0, -205.0, 18.0) {
            s.expanded = !s.expanded;
            let expanded = s.expanded;
            drop(s);
            if expanded {
                click_window.set_resizable(true);
                click_window.set_default_size(900, 650);
                click_window.set_size_request(760, 560);
            } else {
                click_window.set_default_size(540, 540);
                click_window.set_size_request(540, 540);
                click_window.set_resizable(false);
            }
            click_area.queue_draw();
            return;
        }
        drop(s);
        update_cover(&click_cover, &click_state.borrow());
        click_area.queue_draw();
    });
    area.add_controller(gesture);
    window.present();
}

fn install_css() {
    let css = gtk4::CssProvider::new();
    css.load_from_data(
        "window.retro-window { background: transparent; } drawingarea { background: transparent; }",
    );
    if let Some(display) = gtk4::gdk::Display::default() {
        gtk4::style_context_add_provider_for_display(
            &display,
            &css,
            gtk4::STYLE_PROVIDER_PRIORITY_APPLICATION,
        );
    }
}

fn update_cover(picture: &Picture, state: &State) {
    if state.library || state.visualizer {
        picture.set_visible(false);
        return;
    }
    if let Some(texture) = state
        .tracks
        .get(state.current)
        .and_then(|track| track.cover.as_ref())
    {
        picture.set_paintable(Some(texture));
        picture.set_visible(true);
    } else {
        picture.set_paintable(None::<&gtk4::gdk::Texture>);
        picture.set_visible(false);
    }
}

fn add_media(
    window: &ApplicationWindow,
    area: &DrawingArea,
    cover: &Picture,
    state: &Rc<RefCell<State>>,
) {
    let dialog = FileChooserNative::new(
        Some("Add music or video files"),
        Some(window),
        FileChooserAction::Open,
        Some("Add"),
        Some("Cancel"),
    );
    dialog.set_select_multiple(true);
    let filter = FileFilter::new();
    filter.set_name(Some("Audio and video"));
    for pattern in supported_patterns() {
        filter.add_pattern(pattern);
    }
    dialog.add_filter(&filter);

    let a = area.clone();
    let p = cover.clone();
    let s = state.clone();
    dialog.connect_response(move |d, response| {
        if response == ResponseType::Accept {
            let files = d.files();
            let mut paths = Vec::new();
            for i in 0..files.n_items() {
                if let Some(file) = files.item(i).and_downcast::<gio::File>() {
                    if let Some(path) = file.path() {
                        paths.push(path);
                    }
                }
            }
            add_paths(paths, &s);
            update_cover(&p, &s.borrow());
        }
        a.queue_draw();
        d.destroy();
    });
    dialog.show();
}

fn choose_folder(
    window: &ApplicationWindow,
    area: &DrawingArea,
    cover: &Picture,
    state: &Rc<RefCell<State>>,
) {
    let dialog = FileChooserNative::new(
        Some("Choose a music or video folder"),
        Some(window),
        FileChooserAction::SelectFolder,
        Some("Import folder"),
        Some("Cancel"),
    );
    let a = area.clone();
    let p = cover.clone();
    let s = state.clone();
    dialog.connect_response(move |d, response| {
        if response == ResponseType::Accept {
            if let Some(folder) = d.file().and_then(|f| f.path()) {
                let mut paths = Vec::new();
                collect_media_files(&folder, &mut paths);
                add_paths(paths, &s);
                update_cover(&p, &s.borrow());
            }
        }
        a.queue_draw();
        d.destroy();
    });
    dialog.show();
}

fn collect_media_files(folder: &Path, output: &mut Vec<PathBuf>) {
    let Ok(entries) = fs::read_dir(folder) else {
        return;
    };
    for entry in entries.flatten() {
        let path = entry.path();
        if path.is_dir() {
            collect_media_files(&path, output);
        } else if is_supported(&path) {
            output.push(path);
        }
    }
}

fn supported_patterns() -> &'static [&'static str] {
    &[
        "*.mp3", "*.flac", "*.wav", "*.ogg", "*.opus", "*.m4a", "*.aac",
        "*.mp4", "*.mkv", "*.avi", "*.webm", "*.mov",
    ]
}

fn is_supported(path: &Path) -> bool {
    let Some(ext) = path.extension().and_then(|e| e.to_str()) else {
        return false;
    };
    matches!(
        ext.to_ascii_lowercase().as_str(),
        "mp3" | "flac" | "wav" | "ogg" | "opus" | "m4a" | "aac"
            | "mp4" | "mkv" | "avi" | "webm" | "mov"
    )
}

fn add_paths(paths: Vec<PathBuf>, state: &Rc<RefCell<State>>) {
    let mut s = state.borrow_mut();
    let mut added = 0usize;
    for path in paths {
        if s.tracks.iter().any(|track| track.path == path) {
            continue;
        }
        let track = read_track(&path);
        s.tracks.push(track);
        added += 1;
    }
    s.status = format!("{added} MEDIA FILE(S) IMPORTED");
    if s.tracks.len() == added {
        s.current = 0;
    }
}

fn read_track(path: &Path) -> Track {
    let fallback = path
        .file_stem()
        .and_then(|s| s.to_str())
        .unwrap_or("Unknown title")
        .to_string();

    let mut track = Track {
        path: path.to_path_buf(),
        title: fallback,
        artist: "Unknown artist".into(),
        album: "Unknown album".into(),
        cover: None,
    };

    // Lofty reads common embedded audio tags and album artwork.
    if let Ok(tagged) = lofty::read_from_path(path) {
        if let Some(tag) = tagged.primary_tag().or_else(|| tagged.first_tag()) {
            if let Some(value) = tag.title() {
                track.title = value.to_string();
            }
            if let Some(value) = tag.artist() {
                track.artist = value.to_string();
            }
            if let Some(value) = tag.album() {
                track.album = value.to_string();
            }
            if let Some(picture) = tag.pictures().first() {
                let cursor = std::io::Cursor::new(picture.data().to_vec());
                if let Ok(pixbuf) = gdk_pixbuf::Pixbuf::from_read(cursor) {
                    track.cover = Some(gtk4::gdk::Texture::for_pixbuf(&pixbuf));
                }
            }
        }
    }
    track
}

fn hit(x: f64, y: f64, tx: f64, ty: f64, r: f64) -> bool {
    (x - tx).powi(2) + (y - ty).powi(2) <= r * r
}

fn draw(cr: &Context, w: f64, h: f64, s: &State) {
    if s.expanded {
        cr.set_source_rgb(0.005, 0.008, 0.025);
        let _ = cr.paint();
    }
    let _ = cr.save();
    cr.translate(w / 2.0, h / 2.0);

    cr.new_path();
    let shell = LinearGradient::new(-210.0, -235.0, 205.0, 235.0);
    shell.add_color_stop_rgb(0.0, 0.94, 0.97, 1.0);
    shell.add_color_stop_rgb(0.2, 0.48, 0.64, 1.0);
    shell.add_color_stop_rgb(0.55, 0.13, 0.27, 0.75);
    shell.add_color_stop_rgb(1.0, 0.04, 0.08, 0.32);
    cr.arc(0.0, 0.0, 250.0, 0.0, std::f64::consts::TAU);
    let _ = cr.set_source(&shell);
    let _ = cr.fill();

    cr.new_path();
    cr.set_line_width(4.0);
    cr.set_source_rgba(0.85, 0.94, 1.0, 0.8);
    cr.arc(0.0, 0.0, 242.0, 3.3, 5.9);
    let _ = cr.stroke();

    cr.new_path();
    let inner = LinearGradient::new(0.0, -225.0, 0.0, 225.0);
    inner.add_color_stop_rgb(0.0, 0.36, 0.50, 0.93);
    inner.add_color_stop_rgb(0.6, 0.12, 0.22, 0.62);
    inner.add_color_stop_rgb(1.0, 0.03, 0.06, 0.25);
    cr.arc(0.0, 0.0, 224.0, 0.0, std::f64::consts::TAU);
    let _ = cr.set_source(&inner);
    let _ = cr.fill();

    label(cr, "VOID", -25.0, -190.0, 19.0, (0.98, 0.99, 1.0));
    label(cr, "RETRO PLAYER", -50.0, -169.0, 9.0, (0.78, 0.88, 1.0));

    cr.new_path();
    rounded(cr, -188.0, -145.0, 376.0, 270.0, 22.0);
    let screen = LinearGradient::new(0.0, -145.0, 0.0, 125.0);
    screen.add_color_stop_rgb(0.0, 0.02, 0.05, 0.14);
    screen.add_color_stop_rgb(1.0, 0.04, 0.12, 0.24);
    let _ = cr.set_source(&screen);
    let _ = cr.fill_preserve();
    cr.set_line_width(3.0);
    cr.set_source_rgba(0.65, 0.82, 1.0, 0.9);
    let _ = cr.stroke();

    if s.visualizer {
        for i in 0..34 {
            let x = -158.0 + i as f64 * 9.5;
            let height = 18.0 + ((i * 17 + 23) % 75) as f64;
            cr.new_path();
            cr.set_source_rgba(0.45, 0.78, 1.0, 0.85);
            cr.rectangle(x, 75.0 - height, 5.0, height);
            let _ = cr.fill();
        }
        label(cr, "VISUALIZER", -43.0, -105.0, 13.0, (0.78, 0.91, 1.0));
    } else if s.library {
        label(cr, "MEDIA LIBRARY", -63.0, -105.0, 14.0, (0.82, 0.92, 1.0));
        if s.tracks.is_empty() {
            label(cr, "YOUR COLLECTION IS EMPTY", -75.0, -68.0, 9.0, (0.55, 0.72, 0.9));
        } else {
            for (i, track) in s.tracks.iter().take(7).enumerate() {
                let shown: String = track.title.chars().take(30).collect();
                label(cr, &shown, -158.0, -72.0 + i as f64 * 23.0, 10.0, (0.84, 0.91, 1.0));
            }
        }
    } else {
        label(cr, "NOW PLAYING", -48.0, -91.0, 11.0, (0.60, 0.78, 1.0));
        if let Some(track) = s.tracks.get(s.current) {
            let title: String = track.title.chars().take(30).collect();
            let artist: String = track.artist.chars().take(34).collect();
            let album: String = track.album.chars().take(34).collect();
            label(cr, &title, -145.0, 93.0, 11.0, (0.95, 0.98, 1.0));
            label(cr, &artist, -145.0, 109.0, 8.0, (0.72, 0.84, 1.0));
            label(cr, &album, -145.0, 121.0, 7.0, (0.55, 0.72, 0.95));
        } else {
            label(cr, "NO MEDIA SELECTED", -65.0, 8.0, 10.0, (0.75, 0.85, 1.0));
            label(cr, "ADD MUSIC WITH + OR FOLDER", -78.0, 93.0, 8.0, (0.57, 0.75, 0.95));
            label(cr, "♪", -12.0, 45.0, 42.0, (0.72, 0.87, 1.0));
        }
        label(cr, &s.status, -145.0, 137.0, 7.0, (0.57, 0.75, 0.95));
    }

    button(cr, -205.0, -35.0, "▤", s.library);
    button(cr, -205.0, 25.0, "▥", s.visualizer);
    button(cr, 170.0, -120.0, "+", false);
    button(cr, 120.0, -120.0, "▱", false);
    button(cr, -120.0, 185.0, "▣", false);
    button(cr, -65.0, 185.0, "◂", false);
    button(cr, -20.0, 185.0, if s.playing { "Ⅱ" } else { "▶" }, s.playing);
    button(cr, 25.0, 185.0, "■", false);
    button(cr, 70.0, 185.0, "▸", false);
    button(cr, 120.0, 185.0, "✳", s.visualizer);
    button(cr, 210.0, -205.0, if s.expanded { "↙" } else { "□" }, false);
    button(cr, 180.0, -205.0, "×", false);
    let _ = cr.restore();
}

fn button(cr: &Context, x: f64, y: f64, text: &str, active: bool) {
    cr.new_path();
    let gradient = LinearGradient::new(x - 15.0, y - 18.0, x + 15.0, y + 18.0);
    if active {
        gradient.add_color_stop_rgb(0.0, 0.98, 0.99, 1.0);
        gradient.add_color_stop_rgb(1.0, 0.28, 0.55, 1.0);
    } else {
        gradient.add_color_stop_rgb(0.0, 0.95, 0.98, 1.0);
        gradient.add_color_stop_rgb(0.55, 0.54, 0.70, 1.0);
        gradient.add_color_stop_rgb(1.0, 0.16, 0.30, 0.72);
    }
    cr.arc(x, y, 19.0, 0.0, std::f64::consts::TAU);
    let _ = cr.set_source(&gradient);
    let _ = cr.fill_preserve();
    cr.set_line_width(1.5);
    cr.set_source_rgba(0.92, 0.97, 1.0, 0.9);
    let _ = cr.stroke();
    label(cr, text, x - 7.0, y + 5.0, 14.0, (0.04, 0.12, 0.35));
}

fn rounded(cr: &Context, x: f64, y: f64, w: f64, h: f64, r: f64) {
    cr.new_path();
    cr.arc(x + w - r, y + r, r, -std::f64::consts::FRAC_PI_2, 0.0);
    cr.arc(x + w - r, y + h - r, r, 0.0, std::f64::consts::FRAC_PI_2);
    cr.arc(x + r, y + h - r, r, std::f64::consts::FRAC_PI_2, std::f64::consts::PI);
    cr.arc(x + r, y + r, r, std::f64::consts::PI, 3.0 * std::f64::consts::FRAC_PI_2);
    cr.close_path();
}

fn label(cr: &Context, text: &str, x: f64, y: f64, size: f64, color: (f64, f64, f64)) {
    cr.select_font_face(
        "Sans",
        gtk4::cairo::FontSlant::Normal,
        gtk4::cairo::FontWeight::Bold,
    );
    cr.set_font_size(size);
    cr.set_source_rgb(color.0, color.1, color.2);
    cr.move_to(x, y);
    let _ = cr.show_text(text);
}
