# Common experimental adapter contract

This crate is the only shared source of local-demo chess state. It is not an
accepted production API. Every adapter uses the exact registry GigaChess 0.6.1
nominal identity and the supplied first-party SVGs/notice. Adapters MUST NOT
reimplement chess legality, duplicate the model or silently auto-promote.

Raw squares are a1=0 through h8=63. `focus_step(dx,dy)` means screen-space
right/down with orientation accounted for and clamped boundaries. Render
`piece_at`, `selected_square`, `last_move`, `legal_targets`, orientation,
side-to-move and accessible `square_label`. Keep 64 unique semantic square
nodes and a single roving keyboard stop; activate with Enter/Space; Escape
cancels selection/promotion and restores focus. Use accessible promotion role
choices; no change until chosen. Cursor movement does not mutate board state.

`attempt_move` and `select_square` return typed state events. Moved carries
exact canonical encoded Move2 and actual visible origin/destination, including
castling. Standard king destination is accepted if unambiguous, otherwise
prefer exact canonical Chess960 move or explicitly choose the rook square.
Do not infer accepted moves from pointer release alone. Board96 is fallible,
FEN only at admission or formatted output. Rejected move leaves position
unchanged, selection may be changed by explicit subsequent action. Undo/redo
retain bounded history and invalidate future after alternate move. This is a
linear demo history, not persistent branch/notation ownership.

Shared deterministic synthetic tests exercise standard setup, 64 labels,
orientation/focus, checked legal/illegal moves, exact Board96, undo/redo,
promotion, en passant, castling and leaving check. Additional branch,
Chess960, accessibility, graphical input and real device scenarios remain
adapter-level experiments. `cargo run --release --locked --example model_probe`
measures model-only checked move+Board96+undo+Board96, 1000 operations per sample
and raw sorted warm measurements plus digest. Do not compare this to renderer
end-to-end measurements. Adapters should add smoke screenshots, semantic tree
and equivalent action traces, viewport/zoom, startup/RSS and timing separately.
