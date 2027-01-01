//! Independent non-chess origin witness using the same toolkit as the board.
#![forbid(unsafe_code)]
use gpui_kit::component::button::Button;
use gpui_kit::*;

#[derive(Default)]
struct Witness {
    frames: u64,
    clicks: u64,
}
impl Render for Witness {
    fn render(&mut self, window: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        self.frames += 1;
        println!(
            "{{\"type\":\"origin-witness-frame\",\"frames\":{},\"clicks\":{},\"pixels_per_point\":{}}}",
            self.frames, self.clicks, window.scale_factor()
        );
        div().size_full().p(px(24.)).child(
            Button::new("origin-probe")
                .label("Origin probe")
                .w(px(140.))
                .h(px(44.))
                .on_click(cx.listener(|this, _, _, cx| {
                    this.clicks += 1;
                    cx.notify();
                })),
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
                    None, size(px(320.), px(220.)), cx,
                ))),
                ..Default::default()
            };
            gpui_kit::open_window(options, cx, |window, cx| {
                window.set_window_title("GPUI accessibility origin witness");
                cx.new(|_| Witness::default())
            })
            .expect("native witness window");
        });
}
