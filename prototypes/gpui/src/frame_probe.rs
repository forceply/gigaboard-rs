//! Controlled native render-callback measurement, not OS presentation timing.
//! Uses the same shared checked e2→e4→undo fixture as the model probe.
use gigaboard_rs::{BoardAction, BoardModel};
use gpui_kit::{Pixels, Size};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::time::Instant;

const WARMUP: usize = 10;
const ITERATIONS: usize = 100;

pub struct FrameProbe {
    starting: [u8; 96],
    moved: [u8; 96],
    started: Instant,
    cold_window_callback_ms: Option<f64>,
    step: usize,
    valid: bool,
    model: [Vec<f64>; 3],
    rendered: [Vec<f64>; 3],
}

impl FrameProbe {
    pub fn new(model: &BoardModel, started: Instant) -> Self {
        let starting = model.board96().expect("common start");
        let mut oracle = BoardModel::from_board96(&starting).expect("exact starting board");
        assert_eq!(oracle.select_square(12), Ok(BoardAction::Selected(12)));
        assert!(matches!(
            oracle.select_square(28),
            Ok(BoardAction::Moved {
                from: 12,
                to: 28,
                ..
            })
        ));
        let moved = oracle.board96().expect("move endpoint");
        assert!(oracle.undo());
        assert_eq!(oracle.board96().unwrap(), starting);
        Self {
            starting,
            moved,
            started,
            cold_window_callback_ms: None,
            step: 0,
            valid: true,
            model: std::array::from_fn(|_| Vec::with_capacity(ITERATIONS)),
            rendered: std::array::from_fn(|_| Vec::with_capacity(ITERATIONS)),
        }
    }

    pub fn record_first_frame(&mut self, serial: u64) {
        self.valid &= serial > 0;
        self.cold_window_callback_ms = Some(self.started.elapsed().as_secs_f64() * 1000.);
    }

    pub fn finished(&self) -> bool {
        self.step >= (WARMUP + ITERATIONS) * 3
    }

    pub fn apply_phase(&mut self, model: &mut BoardModel) -> &'static str {
        let (result, expected, label) = match self.step % 3 {
            0 => (
                model.select_square(12) == Ok(BoardAction::Selected(12)),
                self.starting,
                "Select e2",
            ),
            1 => (
                matches!(
                    model.select_square(28),
                    Ok(BoardAction::Moved {
                        from: 12,
                        to: 28,
                        ..
                    })
                ),
                self.moved,
                "Move e2 to e4",
            ),
            _ => (model.undo(), self.starting, "Undo"),
        };
        self.valid &= result && model.board96().ok() == Some(expected);
        label
    }

    pub fn record_frame(&mut self, before: u64, after: u64, model_ms: f64, rendered_ms: f64) {
        // A callback without a new real view render is NOT admitted as a
        // render sample. No retry or silent omission of a failed observation.
        self.valid &= after > before;
        if self.step / 3 >= WARMUP {
            self.model[self.step % 3].push(model_ms);
            self.rendered[self.step % 3].push(rendered_ms);
        }
        self.step += 1;
    }

    pub fn report(&self, final_board: [u8; 96], viewport: Size<Pixels>, dpi: f32) -> Value {
        let valid = self.valid && self.finished() && self.starting == final_board;
        let phases = ["select_e2", "move_e2e4", "undo"];
        let workflows: Vec<Value> = (0..3)
            .map(|i| {
                json!({
                    "workflow": phases[i], "iterations": self.rendered[i].len(),
                    "model_plus_board96_ms": stats(&self.model[i], valid),
                    "action_to_post_render_callback_ms": stats(&self.rendered[i], valid)
                })
            })
            .collect();
        json!({
            "toolkit": "gpui-kit", "version": "0.12.0",
            "os": std::env::consts::OS, "arch": std::env::consts::ARCH,
            "renderer": "native GPUI default platform backend",
            "mode": "native-render-callback", "board_count": 1,
            "viewport": [f32::from(viewport.width), f32::from(viewport.height)],
            "dpi_scale": dpi, "warmup_cycles": WARMUP, "iterations": ITERATIONS,
            "startup_to_first_render_callback_ms": self.cold_window_callback_ms,
            "actions": (WARMUP + ITERATIONS) * 3,
            "final_board96_sha256": format!("{:x}", Sha256::digest(final_board)),
            "semantic_parity": valid, "workflows": workflows,
            "limitations": "Synthetic model actions, not OS GUI input; callback after GPUI rendering, not physical presentation. Actual native keyboard/pointer/drag and AX workflows separate. No idle/RSS claim."
        })
    }
}
fn stats(samples: &[f64], valid: bool) -> Value {
    if !valid || samples.is_empty() {
        return json!({"samples_ms": samples, "admitted": false});
    }
    let mut sorted = samples.to_vec();
    sorted.sort_by(f64::total_cmp);
    let percentile =
        |p: f64| sorted[((p * sorted.len() as f64).ceil() as usize).clamp(1, sorted.len()) - 1];
    json!({"samples_ms":samples,"admitted":true,"p50_ms":percentile(0.5),"p95_ms":percentile(0.95),"p99_ms":percentile(0.99)})
}
