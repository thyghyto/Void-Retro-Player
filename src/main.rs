mod ui;

use gtk4::prelude::*;
use gtk4::Application;

fn main() {
    let app = Application::builder()
        .application_id("org.iceveil.VoidRetroPlayer")
        .build();
    app.connect_activate(ui::window::build);
    app.run();
}
