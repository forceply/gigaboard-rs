# GigaBoard Rust

An experimental, independent ForcePly research project exploring a reusable
native Rust chessboard library. It is **not a released library** and currently
contains no chessboard implementation or selected UI toolkit.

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
The deliberately empty scaffold compiles and has zero behavioral tests; the
research proposal defines future prototype and behavioral qualification.

[MIT](LICENSE). No releases, package publication, or implied product readiness.
