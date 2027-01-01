#![forbid(unsafe_code)]
//! Minimal toolkit-only accessibility geometry witness; no chess dependency use.
use gpui_kit::component::button::Button;
use gpui_kit::*;

struct Witness;
impl Render for Witness {
    fn render(&mut self, _: &mut Window, _: &mut Context<Self>) -> impl IntoElement {
        div().size_full().p(px(24.)).child(
            Button::new("origin-probe")
                .label("Origin probe")
                .w(px(140.))
                .h(px(44.)),
        )
    }
}

fn main() {
    gpui_kit::application()
        .with_assets(gpui_kit::assets::Assets)
        .run(|cx| {
            gpui_kit::init(cx);
            let options = WindowOptions {
                window_bounds: Some(WindowBounds::Windowed(Bounds::centered(
                    None,
                    size(px(320.), px(220.)),
                    cx,
                ))),
                ..Default::default()
            };
            gpui_kit::open_window(options, cx, |window, cx| {
                window.set_window_title("GPUI accessibility origin witness");
                cx.new(|_| Witness)
            })
            .expect("native witness window");
        });
}
