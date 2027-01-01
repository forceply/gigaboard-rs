# GigaBoard Rust

An experimental, independent ForcePly research project exploring a reusable
native Rust chessboard library. It is **not a released library** and currently
contains an experimental framework-neutral model and comparative prototype research, with no selected production UI toolkit.

The reference for interaction, visual quality and accessibility is
[GigaBoard](https://github.com/forceply/gigaboard). The proposed rules/state
foundation is [GigaChess Rust](https://github.com/forceply/gigachess-rs);
research must verify the exact integration contract before implementation.

## Research first

See the [active OpenSpec proposal](openspec/changes/research-native-chessboard-architecture/proposal.md),
[research design](openspec/changes/research-native-chessboard-architecture/design.md)
and [evidence directory](docs/research/README.md). No framework is selected.
The work must examine competing Rust chessboard components, rendering and
accessibility stacks, actual native host integration and performance, with
clear provenance and independently reproducible evidence.

## Development checks

`cargo fmt --all --check`, `cargo clippy --locked --all-targets --all-features -- -D warnings`,
`cargo test --locked --all-features`, and
`npm exec --yes --package=@fission-ai/openspec@2.5.0 -- openspec validate research-native-chessboard-architecture --strict`.
The shared model tests synthetic chess/interaction contracts. Candidate toolkit
adapters have separate experimental qualification; no actual physical AT or
comparative performance claim is made until separately measured.

[MIT](LICENSE). No releases, package publication, or implied product readiness.
