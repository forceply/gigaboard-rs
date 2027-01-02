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

// A real focusable, clickable widget per control, with exactly one native
// WidgetInfo announcement. Paint the icon ourselves rather than depending on
// a font glyph or replacing a semantic text button with a decorative image.
#[derive(Clone, Copy)]
enum ToolIcon {
    Flip,
    Undo,
    Redo,
    Reset,
    Contrast,
    Scale(u32),
}

fn toolbar_button(ui: &mut egui::Ui, label: &str, icon: ToolIcon, selected: Option<bool>) -> bool {
    use egui::{Pos2, Role, Sense, Stroke, StrokeKind, Vec2, WidgetInfo};
    let (rect, response) = ui.allocate_exact_size(Vec2::splat(44.0), Sense::click());
    let toggled = selected.map(|value| value ^ response.clicked());
    response.widget_info(|| match toggled {
        Some(value) => WidgetInfo::selected(Role::CheckBox, ui.is_enabled(), value, label),
        None => WidgetInfo::labeled(Role::Button, ui.is_enabled(), label),
    });
    let visuals = ui
        .style()
        .interact_selectable(&response, toggled.unwrap_or(false));
    let painter = ui.painter();
    painter.rect_filled(rect, visuals.corner_radius, visuals.bg_fill);
    painter.rect_stroke(
        rect,
        visuals.corner_radius,
        visuals.bg_stroke,
        StrokeKind::Inside,
    );
    if response.has_focus() {
        painter.rect_stroke(
            rect.shrink(2.0),
            visuals.corner_radius,
            Stroke::new(2.0, visuals.fg_stroke.color),
            StrokeKind::Inside,
        );
    }
    let color = visuals.fg_stroke.color;
    let stroke = Stroke::new(2.1, color);
    let p = |x: f32, y: f32| rect.center() + Vec2::new(x, y);
    let line = |a: Pos2, b: Pos2| {
        painter.line_segment([a, b], stroke);
    };
    match icon {
        ToolIcon::Flip => {
            // Opposing vertical arrows: exchange the two board orientations.
            line(p(-5.0, 9.0), p(-5.0, -9.0));
            line(p(-5.0, -9.0), p(-10.0, -4.0));
            line(p(-5.0, -9.0), p(0.0, -4.0));
            line(p(5.0, -9.0), p(5.0, 9.0));
            line(p(5.0, 9.0), p(0.0, 4.0));
            line(p(5.0, 9.0), p(10.0, 4.0));
        }
        ToolIcon::Undo | ToolIcon::Redo => {
            let sign: f32 = if matches!(icon, ToolIcon::Undo) {
                1.0
            } else {
                -1.0
            };
            let q = |x: f32, y: f32| p(x * sign, y);
            line(q(-10.0, -3.0), q(-4.0, -9.0));
            line(q(-10.0, -3.0), q(-4.0, 3.0));
            line(q(-10.0, -3.0), q(4.0, -3.0));
            line(q(4.0, -3.0), q(9.0, 1.0));
            line(q(9.0, 1.0), q(9.0, 8.0));
        }
        ToolIcon::Reset => {
            // Circular reset arrow. Explicit small segments use the toolkit
            // painter and avoid depending on installed symbol fonts.
            let at = |angle: f32| p(angle.cos() * 9.0, angle.sin() * 9.0);
            let start = -1.05_f32;
            let end = 4.45_f32;
            for n in 0..18 {
                let a = start + (end - start) * n as f32 / 18.0;
                let b = start + (end - start) * (n + 1) as f32 / 18.0;
                line(at(a), at(b));
            }
            line(at(start), p(9.0, -10.5));
            line(at(start), p(10.0, -3.0));
        }
        ToolIcon::Contrast => {
            painter.circle_stroke(rect.center(), 10.0, stroke);
            let points = (0..=16)
                .map(|n| {
                    let angle =
                        std::f32::consts::FRAC_PI_2 + std::f32::consts::PI * n as f32 / 16.0;
                    p(angle.cos() * 9.5, angle.sin() * 9.5)
                })
                .collect();
            painter.add(egui::Shape::convex_polygon(points, color, Stroke::NONE));
        }
        ToolIcon::Scale(percent) => {
            painter.text(
                rect.center(),
                egui::Align2::CENTER_CENTER,
                format!("{percent}%"),
                egui::FontId::proportional(13.0),
                color,
            );
        }
    }
    // A real tooltip and native name remain even if the icon is unfamiliar.
    let clicked = response.clicked();
    let _ = response.on_hover_text(label);
    clicked
}

impl eframe::App for Demo {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        let mut host_action = None;
        egui::Frame::central_panel(ui.style()).show(ui, |ui| {
            ui.vertical_centered(|ui| {
                ui.horizontal_wrapped(|ui| {
                    // Keep a compact single row wherever six 44-point targets fit.
                    ui.spacing_mut().interact_size = egui::Vec2::splat(44.0);
                    if toolbar_button(ui, "Flip board", ToolIcon::Flip, None) {
                        self.model.flip();
                        self.widget.status = format!("{:?} orientation", self.model.orientation());
                        host_action = Some("flip");
                    }
                    if toolbar_button(ui, "Undo", ToolIcon::Undo, None) {
                        self.widget.status = if self.model.undo() {
                            "Previous move"
                        } else {
                            "At start"
                        }
                        .into();
                        host_action = Some("undo");
                    }
                    if toolbar_button(ui, "Redo", ToolIcon::Redo, None) {
                        self.widget.status = if self.model.redo() {
                            "Next move"
                        } else {
                            "At end"
                        }
                        .into();
                        host_action = Some("redo");
                    }
                    if toolbar_button(ui, "Reset", ToolIcon::Reset, None) {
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
                    if toolbar_button(
                        ui,
                        "High contrast",
                        ToolIcon::Contrast,
                        Some(self.high_contrast),
                    ) {
                        self.high_contrast = !self.high_contrast;
                        self.widget.palette = if self.high_contrast {
                            Palette::high_contrast()
                        } else {
                            Palette::default()
                        };
                        host_action = Some("contrast");
                    }
                    let next_scale = if self.text_scale == 100 { 200 } else { 100 };
                    let scale_label = if next_scale == 200 {
                        "200% text"
                    } else {
                        "100% text"
                    };
                    if toolbar_button(ui, scale_label, ToolIcon::Scale(next_scale), None) {
                        self.text_scale = if self.text_scale == 100 { 200 } else { 100 };
                        ui.ctx().set_zoom_factor(self.text_scale as f32 / 100.);
                        host_action = Some("scale");
                    }
                });
                // Reserve the actual status text instead of a fixed 54-point
                // footer; allow a second line on narrow windows.
                let status = ui.painter().layout(
                    self.widget.visible_status_text(&self.model),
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
