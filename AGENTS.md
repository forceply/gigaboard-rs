# GigaBoard Rust — agent guidance

This is a distinct public experimental repository, not a PlyBridge or BlindBase
module. Read [ForcePly's canonical shared AGENTS](https://github.com/forceply/.github/blob/main/AGENTS.md)
and [ADR index](https://github.com/forceply/.github/blob/main/docs/adr/README.md)
before any change:

- [ADR-001: single PGN owner](https://github.com/forceply/.github/blob/main/docs/adr/001-single-pgn-implementation.md).
- [ADR-006: upstream-first and versioning](https://github.com/forceply/.github/blob/main/docs/adr/006-native-upstream-first-and-versioning.md).
- [ADR-007: independent ecosystem qualification](https://github.com/forceply/.github/blob/main/docs/adr/007-independent-ecosystem-qualification.md).
- [ADR-008: contributor attribution](https://github.com/forceply/.github/blob/main/docs/adr/008-contributor-attribution.md).

Read the current OpenSpec change before work. Follow its research admission
boundary: owner authorized bounded comparative prototypes only, including the exact GigaChess registry dependency in the shared neutral model and independently isolated candidate toolkit adapters. No production framework selection, public API freeze, publication, marketing/catalog listing or app integration.
Keep production chess semantics in GigaChess RS; no duplicate legality engine
or PGN parser. Keep chess state, host actions and renderer ownership distinct.

Audit project license before reading source. For restricted/incompatible
sources, only public metadata/docs/issues/release notes and independently
operated black-box tests are admitted; no code copied or inspected. Credit
permissive reuse, preserve all copyright and full permission notice in each
distributed unit, and document provenance. No proprietary databases,
private application source, credentials, or private test data in public docs/CI.

Every commit describes its OpenSpec change. Run format, strict Clippy, tests
and strict OpenSpec validation. Record actual results, limitations, defined
contracts, versions, exact revisions, lawful fixtures, and reproducible methods.
