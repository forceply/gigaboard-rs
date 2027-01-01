# egui native board research lane

Experimental, not a framework decision or package release. Pinned egui,
eframe, egui_extras and egui_kittest 0.38.1 (upstream tag commit
`2d86d18eb071df7e9c78dc634201d5281e78110b`, MIT OR Apache-2.0,
Rust 1.95). No restricted chessboard source adapted. Uses exact shared
GigaChess Board96/Move2 model and first-party SVG pieces.

- 64 independent semantic grid cells with stable logical square IDs across
  orientation changes; one internal roving tab stop, AT Focus/Click,
  arrows, Enter/Space, Escape, mouse/touch pointer selection and dragging.
- Explicit promotion dialog and checked legal moves; announcements on accepted,
  rejected and cancelled actions (actual spoken behavior not yet verified).
- Default green/cream palette matches published GigaBoard JS v1.10.3
  (f1b46dfe350b7f2b3166366917738a014e916341, first-party green.ts).
  Coordinate labels, legal/last-move/selection/focus indicators and alternate
  high-contrast palette; no artwork borrowed from third parties.
  High-contrast native palette is deliberately distinct until equivalent
  outline rendering and real-device visual review qualify.
- Headless semantic tests inspect AccessKit nodes/actions, exact Board96 after
  user input, promotion, orientation, hit testing and tab traversal.
- Explicit evidence capture creates screenshots, not an automatically approved
  golden image. Human review and JS visual parity remain pending.
- Headless timing includes shared checked model operation, UI/layout/paint
  commands, semantic tree and toolkit settling. Does not measure actual
  OS presentation or imply comparative speed. Native app build/smoke and real
  VoiceOver/NVDA/JAWS/Orca qualification are separately required.

## Reproducible commands (from this directory)

```sh
cargo +1.97.1 fmt --all -- --check
cargo +1.97.1 clippy --locked --all-targets -- -D warnings
cargo +1.97.1 test --locked
cargo +1.97.1 build --locked --release
GIGABOARD_EVIDENCE="$PWD/evidence" cargo +1.97.1 test --locked --release --test evidence -- --ignored --test-threads=1
cargo +1.97.1 run --locked --release
```

Use exact runtime/build/toolkit identity, no claimed platform results before
execution. Preserve screenshots, raw timing JSON, logs and renderer identity.
