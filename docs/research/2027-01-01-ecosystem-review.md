# Native Rust chessboard ecosystem — investigation, 2027-01-01

## Disposition

Independent preliminary research supports investigating a toolkit-neutral
controlled board/state component and first-class native adapters. It does
**not** establish a winning toolkit, ready widget, or actual accessibility
parity. Retain the GigaBoard JS/Tauri WebView control; compare native GPUI
and egui first, Xilem/Masonry as a promising alternative, with Iced and
Slint contingent on accessibility and licensing evidence. Direct platform
bridges or native widgets remain separate contenders where toolkit accessibility
cannot be proven. No dependency, code or asset is admitted by this report.

## Evidence and prior art

The named Brett project is [Lakis01/Brett](https://github.com/Lakis01/Brett),
public MIT, exact inspected revision
[f08bddd3380d4cb6122fd7c0f6b3fe8de36f39b8](https://github.com/Lakis01/Brett/tree/f08bddd3380d4cb6122fd7c0f6b3fe8de36f39b8)
and reported MIT LICENSE blob ae3325c72fdc4c9db426edc98d8c2c9c3bb7fd99.
Its exact [Cargo.toml](https://github.com/Lakis01/Brett/blob/f08bddd3380d4cb6122fd7c0f6b3fe8de36f39b8/Cargo.toml)
requires Rust 1.97, eframe/egui 0.37, cozy-chess 0.3.4; eframe disables
default features and enables clipboard/fonts/glow/links/Wayland/X11, not
explicit accesskit. [Board source](https://github.com/Lakis01/Brett/blob/f08bddd3380d4cb6122fd7c0f6b3fe8de36f39b8/src/ui/board.rs)
allocates one square response and painter (line 175) with per-square drawing,
selection, legal hints, click/drag, shape and engine arrows and board orientation.
[test board drag](https://github.com/Lakis01/Brett/blob/f08bddd3380d4cb6122fd7c0f6b3fe8de36f39b8/tests/board_drag.rs)
is a concrete existing test lead. This is a native app board, not a verified
standalone reusable widget or 64-square AT tree. Its visual/event ideas are
worth studying; no cozy-chess or other second rules engine should be imported.
Separate proprietary/noncommercial data and third-party assets are excluded.
No code copied.

| Candidate | Exact evidence and license disposition | Practical conclusion |
| --- | --- | --- |
| [ChessboardSlintRust](https://github.com/loloof64/ChessboardSlintRust/tree/3003b5750210b38989ec8157f8c55a6e06d28495) | MIT source reported at 3003b575, Slint 1.0.2; separate toolkit/assets terms | Genuine embeddable component, older ecosystem. Useful reference, not an adopted dependency. |
| [chess-render](https://github.com/himanshm/chess-render/tree/5e00f8ffffc8477fbee9ec524407c13d4d5c07cf) | MIT, published 0.5.1, Macroquad/egui/chess0.3.2 | Full controller/game loop, not neutral component. No engine or assets admitted. |
| [chess-rs](https://github.com/ParthPant/chess-rs/tree/6916b36b2a0ef29864a140207c52588b3d201799) | MIT egui application, separate board/event module, 2023 | Useful component boundary reference, not standalone assessed widget. |
| [tiny-chess](https://github.com/StefanSalewski/tiny-chess/tree/9afc3df8ffadad9b7ca71f20292aaaf5e0250492) | MIT egui application, background engine | Study app layout and interaction, not engine source adoption. |
| [rust-chess-engine](https://github.com/tidynest/rust-chess-engine/tree/0352e3664ac432b89299308b571953c7e08cb47e) | MIT reported LICENSE blob e283af32; egui0.37, Rust1.95; [board](https://github.com/tidynest/rust-chess-engine/blob/0352e3664ac432b89299308b571953c7e08cb47e/crates/chess-desktop/src/ui/board.rs) | Polished desktop reference with one painter/response, 64 rectangles, drag/animation/arrows/promotion, targeted repaint; per-cell semantics not established. |
| [KChess](https://github.com/ketansingrole/KChess/tree/999da63d2ac83c87065fb8eba6c3e67ddfa39548) | GPL application; public metadata/black-box only. [Asset notices](https://github.com/ketansingrole/KChess/blob/999da63d2ac83c87065fb8eba6c3e67ddfa39548/apps/gpui/assets/ATTRIBUTION.md) show mixed licensing | Native GPUI application reference; no source or assets admitted. |
| rust-chessground 0.8.0 / Vendetta | GPL candidates, public docs/black-box only | No source reuse. Retain for separate behavioral comparisons after exact artifact/rights verification. |

Additional obscure candidates, adoption, exact release/hardware and actual
visual screenshots still need broader independent inventory and qualification.
No claim that all possible Rust libraries have been located.

## Toolkit comparison and control

| Toolkit | Primary evidence | Research consequence |
| --- | --- | --- |
| GPUI | [Official standalone repo](https://github.com/zed-industries/gpui) Apache-2.0, AccessKit examples; verify pin/fork/Kit compatibility | Attractive native interaction/render path. GPUI Kit 0.12 vs 1.x and direct GPUI need actual semantics proof, not presumed parity. Existing public application experience motivates a real AT spike. |
| egui/eframe | [Official accessibility guide](https://github.com/emilk/egui/blob/main/docs/accessibility.md), [kittest](https://github.com/emilk/egui/tree/main/crates/egui_kittest) | Native AccessKit and custom widget metadata, credible Rust chess visuals. Immediate-mode custom painted board needs explicit per-square semantics and focus. |
| Xilem/Masonry | [Official workspace](https://github.com/linebender/xilem), Apache-2.0/MIT as applicable; check exact components/license | Candidate AccessKit-enabled retained widget path, experimental maturity; evaluate real host/platform behavior. |
| Iced | [Cargo feature declaration](https://github.com/iced-rs/iced/blob/master/Cargo.toml), MIT, [accessibility issue #552](https://github.com/iced-rs/iced/issues/552) | Important alternative, current complete native AT parity not established; prioritize only with actual support proof. |
| Slint | [Accessible properties](https://docs.slint.dev/latest/docs/slint/reference/common/), [Winit backend](https://docs.slint.dev/latest/docs/rust/i_slint_backend_winit/), [license FAQ](https://slint.dev/faqs) | AccessibleRole/AccessKit can be evaluated, but GPL/commercial/royalty-free terms not unconditional permissive dependency; evaluate only, no default selection. |
| Native platform bridges / winit-wgpu/vector rendering | Platform-specific AX/UIA/AT-SPI and renderer APIs | Full control at cost of adapter complexity, portability and manual semantics; investigate with exact versions before admission. |
| Tauri 2 + current GigaBoard JS | [Architecture](https://v2.tauri.app/concept/architecture/), [process model](https://v2.tauri.app/concept/process-model/), [system WebViews](https://v2.tauri.app/reference/webview-versions/) | Required **control**: Rust core plus OS WebView-rendered board and message boundary, not a pure native Rust widget. Compare real WebView behavior, accessibility, memory/startup, render and IPC separately; keep existing JS accessibility functionality as baseline. |

No toolkit is selected. Native UI does not automatically imply native AT
quality or lower end-to-end time. The existing JS package is itself a valid
choice if native adapter evidence is weaker. No physical screen-reader
verification or comparative timing performed in this research stage.

## First-party state and artwork

Exact published [GigaChess 0.6.1](https://crates.io/crates/gigachess/0.6.1)
registry API review confirmed `Board::from_board96(&[u8])`, `to_board96() ->
[u8;96]`, `piece_at(Square)`, SAN formatting, checked prefix/full observation
and certified word replay, including checked null semantics. The board state
should use these typed native primitives without FEN/SAN reparse in the hot
path; SAN is a derived presentation string. [ChessDB 0.5.0](https://crates.io/crates/chessdb/0.5.0)
`Start::board()`, Game header/start/line and Node word/annotation/alternatives
represent branch replacement at the preceding board, not continuation.
Use stable identities, never displayed row ordinals. Future API should
evaluate immutable snapshots/checkpoints, host-controlled events and optional
notation/editor boundary without duplicating existing chess/PGN owners.

First-party Giga Diagram V5 original SVGs are documented at [exact JS
717b9fd1](https://github.com/forceply/gigaboard/blob/717b9fd1ff3f0859528693402d9c9dd9ac39c606/docs/pieces/giga-diagram.md)
(provenance blob 17ae6edc90ff847b19bda9c840eaa54de55b4281),
[MIT LICENSE](https://github.com/forceply/gigaboard/blob/717b9fd1ff3f0859528693402d9c9dd9ac39c606/packages/react/LICENSE)
(blob ecddcccdc024e9e9fc15a6a788e40ac927e5ea25). Exact 12 Git blobs were
independently verified valid SVG and no external href/src:

| Piece | White | Black |
| --- | --- | --- |
| King | b579d12fbc0bc8fed4ff26621b10c86923b219ad | da1ec3cfa3c4774e60564c5d486e82ac4ccca7b4 |
| Queen | 18951f85c3cd5d4998c02278bcee370568eb14ae | 53d3bd28c70fe023ba7a98bfede312a4494b0d40 |
| Rook | 37a3de498a0f803660794bd894419f848fc088bf | 8fd862bce1ced764d2585fe20df6c760671c2740 |
| Bishop | 187210214a80e1917495e02dee6bfebc49d305e1 | 609f817b8359ced640031d79c6eddc6deef9581f |
| Knight | 7315dbda464401b8ef1b72d2e7a0f29976978f25 | aea68043d0063c1c694c2b5ceb6187d5c8b0107f |
| Pawn | be1bd6f36a10dcc4cfecd12b4028113fb3c81f96 | 786f26ebd691e653c3ef014ee9ba8c1489419237 |

Potential later reuse only with exact original notice preserved and separate
owner admission. No assets copied in this report.

## Proposed next decision, not implementation

1. Complete inventory and exact public license/revision receipts; shortlist
   candidates without selecting a toolkit. Agree a common reference board
   protocol/fixture suite. Confirm black start, Chess960/null/EP/promotion,
   nested branch and invalid source/cancellation constraints.
2. After separate owner approval, build isolated throwaway GPUI and egui
   adapters plus Tauri control (then Xilem or other challenger as evidence
   warrants), same Board96 trace and authored/synthetic positions. Compare
   exact render/keyboard/touch and actual native accessibility semantics.
3. Measure matched warm/cold costs and actual visual quality, include 64
   square accessible names, roving focus, keyboard promotion/drag, Escape
   restoration, state ownership, DPI/200% and actual VoiceOver/NVDA/UIA/AT-SPI
   device receipts. Latency proxy ≠ physical display. Report unavailable
   lanes and performance variance. Independent review before selection.

Do not start production code or declare visual/AT/benchmark parity based on
this desk research. No release, marketing, integration or dependency change.
