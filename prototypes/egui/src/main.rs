use gigaboard_egui_prototype::{BoardWidget, Palette, STATUS_FONT_SIZE};
use gigaboard_rs::BoardModel;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};

struct Demo {
    model: BoardModel,
    widget: BoardWidget,
    high_contrast: bool,
    text_scale: u32,
    start_fen: Option<String>,
    audit: bool,
    last_audit: Option<Value>,
    smoke: Option<(std::time::Instant, u8)>,
}
impl Demo {
    fn audit_state(&mut self, host_action: Option<&str>) {
        if !self.audit {
            return;
        }
        let board = self.model.board96().expect("checked shared board");
        let state = json!({
            "board96_sha256": format!("{:x}", Sha256::digest(board)),
            "focus": self.model.focused_square(),
            "selected": self.model.selected_square(),
            "orientation": format!("{:?}", self.model.orientation()),
            "side_to_move": format!("{:?}", self.model.side_to_move()),
            "navigation_active": self.widget.navigation_active(),
            "action_count": self.widget.action_count,
            "last_action": format!("{:?}", self.widget.last_action),
            "status": self.widget.status,
            "high_contrast": self.high_contrast,
            "text_scale": self.text_scale,
        });
        if self.last_audit.as_ref() != Some(&state) || host_action.is_some() {
            let initial = self.last_audit.is_none();
            let mut record = state.clone();
            record["type"] = json!("native-ui-event");
            record["toolkit"] = json!("egui");
            record["event"] = json!(if initial {
                "initial"
            } else {
                host_action.unwrap_or("board")
            });
            println!("{record}");
            self.last_audit = Some(state);
        }
    }
}

fn toolbar_button(label: &str) -> egui::Button<'_> {
    egui::Button::new(label)
        .min_size(egui::Vec2::splat(44.0))
        .wrap_mode(egui::TextWrapMode::Extend)
}

impl eframe::App for Demo {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        let mut host_action = None;
        egui::Frame::central_panel(ui.style()).show(ui, |ui| {
            ui.vertical_centered(|ui| {
                ui.horizontal_wrapped(|ui| {
                    // Preserve 44 logical point targets; let labels set width.
                    ui.spacing_mut().interact_size = egui::Vec2::splat(44.0);
                    if ui.add(toolbar_button("Flip board")).clicked() {
                        self.model.flip();
                        self.widget.status = format!("{:?} orientation", self.model.orientation());
                        host_action = Some("flip");
                    }
                    if ui.add(toolbar_button("Undo")).clicked() {
                        self.widget.status = if self.model.undo() {
                            "Previous move"
                        } else {
                            "At start"
                        }
                        .into();
                        host_action = Some("undo");
                    }
                    if ui.add(toolbar_button("Redo")).clicked() {
                        self.widget.status = if self.model.redo() {
                            "Next move"
                        } else {
                            "At end"
                        }
                        .into();
                        host_action = Some("redo");
                    }
                    if ui.add(toolbar_button("Reset")).clicked() {
                        self.model = self
                            .start_fen
                            .as_ref()
                            .map_or_else(BoardModel::startpos, |fen| {
                                BoardModel::from_fen(fen).expect("validated fixture FEN")
                            });
                        self.widget = BoardWidget::new("demo");
                        host_action = Some("reset");
                        if self.high_contrast {
                            self.widget.palette = Palette::high_contrast();
                        }
                    }
                    let contrast_width = ui
                        .painter()
                        .layout_no_wrap(
                            "High contrast".into(),
                            egui::TextStyle::Button.resolve(ui.style()),
                            ui.visuals().text_color(),
                        )
                        .size()
                        .x
                        + 32.0;
                    if ui
                        .add_sized(
                            [contrast_width.max(44.0), 44.0],
                            egui::Checkbox::new(&mut self.high_contrast, "High contrast"),
                        )
                        .changed()
                    {
                        self.widget.palette = if self.high_contrast {
                            Palette::high_contrast()
                        } else {
                            Palette::default()
                        };
                        host_action = Some("contrast");
                    }
                    if ui
                        .add(toolbar_button(if self.text_scale == 100 {
                            "200% text"
                        } else {
                            "100% text"
                        }))
                        .clicked()
                    {
                        self.text_scale = if self.text_scale == 100 { 200 } else { 100 };
                        ui.ctx().set_zoom_factor(self.text_scale as f32 / 100.);
                        host_action = Some("scale");
                    }
                });
                // Reserve the actual status text instead of a fixed 54-point
                // footer; allow a second line on narrow windows.
                let status = ui.painter().layout(
                    self.widget.status_text(&self.model),
                    egui::FontId::proportional(STATUS_FONT_SIZE),
                    ui.visuals().strong_text_color(),
                    ui.available_width(),
                );
                let line = STATUS_FONT_SIZE * 1.25;
                let reserve = status.size().y.max(
                    line * if ui.available_width() < 260.0 {
                        2.0
                    } else {
                        1.0
                    },
                ) + ui.spacing().item_spacing.y * 2.0;
                let side = ui
                    .available_width()
                    .min(ui.available_height() - reserve)
                    .max(32.0);
                self.widget.show(ui, &mut self.model, side);
                self.widget.show_status(ui, &self.model);
            });
        });
        self.audit_state(host_action);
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
    let mut audit = false;
    let mut smoke = false;
    let mut start_fen = None;
    let mut args = std::env::args().skip(1);
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--smoke" => smoke = true,
            "--audit" => audit = true,
            "--fen" => {
                assert!(start_fen.is_none());
                start_fen = Some(args.next().expect("--fen requires one explicit fixture"));
            }
            _ => panic!("usage: gigaboard-egui-prototype [--smoke | --audit [--fen FEN]]"),
        }
    }
    assert!(!smoke || !audit);
    assert!(start_fen.is_none() || audit);
    let smoke = smoke.then_some((std::time::Instant::now(), 0));
    let model = start_fen.as_ref().map_or_else(BoardModel::startpos, |fen| {
        BoardModel::from_fen(fen).expect("invalid explicit fixture FEN")
    });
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
                model,
                widget: BoardWidget::new("demo"),
                high_contrast: false,
                text_scale: 100,
                start_fen,
                audit,
                last_audit: None,
                smoke,
            }))
        }),
    )
}
