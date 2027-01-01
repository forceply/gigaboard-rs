use egui::{Theme, Vec2};
use egui_kittest::Harness;
use gigaboard_egui_prototype::{BoardWidget, Palette};
use gigaboard_rs::{BoardAction, BoardModel};
use serde_json::json;
use sha2::{Digest, Sha256};
use std::{fs, path::PathBuf, time::Instant};

fn output_dir() -> PathBuf {
    let output = std::env::var_os("GIGABOARD_EVIDENCE")
        .map(PathBuf::from)
        .expect("Set GIGABOARD_EVIDENCE for explicit evidence capture");
    fs::create_dir_all(&output).unwrap();
    output
}
struct State {
    boards: Vec<(BoardModel, BoardWidget)>,
}
fn make_harness(count: usize, ppp: f32, theme: Theme, contrast: bool) -> Harness<'static, State> {
    let cols = if count == 1 { 1 } else { 4 };
    let side = if count == 1 { 480.0 } else { 168.0 };
    let rows = count.div_ceil(cols);
    let boards = (0..count)
        .map(|i| {
            let mut widget = BoardWidget::new(("bench", i));
            if contrast {
                widget.palette = Palette::high_contrast();
            }
            (BoardModel::startpos(), widget)
        })
        .collect();
    Harness::builder()
        .with_size(Vec2::new(
            cols as f32 * (side + 8.0) + 16.0,
            rows as f32 * (side + 28.0) + 16.0,
        ))
        .with_pixels_per_point(ppp)
        .with_theme(theme)
        .with_context_setup(|ctx| {
            egui_extras::install_image_loaders(ctx);
            ctx.enable_accesskit();
        })
        .build_ui_state(
            move |ui, state: &mut State| {
                for chunk in state.boards.chunks_mut(cols) {
                    ui.horizontal(|ui| {
                        for (model, widget) in chunk {
                            ui.vertical(|ui| {
                                widget.show(ui, model, side);
                                widget.show_status(ui, model);
                            });
                        }
                    });
                }
            },
            State { boards },
        )
}
fn digest(model: &BoardModel) -> String {
    format!("{:x}", Sha256::digest(model.board96().unwrap()))
}
fn percentile(sorted: &[f64], p: f64) -> f64 {
    let i = ((sorted.len() as f64 * p).ceil() as usize).saturating_sub(1);
    sorted[i.min(sorted.len() - 1)]
}

/// Captures fresh visual evidence, not an automatically approved golden snapshot.
/// Native OS screen-reader tests remain an independent gate.
#[test]
#[ignore = "explicit GPU evidence capture"]
fn capture_visual_evidence() {
    let dir = output_dir();
    for (theme, contrast, ppp, label) in [
        (Theme::Light, false, 1.0, "light-1x"),
        (Theme::Dark, false, 2.0, "dark-2x"),
        (Theme::Light, true, 2.0, "high-contrast-2x"),
    ] {
        let mut h = make_harness(1, ppp, theme, contrast);
        h.run();
        let image = h.render().expect("wgpu render");
        assert!(image.width() > 400 && image.height() > 400);
        image.save(dir.join(format!("{label}.png"))).unwrap();
        h.state_mut().boards[0]
            .0
            .attempt_move(12, 28, None)
            .unwrap();
        h.state_mut().boards[0].0.flip();
        h.run();
        h.render()
            .unwrap()
            .save(dir.join(format!("{label}-flipped-e4.png")))
            .unwrap();
    }
}

/// Headless layout/paint-command/AccessKit generation only.
/// Explicitly excludes OS frame presentation, physical input and GPU upload.
/// All boards produce the same exact canonical Board96 after each checked move.
#[test]
#[ignore = "explicit controlled benchmark evidence"]
fn controlled_headless_measurement() {
    let dir = output_dir();
    let script = [(12u8, 28u8), (52, 36), (6, 21), (57, 42), (5, 26), (62, 45)];
    let mut reports = Vec::new();
    for count in [1usize, 8, 16] {
        let create = Instant::now();
        let mut h = make_harness(count, 1.0, Theme::Light, false);
        h.run();
        let first_layout_ms = create.elapsed().as_secs_f64() * 1000.0;
        let mut raw = Vec::new();
        let mut expected = BoardModel::startpos();
        let mut words = Vec::new();
        for round in 0..8 {
            for (from, to) in script {
                let expected_action = expected.attempt_move(from, to, None).unwrap();
                let start = Instant::now();
                for (model, _) in &mut h.state_mut().boards {
                    assert_eq!(model.attempt_move(from, to, None).unwrap(), expected_action);
                }
                h.run();
                let elapsed_ms = start.elapsed().as_secs_f64() * 1000.0;
                let expected_digest = digest(&expected);
                assert!(
                    h.state()
                        .boards
                        .iter()
                        .all(|(m, _)| digest(m) == expected_digest)
                );
                if let BoardAction::Moved { word, .. } = expected_action {
                    if round > 1 {
                        words.push(word);
                    }
                } else {
                    panic!("expected move")
                }
                if round > 1 {
                    raw.push(elapsed_ms);
                }
            }
            for (model, _) in &mut h.state_mut().boards {
                *model = BoardModel::startpos();
            }
            expected = BoardModel::startpos();
            h.run();
        }
        let mut sorted = raw.clone();
        sorted.sort_by(f64::total_cmp);
        let mut final_model = BoardModel::startpos();
        for (from, to) in script {
            final_model.attempt_move(from, to, None).unwrap();
        }
        reports.push(json!({
            "toolkit":"egui/eframe", "version":"0.38.1", "os":std::env::consts::OS,
            "arch":std::env::consts::ARCH, "mode":"headless-model-plus-layout-paint-command-accesskit",
            "board_count":count, "dpi":1.0, "workflow":"six checked moves, reset outside timing, 2 warmup rounds",
            "first_layout_ms":first_layout_ms, "iterations":raw.len(), "samples_ms":raw,
            "p50_ms":percentile(&sorted,0.5),"p95_ms":percentile(&sorted,0.95),"p99_ms":percentile(&sorted,0.99),
            "actions":words,"final_board96_sha256":digest(&final_model), "semantic_parity":true,
            "limitations":"Harness settling and AccessKit included; no GPU render/present, actual OS event, cold executable startup, RSS or idle CPU."
        }));
    }
    fs::write(
        dir.join("controlled-headless.json"),
        serde_json::to_vec_pretty(&reports).unwrap(),
    )
    .unwrap();
}
