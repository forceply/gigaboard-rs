use gigaboard_egui_prototype::{BoardWidget, Palette};
use gigaboard_rs::BoardModel;

struct Demo {
    model: BoardModel,
    widget: BoardWidget,
    high_contrast: bool,
    smoke: Option<(std::time::Instant, u8)>,
}
impl eframe::App for Demo {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        egui::Frame::central_panel(ui.style()).show(ui, |ui| {
            ui.vertical_centered(|ui| {
                ui.heading("GigaBoard • egui research prototype");
                ui.horizontal_wrapped(|ui| {
                    if ui
                        .add_sized([88.0, 44.0], egui::Button::new("Flip board"))
                        .clicked()
                    {
                        self.model.flip();
                    }
                    if ui
                        .add_sized([88.0, 44.0], egui::Button::new("Undo"))
                        .clicked()
                    {
                        self.model.undo();
                    }
                    if ui
                        .add_sized([88.0, 44.0], egui::Button::new("Redo"))
                        .clicked()
                    {
                        self.model.redo();
                    }
                    if ui
                        .add_sized([88.0, 44.0], egui::Button::new("Reset"))
                        .clicked()
                    {
                        self.model = BoardModel::startpos();
                        self.widget = BoardWidget::new("demo");
                        if self.high_contrast {
                            self.widget.palette = Palette::high_contrast();
                        }
                    }
                    if ui
                        .checkbox(&mut self.high_contrast, "High contrast")
                        .changed()
                    {
                        self.widget.palette = if self.high_contrast {
                            Palette::high_contrast()
                        } else {
                            Palette::default()
                        };
                    }
                });
                let side = ui
                    .available_width()
                    .min(ui.available_height() - 54.0)
                    .clamp(128.0, 700.0);
                self.widget.show(ui, &mut self.model, side);
                self.widget.show_status(ui, &self.model);
            });
        });
        if let Some((started, passes)) = &mut self.smoke {
            *passes = passes.saturating_add(1);
            if *passes == 1 {
                println!(
                    "native_app_first_ui_pass_ms={:.3}",
                    started.elapsed().as_secs_f64() * 1000.0
                );
                ui.ctx().request_repaint();
            } else {
                println!("native_app_two_ui_passes=true");
                ui.ctx().send_viewport_cmd(egui::ViewportCommand::Close);
            }
        }
    }
}
fn main() -> eframe::Result {
    let smoke = std::env::args()
        .any(|arg| arg == "--smoke")
        .then_some((std::time::Instant::now(), 0));
    eframe::run_native(
        "GigaBoard Native • egui",
        eframe::NativeOptions {
            viewport: egui::ViewportBuilder::default()
                .with_inner_size([730.0, 800.0])
                .with_min_inner_size([360.0, 420.0]),
            ..Default::default()
        },
        Box::new(move |cc| {
            egui_extras::install_image_loaders(&cc.egui_ctx);
            cc.egui_ctx.enable_accesskit();
            Ok(Box::new(Demo {
                model: BoardModel::startpos(),
                widget: BoardWidget::new("demo"),
                high_contrast: false,
                smoke,
            }))
        }),
    )
}
