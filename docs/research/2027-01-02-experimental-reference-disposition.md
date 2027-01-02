# Experimental Rust board reference disposition — 2027-01-02

This is a bounded research direction, not production adoption. Reference base
`858c9c786db9fd3cb1facc0165fadc47bf16cf63` (egui/eframe 0.38.1; SVG, WGPU,
AccessKit, X11/Wayland) and GPUI correction
`652e6dd97b41b63515e435e7c19f43ebb53244ff` (GPUI Kit 0.12.0 / GPUI-pre 0.3.15).
Both use the same checked GigaChess 0.6.1 shared Board96 model and original
MIT board SVGs. Preserve both adapters and independent licenses. No dependency
or original artwork changes in the source-only polish candidate.

## Actual prior evidence

- Linux [egui native original](https://github.com/forceply/gigaboard-rs/actions/runs/53123597980),
  artifact 18395338928 SHA-256
  `7994fa5f172aff3d962f60e54031699bc049452644071e929609d8684096df55`.
  Actual standard, focus, promotion, contrast, 200% screenshots; no narrow
  screenshot in that archive. Standard board 657px wide at 730px window;
  200% board approximately 469px at 760×850. Small muted coordinates/status
  and legal targets were visually weak. Centered promotion overlay preserved
  board size. No physical screen-reader/magnification claims.
- Linux [origin matrix](https://github.com/forceply/gigaboard-rs/actions/runs/53249190049):
  egui managed 70/70 and bare X11 56/70; the bare second pure move left
  stale coordinates. GPUI original 0/140; distinct experimental origin
  overlay 140/140. Do not claim those overlays are in released dependencies
  or in the later activation correction.
- [Native desktop origin](https://github.com/forceply/gigaboard-rs/actions/runs/53252092220):
  actual macOS ARM and Windows x64, both adapters, 64 cells per scene,
  initial/move/resize, all zero measured coordinate discrepancy. Mac AX trust
  was already available; Windows actual DPI96. No images, input, Retina
  scale measurement, OS magnifier or speech qualification.
- [Native interaction](https://github.com/forceply/gigaboard-rs/actions/runs/53254619471):
  egui all seven groups passed on Mac ARM and Windows x64; 46 and 52
  respectively actual guarded OS input dispatches. GPUI original Mac
  foreground activation blocked before input; original Windows duplicate
  keyboard activation reproduced. Neither job as a whole passed.
- [Corrected GPUI activation](https://github.com/forceply/gigaboard-rs/actions/runs/53257906548):
  Linux 19/19 actual checks passed; Windows ordinary board workflows passed
  but a fresh promotion fixture did not establish native cell/control focus
  after twelve actual Tabs. This is an observed keyboard-entry block, not
  proof of promotion logic failure. Linux screenshot artifact 18448998793
  SHA-256 `9f1e9769c5772e679ca1c12b2aa721160822ed254d0443a84645fcc4cdec8a20`.
  Actual standard and focus shots show larger coordinates, clearly visible
  targets and distinct blue focus; 200% board 592px at 760×850, black-white
  high contrast. The inline promotion panel changed board geometry.
  No native Mac/Win screenshots or speech evidence.

Both toolkits therefore remain experimental. Choose egui for next reference
iteration because of independently observed interaction reliability; retain
GPUI host adapter as alternate. PlyBridge currently uses GPUI Kit 0.12.0;
embedding egui/eframe inside that retained tree would require explicit
renderer, event, focus and accessibility bridge/requalification. A separate
window is not equivalent UX. No framework change in PlyBridge/BlindBase
or NVChess. No comparable rendering performance winner established.

## Source-only polish / acceptance plan

New visual contracts: larger strongly contrasting coordinate corner labels,
two-tone legal target dots/capture rings, true black/white contrast tiles,
a solid inset selection border separate from double keyboard focus, and
white silhouette outline for pieces on black tiles. Outlined variants are
derived in memory from original MIT SVGs, modifying only the original edge
stroke; original art/license and nominal shared library stay intact. Keep
native status live and labels unchanged; remove only redundant visual demo
heading, use naturally sized minimum 44×44 logical-point toolbar targets,
reserve actual status text instead of fixed enlarged footer. Existing modal
position/focus routing and Board96 semantics unchanged.

Source-only checks do not establish actual pixels or compile compatibility.
Before admitting this revision: exact locked core/egui test and Clippy suite,
all original native X11 checks plus strengthened black/white pixel checks,
every toolbar target and 64-cell bounds at native app 100%, 200% and narrow
360×420, >=500px board at 760×850 / app 200% (prior 469px), same promotion
board geometry after Escape, fresh actual screenshot critique for focus,
capture, pieces, promotion, contrast and 200%. Keep standard focus absent
for pointer-only input and explicit checked move/promotion/undo/redo parity.
No test thresholds are waived. Review dark/light and all relevant native
platforms before admission; real Mac VoiceOver listening and full-screen
zoom/Retina, Windows JAWS/NVDA/UIA actual speech and magnifier/200% OS DPI,
Windows ARM, Linux Orca/Wayland remain explicitly unqualified. No new CI
or publication authorized by this source-only revision.

## Qualified first visual refinement and bounded follow-up

Exact 2b13a4efe41e7ac032ac3d7c56ad7e143081b223 / tree
0e79120a3d6a1002af6f1dbc3e131f74898488fd passed all ten natural PR jobs
([egui 53261756563](https://github.com/forceply/gigaboard-rs/actions/runs/53261756563),
[shared 53261756507](https://github.com/forceply/gigaboard-rs/actions/runs/53261756507)).
Native artifact 18450747560 SHA-256
`6a04cb9d8895fff55d46fef5e4213658afdbe135a7b32b6bad3a9b95c09966d6`,
tested merge 8c78c20beaf153eb1138256ab147da2861b74acb tree exact above.
Actual all64 cell geometry at 730×800 board 707, 760×850 app-200% board 569,
360×420 board 280. Six controls each height44px standard/narrow and88px
at app-200%, exact black/white tile samples, pointer focus 0 vs keyboard
960 indicator pixels, native e2e4, drag e7e5, one-tab-stop, undo/redo,
flip, inert modal, Escape restores pawn with unchanged geometry, Queen
exact Board96. New screenshot critique: lone scale button at app-200%
wastes an entire row; standard toolbar labels small despite good targets;
narrow layout similarly wraps. White pieces on black tiles lost defining
dark edges after replacement with white silhouette. Visually short idle/
orientation status and a less repetitive modal heading are desirable.

Prepare a separate compact successor with six painter icons/percent controls
using one egui clickable/focusable response and WidgetInfo per target; verified
exact egui 0.38.1 upstream `Context` maps focused Enter/Space and AccessKit
Click requests to fake primary click, and `Response::widget_info` exposes
label, role, bounds, focus/click actions, checkbox checked state. No parallel
manual key handler or duplicate widget-info calls. Draw vector icons, not
font-dependent glyphs. Tooltip labels and native names remain identical.
Retain actual status semantics via distinct visual text, remove duplicate
promotion instruction, and add an outer white halo *under* each original
dark edge via a bounded transformation of immutable admitted SVG elements.
Tests recover each of twelve original SVGs byte-for-byte by removing only
the inserted halo style/elements. Actual native narrow/200% board threshold
and single-row controls strengthened; test physical Enter and Space plus
pointer exactly-one toolbar flip activation and native contrast checked state.
No new source-only successor runtime, real native speech, Retina/OS zoom,
Windows ARM interaction or production qualification claimed.
