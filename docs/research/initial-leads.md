# Initial independently reported discovery leads — 2027-01-01

These are early researcher leads for the active OpenSpec, not an exhaustive
audit, measured comparison, or admission decision. Validate every exact license
and source boundary before additional inspection or any reuse. No implementation
or assets have been imported.

## Native Rust chessboard projects and applications

| Lead | Immutable or primary reference | Initial research disposition |
| --- | --- | --- |
| Brett | Identify precise current repository and release in full inventory | Required candidate, verify license and actual component boundary first |
| ChessboardSlintRust | [3003b575](https://github.com/loloof64/ChessboardSlintRust/tree/3003b5750210b38989ec8157f8c55a6e06d28495) | Reported MIT component, old Slint 1.0.2; toolkit and asset licensing separate |
| chess-render | [5e00f8ff](https://github.com/himanshm/chess-render/tree/5e00f8ffffc8477fbee9ec524407c13d4d5c07cf) | Reported MIT Macroquad/egui controller and game loop, not yet a neutral widget |
| chess-rs (ParthPant) | [6916b36b](https://github.com/ParthPant/chess-rs/tree/6916b36b2a0ef29864a140207c52588b3d201799) | Reported MIT application with board/events module, distinct from reusable widget |
| tiny-chess | [9afc3df8](https://github.com/StefanSalewski/tiny-chess/tree/9afc3df8ffadad9b7ca71f20292aaaf5e0250492) | Reported MIT egui application; independent engine, not widget |
| KChess | [999da63d](https://github.com/ketansingrole/KChess/tree/999da63d2ac83c87065fb8eba6c3e67ddfa39548) | Reported GPL native application, public metadata/black-box only; no source admission |
| rust-chessground / Vendetta | Identify exact current official repository/release in full inventory | Reported GPL, public docs/black-box only |

## Toolkit and accessibility primary references

- [GPUI](https://github.com/zed-industries/gpui) — verify exact toolkit,
  GPUI Kit/fork version boundaries and actual native AccessKit integration.
- [egui accessibility](https://github.com/emilk/egui/blob/main/docs/accessibility.md)
  — native AccessKit, custom metadata and kittest are promising research lanes.
- [Iced](https://github.com/iced-rs/iced) — verify current actual accessibility
  backend/features; don't infer parity from rendering or toolkit popularity.
- [Slint accessibility](https://docs.slint.dev/latest/docs/slint/reference/common/)
  and [licensing FAQ](https://slint.dev/faqs) — evaluate constraints before
  admission; no assumption its toolkit license fits permissive distribution.

## First-party reference

The existing [GigaBoard JS Giga Diagram V5 documentation](https://github.com/forceply/gigaboard/blob/717b9fd1ff3f0859528693402d9c9dd9ac39c606/docs/pieces/giga-diagram.md)
identifies original piece geometry; verify exact [original MIT license](https://github.com/forceply/gigaboard/blob/717b9fd1ff3f0859528693402d9c9dd9ac39c606/packages/react/LICENSE)
and preserve copyright/permission and provenance if later authorized reuse
takes place. Do not import any assets in this research-only stage.
