use gtk4::prelude::*;
use gtk4::{Application, ApplicationWindow, Label};

pub fn build(app: &Application) {
    let title = Label::builder().label("VOID RETRO PLAYER").css_classes(["title-1"]).build();
    let subtitle = Label::new(Some("Foundation 0.1.0 — interface em construção"));
    let content = gtk4::Box::builder()
        .orientation(gtk4::Orientation::Vertical)
        .spacing(12)
        .build();
    content.set_halign(gtk4::Align::Center);
    content.set_valign(gtk4::Align::Center);
    content.append(&title);
    content.append(&subtitle);
    let window = ApplicationWindow::builder()
        .application(app)
        .title("Void Retro Player")
        .default_width(760)
        .default_height(520)
        .child(&content)
        .build();
    window.present();
}
