//! Shared deterministic workload, not a renderer benchmark.
use gigaboard_rs::{BoardAction, BoardModel};
use std::{hint::black_box, time::Instant};

fn main() {
    let mut samples = Vec::new();
    let mut endpoint = 0u64;
    for i in 0..11 {
        let mut model = BoardModel::startpos();
        let baseline = model.board96().unwrap();
        let t = Instant::now();
        for _ in 0..1000 {
            assert!(matches!(
                model.attempt_move(12, 28, None).unwrap(),
                BoardAction::Moved { .. }
            ));
            let bytes = model.board96().unwrap();
            endpoint =
                endpoint.wrapping_add(black_box(bytes.iter().map(|&v| u64::from(v)).sum::<u64>()));
            assert!(model.undo());
            assert_eq!(model.board96().unwrap(), baseline);
        }
        if i > 1 {
            samples.push(t.elapsed().as_nanos());
        }
    }
    samples.sort_unstable();
    println!(
        "{{\"workflow\":\"checked move+Board96+undo+Board96\",\"iterations_per_sample\":1000,\"warm_samples_ns\":{samples:?},\"digest\":{endpoint}}}"
    );
}
