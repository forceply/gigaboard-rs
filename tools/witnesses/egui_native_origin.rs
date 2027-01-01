//! Independent toolkit-only eframe/egui X11 accessibility origin witness.
#![forbid(unsafe_code)]
use serde_json::json;

#[derive(Default)]
struct Witness {
    frames: u64,
    clicks: u64,
}

fn rect_array(rect: Option<egui::Rect>) -> Option<[f32; 4]> {
    rect.map(|r| [r.min.x, r.min.y, r.width(), r.height()])
}

impl eframe::App for Witness {
    fn ui(&mut self, ui: &mut egui::Ui, _: &mut eframe::Frame) {
        self.frames += 1;
        let clicked = ui
            .add_sized([140., 44.], egui::Button::new("Origin probe"))
            .clicked();
        if clicked {
            self.clicks += 1;
            ui.ctx().request_repaint();
        }
        let (outer, inner) = ui
            .ctx()
            .input(|i| (i.viewport().outer_rect, i.viewport().inner_rect));
        println!(
            "{}",
            json!({
                "type": "origin-witness-frame",
                "frames": self.frames,
                "clicks": self.clicks,
                "clicked": clicked,
                "outer_rect_ui_points": rect_array(outer),
                "inner_rect_ui_points": rect_array(inner),
                "pixels_per_point": ui.ctx().pixels_per_point(),
            })
        );
    }
}

fn main() -> eframe::Result {
    eframe::run_native(
        "egui accessibility origin witness",
        eframe::NativeOptions {
            viewport: egui::ViewportBuilder::default().with_inner_size([320., 220.]),
            ..Default::default()
        },
        Box::new(|cc| {
            cc.egui_ctx.enable_accesskit();
            Ok(Box::new(Witness::default()))
        }),
    )
}
