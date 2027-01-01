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
