## Evidence inventory

Search GitHub, crates.io, documented native GUI ecosystems and public
applications for Rust chessboard components; enumerate Brett and other
credible repositories, not merely the most starred. For every candidate
record repository URL, immutable source/release identity, license and
provenance before inspecting code, activity, supported platforms, API surface,
rules/position contracts, rendering, input, accessibility and public
benchmarks. Mark abandoned, unavailable, incomplete and restricted sources
honestly. Do not inspect incompatible source; use public docs and independent
black-box trials instead. A permissive license alone is not proof of quality,
and all reuse requires a separate provenance-reviewed decision.

## Framework-neutral comparison

Compare native candidates using a common admission matrix, not a predetermined
winner. Investigate rendering/widget and host-integration possibilities such
as GPUI and GPUI Kit, egui/eframe, Iced, Slint, native platform bridges, lower-level
winit/wgpu/vector rendering, and other credible maintained options discovered.
These are research starting points, not dependencies or recommendations.
Distinguish immediate/retained mode, drawing/layout, input/state ownership,
accessibility tree/native AT adapters, text shaping, DPI/zoom, platform
packaging, binary size and build cost, mobile viability, licensing and
toolkit interoperability. Document when native accessibility is genuinely
unsupported; do not equate accessibility-tree output with real assistive use.

## Behavioral and visual reference

Use an exact published or explicitly qualified GigaBoard JS source/package as
reference. Inventory its board themes/pieces, coordinates, flip/orientation,
high-contrast and enlarged visual modes, selection, hover, focus, legal move
hints, check/captures/last-move overlays, drag/click/keyboard/touch, promotion,
arrows and annotations, sounds/mute and controlled host interactions. Separate
core board from notation/editor/evaluation modules and proposed optional
features. Record actual reference screenshots at desktop/mobile/narrow/200%
scale, selected board states, dark/light and accessible focus behavior;
compare same FEN and interaction sequences. Avoid copying private app code,
restricted visual assets or source. Verify permitted artwork. No arbitrary
pixel-identical promise across frameworks; measure differences and usability.

## Core/state boundary

Evaluate exact registry GigaChess Rust Board96, Move2, FEN/SAN/UCI, legality,
Chess960/castling, promotion, en passant and reversible host-mediated state.
Measure host state/adapter costs separately from engine and rendering:
single nominal identity, no duplicated rules logic, no PGN parser.
Define candidate controlled board events (request, accept/reject, external
update, notification and focus restoration) and ownership of position,
orientation, selections and annotations; no hidden irreversible board state.
PGN/notation work, where relevant, remains owned by the established libraries.
Record API link/versions and gaps; propose upstream changes separately.

## Benchmark and accessibility plan

Use exact pinned versions and lawful synthetic/public fixtures. Define
matched scenarios, event-to-state and state-to-render observations (not
physical latency claims), cold startup, frame/update timing, p50/p95/p99
and noise controls, allocations/RSS, binary size, CPU and platform. Include
initial mount/resize, legal/illegal move, rapid external updates, dragging,
promotion, orientation and annotations, keyboard traversal, many viewers
and long repeated sessions on Windows/macOS/Linux, and mobile where a toolkit
actually supports it. Same output/behavior before speed comparison; report
APIs and workloads that are not equivalent. Capture actual screenshots and
semantic names, focus order, no color-only state, keyboard/touch and scale.
Require real VoiceOver/NVDA (and other supported AT where available) proof
before endorsing accessibility; report unavailable device lanes, no fictional
passes. Keep public fixtures small and reproducible; cooperate with PlyLab
rather than duplicate heavy lab infrastructure.

## Shared independently reproducible adapter spike (proposed only)

Use the same authored synthetic board and controlled protocol in every admitted
adapter: 64 named semantic squares, one roving Tab stop plus arrow exploration,
separate replay Left/Right/Home/End, Escape restores prior focus, keyboard and
mouse drag/promotion, exact Board96 history, real AT tree and listening tests
(VoiceOver/UIA/AT-SPI), 100/200% focus viewport and original eligible SVG at
24/32/64px. Measure warm move p50/p95, cold startup, RSS and package/dependency
license and size deltas. Do not equate an interaction test with an actual
physical AT pass. Review concrete existing native app accessibility evidence.

## Decision boundary

Deliver ranked but framework-neutral evidence, tradeoffs and falsifiable
go/no-go criteria. Identify whether a reusable core with adapters makes
sense, practical candidates and prototype evidence; owner explicitly authorized bounded comparative test prototypes on 2027-01-01. No production framework selection or app integration until independently reviewed and separately approved.

## Authorized experimental implementation

Shared neutral model uses exact registry GigaChess 0.6.1: typed square/Move2,
checked legality, Board96, reversible history, explicit promotion, orientation,
focus and labels. Adapter-only toolkit dependencies stay isolated; compare
GPUI/egui actual entry points and standard synthetic fixture traces, same
first-party original SVGs with original MIT license/notice. Native hosted CI
Linux/Windows/macOS; real Mac VoiceOver and Windows 11 ARM Parallels JAWS only
with suitable available device and no user foreground interference. Report
actual platform/AT limits; no publication or production adoption.

## Experimental reference direction (2027-01-02)

Prefer egui/eframe 0.38.1 for the next bounded board-reference visual research
iteration, not for production framework selection. Actual comparative
native evidence and limits are recorded in
`docs/research/2027-01-02-experimental-reference-disposition.md`.
Retain the independent GPUI adapter and common checked state. An existing GPUI
host should not embed a second event loop, renderer and accessibility tree as
a presumed drop-in widget. Preserve original MIT art bytes; the reference
may derive an in-memory contrasting silhouette solely for presentation.

Reference polish: larger high-contrast labels and visible legal-target
markers; genuine black/white option with shape-distinct selection and
keyboard/AT focus; compact naturally sized controls with at least 44 logical
point hit targets; board maximized within available work area and the actual
status reservation; centered promotion modal without board resize. Do not
remove the native semantic names, roving Tab, keyboard/pointer distinction,
checked model, or authoritative status. This is independent presentation
work, not an engine change or a production release. Screenshots and native
geometry checks are required before accepting the revised appearance.

### Follow-up: compact controls after actual screenshot review

The exact prior 2b13a4e candidate achieved 707px standard, 569px app-200% and
280px narrow board widths; all six controls had 44px standard / 88px scaled
heights. The 200% screenshot still showed a lone scale action on the second
row. A source-only successor shall render six compact vector/percent controls,
all with individual meaningful native semantic names and built-in click
activation on exactly one focusable 44 logical-point target. Contrast remains
an explicitly checked native control; hover help is available. Keep physical
keyboard/AT/pointer activation and visible focus independently tested.
The full live status remains semantic even when idle/orientation prose is
shortened visually; meaningful failures/selections stay visible. Retain dark
defining piece edges and derive a wider contrasting white halo underneath
each edge on black tiles without changing the embedded originals. Remove
only duplicate promotion instruction. No dependency change or production
adoption. Require actual one-row geometry at 730×800/100%, 760×850/200% and
360×420/100% with all six targets in view; >=650px board at 200% and >=320px
at narrow. Recheck every prior native gate and exact artifact identity.

### Owner-selected direction and contrast/latency qualification

The owner's actual 2027-01-02 Mac review selects egui as the intended native board adapter, with the GPUI alternative retained as experimental comparison/upstream diagnostic only. Owner-observed VoiceOver speech and perceived responsiveness outweigh earlier automated tree flags. Native speech, keyboard semantics, contrast and real presentation latency remain release gates; no automatic integration or publication.

Implement the shared prototype-only monochrome palette and non-filled high-contrast markers from our original geometry, independent of model or toolkit. Preserve the normal theme, exact model events, focus and artwork license. Require all four piece/tile combinations, actual owner-device visual/AT review, responsive and 200% rendered evidence. Use the matched physical-frame test plan and constrained optional reduced-motion policy documented in `docs/research/monochrome-and-interaction-latency.md`; no timed animation is claimed or introduced by this contrast proposal.
