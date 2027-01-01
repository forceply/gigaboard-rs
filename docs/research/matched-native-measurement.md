# Matched actual native single-board measurement candidate

**Source-only research, not executed.** This neutral optional harness is
independent of the prototype branches. Do not merge, run hosted jobs,
manufacture benchmark results or choose a toolkit merely from this
source. No user-machine foreground actions.

Both qualified prototypes passed real native Linux checks on immutable
GPUI 67702e91 (adapter workflow 53120581466) and egui 858c9c78
(adapter workflow 53123597980). Actual shared Board96 START/E4 endpoints
are identical. Their old later-frame callback and headless results were
not equivalent. The toolkit-only GPUI two-origin witness observed the
real SCREEN-coordinate defect, whereas egui's native test window happened
to be at (0,0), inconclusive for global origin.

## Scope and qualification

The harness pins both exact source/tree/lock/shared-model blobs from
public hosted receipts. Build the two exact published-source release
executables independently on one host with identical Rust compiler
(1.100.1 is available to both declared minimums), target and release flags,
record both Cargo.lock and full dependency graph hashes plus actual binary
SHA. Supply a provenance JSON per binary, with keys `source`, `tree`,
`lock_git_blob`, `shared_model_git_blob`, `compiler` (full rustc -Vv),
`target`, `profile: "release"`, `build_flags` (same exact flags),
`dependency_graph_sha256` and `binary_sha256`. The harness verifies those
identities and same compiler/target/flags; the future build workflow must
itself establish source-to-binary provenance before supplying the JSON.

Pilot only after review: explicitly disposable Xvfb/private D-Bus,
software renderer and no other benchmark processes, same-host sequential
executables. For example (paths are placeholders to actual independently
built exact binaries and manifests; this is not an existing command
receipt):

```sh
GB_TEST_DISPOSABLE_X11=1 GDK_BACKEND=x11 LIBGL_ALWAYS_SOFTWARE=1 NO_AT_BRIDGE=0 \
  xvfb-run -a -s '-screen 0 1440x1080x24' dbus-run-session -- \
  /usr/bin/python3 tools/native_board_benchmark.py \
    --gpui /exact/gpui --gpui-provenance /exact/gpui.json \
    --egui /exact/egui --egui-provenance /exact/egui.json \
    --output fresh-pilot --warmups 1 --iterations 3 --idle 1
```

Use full defaults only if the pilot proves identical checked positions,
actual captured pixels, geometry and bounded runtime. Four paired blocks
ABBA/BAAB, 10 warmups and 100 measured transactions per adapter/block,
one process at a time. True 512px board area (±1px from actual 64 cell
bounds), common nonzero X11 position and same host. Outer viewport is
recorded and may differ to fit board pixels; this is a matched **board
interaction** workflow including each demo's existing chrome, not a
claim of identical whole-application layout. Refuse the measurement if
actual board size, position, or square geometry changes during a measured
transaction. If one prototype cannot achieve the stable matched size,
prepare separate fixed-size demo fixtures and qualify those; do not
weaken the constraint.

Each transaction uses actual OS pointer selection E2, move E4, and
native Undo control; no injected model operation. Pointer preposition
and stable starting board pixels are established outside the timing
window. Same X11 raw RGB capture of the exact board region for each
toolkit, ROI-specific changed pixels (E3 for selection, E2 and E4 for
move/undo) plus exact independently observed Board96/selection state.
Timing includes real input dispatch, scheduling, capture overhead and
state observation; poll intervals, raw observations and 20 no-op capture
samples per session are retained, not subtracted. Geometry stabilization
and confirmation occur outside timed intervals. First measured comparison
per action/session retains genuine before/after PNGs. Initial A3/A4
expected pixels independently checked. Timeout, invalid state, wrong
size or ambiguous accessibility/window provenance fails closed.
The harness also moves each native window to two distinct nonzero X11
positions and records actual native SCREEN/WINDOW extents and origin
contract independently of pointer timing.

Report raw per-action samples, p50/p95/p99, paired block medians and
ratios, resource sample RSS/peak RSS and 30s idle CPU from actual
process. Capture interval and raw distributions determine meaningful
resolution. Build provenance and full graph, renderer and host context
must be retained with results. A separately observed startup to visible
board is retained per adapter **unmatched** initial viewport, not a cold
startup comparison. Fair cold timing requires common initial viewport
fixture before launch. 8/16-board native scale requires a shared visible
fixture in both adapters and exact equal output/board count; old headless
or callback-only numbers cannot substitute. This remains a virtual X11
external observation, not GPU-only latency or physical presentation.

Mac VoiceOver and Windows ARM JAWS actual informed physical testing
remain separate acceptance, with owner-chosen availability and no live
foreground/profile changes. No framework selection is made here.

## Pilot 1 receipt and bounded persistent pilot 2

Public pilot 53127931194, exact dca8fb63b4d4d7dfe7babb9d2f3e479cdac8e6e9,
artifact 18397706313 SHA-256
`ea16bbb741f05a8a109777660ab539efb22467055c429e53dd12f4357fcbb905`.
Independently verified 96 valid actual actions, 72 measured (12 per action
and toolkit), all 48 actual image proofs and RGB hashes, matched 512px
board area, exact Board96 and stable geometry. However its xdotool
subprocess dispatch alone was about 102 ms and ImageMagick capture
calibration about 12.3/12.6 ms. Every action succeeded at the first
capture; the 115–116 ms observed numbers cannot rank actual UI response.
The first pilot is a method/correctness proof, not a speed comparison.
Its observed GPUI RSS median 212702 KiB versus egui 157092 KiB is a
specific process/host sample, not a general toolkit memory ranking.
One-second idle sampling gave all zero tick deltas; not useful evidence
of a real idle difference.

Four actual egui nonzero-origin observations repeated the same pattern:
correct SCREEN offset (120,90) at first X11 origin, **stale (120,90)**
at moved origin (320,210). GPUI SCREEN always equaled WINDOW. These are
separate native geometry defects, not board-local input defects.
The existing X11-local pointer tests preserve input correctness while
reporting the independent origin contract.

Second pilot changes only the research instrumentation, not either
qualified adapter or chess model. One persistent Python Xlib connection
for XTest and XGetImage replaces the timed click and per-capture process
spawn. Use Ubuntu Noble package `python3-xlib=0.33-2`, exact public
.deb SHA-256
`affdff5765d5ea3f1824a46bf83cb07666e8f0b94a90deea240c02a6083657c9`;
version and checksum independently verified from the public package.
This is external LGPL test tooling, not incorporated into any Rust
library or distributed product. Public Ubuntu package metadata:
https://packages.ubuntu.com/noble/python3-xlib . X11 protocol/API
reference: https://xorg.freedesktop.org/releases/current/doc/libX11/libX11/libX11.html .
The exact package exposes the connection setup pixel formats, byte order,
depth/visual masks, XTEST input, flush/sync and XGetImage API; no external
implementation code copied.

The timed actual press and release use XTest with explicit 5 ms dwell.
Record monotonic press/request, X server acknowledgement, release
request/ack and every capture start/end, plus separate no-op XFlush/XSync
round-trip and XGetImage/normalization CPU and wall time. XSync only
acknowledges server request processing, not app redraw. Report total
external observation and release-request/ack-relative intervals;
never subtract the calibration or imply sub-frame visibility from
these values. Stable captured RGB is verified byte-for-byte against the
prior untimed ImageMagick reference on each session. Accept only
explicit checked 24/32-depth, 32bpp little-endian TrueColor layout; reject
other formats rather than guess. Same exact shared state, ROI thresholds,
verified pointer window, source and geometry checks, peer order, per-action
raw receipts/proof PNGs, resource samples and pilot count are retained.
The driver CPU measurement is separate from the app process; it excludes
X server CPU. Software Xvfb observations remain nonphysical.

The separate toolkit-only egui witness uses an original example with
one native Button and viewport/frame/click log; no chess model use.
The exact earlier egui adapter executable is built and sealed before the
sole reviewed example is temporarily overlaid into the disposable
checkout, with source, binary, lock and dependency-base provenance.
The example is subsequently removed and the checkout verified clean.
Independently capture both actual nonzero X11 origins (120,90 and
320,210), immediate/0.25/1/2 second AT-SPI SCREEN/WINDOW readings,
then after actual pointer motion and after explicit native click plus
confirmed subsequent repaint. Include actual app viewport outer/inner
rectangles, observed frame/click serials, and actual X11 geometry in
the receipt. This can distinguish delayed origin propagation from
staleness still present after redraw; it is not an upstream patch or
justification for inventing screen coordinates.

One natural isolated public research workflow, after independent review:
same exact qualified source/build provenance and one hosted Linux runner,
separate fresh disposable Xvfb/D-Bus sessions for the witness and matched
pilot. Still only 1 warmup/3 cycles/1s idle per block. No executable
artifact, publication, full comparison campaign, framework decision,
upstream contact, or real-device use. If the persistent input or RGB
verification fails, retain the failing receipt and stop.
