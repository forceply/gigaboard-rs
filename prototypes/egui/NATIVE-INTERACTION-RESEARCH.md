# Native egui follow-up (experimental)

The previous 1777cf8 candidate has passing headless AccessKit semantics,
render screenshots and a native startup smoke, not real native OS pointer,
keyboard, drag, or platform accessibility qualification. This follow-up
retains all prior gates and adds a new actual native X11/AT-SPI interaction
step to the existing public Linux evidence job, and Windows ARM fmt,
Clippy, test and release build alongside the existing native matrix.

The demo's opt-in `--audit` entry point produces state-change receipts from
the actual shared Board96 model and BoardWidget, not an injected move API.
Its `--fen` option accepts the same synthetic promotion starting position
as GPUI. No chess rule, identity, or backend was replaced. The actual
native demo adds the same explicit text zoom control, with eframe's local
zoom rather than an OS accessibility preference. Existing headless tests
and `--smoke` are unchanged. No native result is claimed until hosted.

The Python harness runs only under a disposable Xvfb/private D-Bus
session. Actual AT-SPI same-PID and titled window must be uniquely selected,
and all 64 semantic accessible squares with names, geometry and focus
actions must be present. Screenshots must contain nonblank pixels and the
expected actual standard board colors. Selection without keyboard focus,
AT focus/click, roving keyboard e2e4, one Tab stop/re-entry, real pointer
drag e7e5, undo/redo, flip, high contrast, 200% geometry, explicit Queen
promotion and Escape/dialog focus isolation are independently exercised.
The exact expected endpoint Board96 digests are derived from the already
verified GPUI native 53117639868 receipts for the same shared model/fixtures,
not inferred from screenshots. These tests deliberately fail if actual
native accessibility or input differs from headless evidence. Native
window-local coordinates are used for real pointer commands; actual
SCREEN versus WINDOW coordinates are recorded as a separate contract,
including an explicit alias flag, not silently interpreted as passing.
No Mac VoiceOver, Windows UIA/JAWS listening, or physical display result
is asserted.

## Reproducible matched native timing (next comparative gate)

The current old GPUI 48ms later-frame callbacks and egui 0.098ms headless
layout cannot be compared. The following method is a specified engineering
gate, not a measured result:

1. Pin both immutable prototype SHAs, common GigaChess/Board96 source and
   exact release flags; publish compiler/OS/CPU/GPU/software-renderer,
   toolkit dependency identities and executable/lock hashes. Build both
   in one dedicated host job with no concurrent benchmark activity.
2. Match the viewport/physical DPI and actual effective board pixel size,
   not just nominal window width; test 1 board first with a 512px square
   board and record real 64-cell native extents. For multi-board density,
   author a common fixed 1/8/16 fixture mode in each adapter and keep
   total visible pixels, state, piece SVG and equal board arrangement
   constant. Do not claim those multi-board native measurements until
   both fixture modes actually exist. Cold startup requires identical
   initial viewport/board fixture before launch; a window resized later
   is a distinct lane.
3. One process at a time, alternate paired ABBA/BAAB order in at least
   four blocks on the same host; one warm-up window then 10 warm-up
   transactions and 100 actual select E2 / move E4 / undo transactions
   per toolkit/block. Drive native X11 with real pointer commands
   against verified native semantic square centers and existing native
   Undo button; verify actual selected state plus exact START/E4/START
   Board96 digests. Check legal target pixel appearance, changed piece
   and restored board pixels independently; no invocation of pure
   model methods by the timing driver. Reject tests with missing or
   ambiguous AX window, wrong output, mismatched viewport, or hidden/blank
   screenshots instead of timing an inconsistent contract.
4. Use the *same* external visible-frame capture method for both,
   e.g. X11 image capture of the exact board rectangle, after a stable
   pointer pre-position and stable reference frame. Start monotonic
   timing before the same native input dispatch, stop at the first
   captured verified changed pixels AND confirmed actual state/hashes.
   Capture polling granularity, driver overhead and no-operation
   capture calibration are recorded, never subtracted without a paired
   control. This measures external observed native response on the
   virtual display, including scheduling and capture. It is not
   physical monitor presentation, nor an in-process renderer callback.
   Keep raw per-action timestamps and timeout/failure receipts.
5. Cold process start to first verified visible complete board and
   semantic readiness (10 alternating independent launches; distinguish
   first cold launch from warmed OS cache); warm native interactions
   separate. Record actual process RSS/peak RSS and idle CPU over
   matched 30s no-interaction window, binary size and runtime dependency
   closure separately. Do not mix headless layout scaling, pure shared
   model timings, window startup, and actual native interaction.
6. Report individual select/move/undo distributions (p50, p95, p99),
   paired block estimates and uncertainty, raw samples and exact
   parity. No winner claim from different host/job/capture method,
   frame-rate quantization, or one branch's incomparable timing.
   Mac and Windows actual manual screen-reader testing is a distinct
   acceptance gate.

This method is designed to be shared by both adapters once the actual
native interactions have qualified; no new timing campaign was started
by this source-only change.

## Actual modal focus defect and narrow successor

Run 53121091135 at a6e0e0d passed actual standard keyboard, pointer,
AT focus/click, exact E4/E5, Tab reentry, undo/redo, orientation, contrast
and 200% native tests. The actual modal Escape stage failed: the event log
shows the position digest preserved and selection cleared, followed by
`navigation_active=false` without a focused accessible board square.

The exact MIT/Apache-2.0 egui 0.38.1 registry source (checksum
`45edb9465240e7d8b3837bacfeb690bce8bf9d8a63a02de7e6c1f8ae7285db26`)
explains the failure: `Memory::top_modal_layer` is the preceding pass's
layer, updated at `Focus::end_pass` (memory/mod.rs). While a previous
modal still blocks the board, `Context::create_widget` calls
`ignore_focus` for a widget behind it (context.rs:1544–1564).
The adapter used to clear its pending restore immediately after
`request_focus`, without observing this block or later confirmation.

The scoped successor defers for the adapter's own closed modal only,
requests repaint until that previous layer has cleared, and confirms
focus after the actual cell traversal. The pending operation is bounded
to three passes and cancels for unrelated modal/window-focus loss,
pointer/Tab/Escape or new explicit assistive-technology focus requests.
Cancellation restores the originating pawn; confirmation restores the
new piece. Pointer-only promotion never enters keyboard navigation.
Existing native tests retain exact Board96 parity and now require exact
A7 source/A8 target accessibility focus, not just any focused square.
Two new headless tests exercise both explicit keyboard restoration
and pointer-only cancellation. No actual successor test result yet.
