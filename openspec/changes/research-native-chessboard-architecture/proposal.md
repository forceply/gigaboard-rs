## Why

ForcePly has a performant, accessible GigaBoard JavaScript chessboard and a
native GigaChess rules engine. We need evidence whether an independent native
Rust chessboard component library can achieve comparable quality without
reimplementing chess semantics or coupling to one app or UI framework.

## What Changes

- Inventory existing Rust chessboard libraries, complete chess applications,
  frameworks and rendering/accessibility systems, including Brett, and
  distinguish reusable chess components from application-owned board code.
- Evaluate a framework-neutral component contract against actual GigaBoard JS
  visual/interaction behavior and published GigaChess Rust API.
- Develop a provenance-audited scorecard and reproducible prototype/benchmark
  plan, with independent reviewer and explicit owner decision gates.

## Impact

- Affected capability: native-chessboard-research.
- Experimental research only: the owner authorized comparable isolated GPUI and egui prototype lanes, a shared GigaChess registry-only neutral model and first-party admitted artwork, with Xilem/Masonry a potential later challenger. No production widget selection, private app integration, publication or catalog/marketing listing.
