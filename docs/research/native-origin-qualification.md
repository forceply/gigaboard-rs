# Native X11 origin qualification (research)

The persistent input pilot reproduced GPUI's all-zero screen origin and egui's stale origin after a real window move in **bare Xvfb**, not a desktop session. See [pilot2 evidence](https://github.com/forceply/gigaboard-rs/actions/runs/53133328147/artifacts/18400250518).

## Source evidence and hypotheses

- GPUI's exact published gpui-pre-linux 0.3.15 does not initialize or update AccessKit root bounds (unused hook). Frame-relative configure events and decorations invalidate a naive origin fix. [Upstream #203](https://github.com/zed-industries/gpui/issues/203) independently reports the same issue on a managed desktop. [Open PR1265](https://github.com/zed-industries/gpui/pull/1265) proposes a fix on a newer GPUI tree; attribution and exact backport differences are in the research overlay NOTICE. Do not claim upstream author tests as independent qualification.
- In exact winit 0.30.13 X11 event_processor.rs:625–686, only synthetic ConfigureNotify can produce Moved. egui passes events normally to accesskit_winit 0.34.3, whose Unix adapter updates root bounds on movement/resize events. winit directly translates client origin for app viewport reads, explaining differing geometry. Bare X11 direct move may lack a WM-generated synthetic event. [Winit #4443](https://github.com/rust-windowing/winit/issues/4443) describes a distinct managed move+resize issue with the same guard. Need actual managed evidence before classifying a desktop defect.

## Bounded matrix

Single research-only Ubuntu24.04 x64 CI run. Original adapter SHAs and lock IDs verified, exact registry archives SHA-pinned, unchanged graph verified after the sole experiment-local path replacement. Rust1.100.1 same release flags. GPUI baseline and one exact narrow patch, egui with event-log-only overlay. 3 release compile lanes (GPUI target reused only for its changed dependency); no live code or production dependencies change.

Each witness: bare Xvfb versus real reparenting Openbox, actual scale 1 and 2. Initial, move, resize, move, combined move/resize via one native ConfigureWindow call or legitimate EWMH request to the WM (never inject a fake ConfigureNotify). Capture actual XTranslateCoordinates client origin/size, actual reparent/WM identity, raw configure events, AccessKit-admitted Moved/Resized logs for egui, actual frame and click counts, local/screen extents and delay/repaint. Baseline failures are observations; all patched GPUI coordinates must pass. The original actual GPUI board native interaction regression still runs on the patched binary (unchanged test, pointer/drag/promotion/undo and Board96 semantics). No speed comparison or toolkit selection.

Separate native owner-coordinated VoiceOver/AX and Windows ARM JAWS/UIA tests required, as are actual visual low-vision/zoom and physical/focus checks; compiled targets and Xvfb AT-SPI are not screen-reader speech or physical desktop proof.

## Lock-only repair after the first hosted attempt

Run 53139606170 (18e1fd131e24df402ec684eef70f5b2650c62332) failed before
origin observations. The old validator correctly stopped the unexpected lock
graph delta, but saved the overlay lock only after validation.

An independent exact Cargo/rustc 1.100.1 reproduction of the old offline
update with checksum-pinned registry archive and the same GPUI source lock
(181974767655c8f9be258342fe3ba6b9be113bed) reproduced six unrelated edge
changes despite the unchanged package inventory (810 entries): five
windows-sys 0.61.2 to 0.52.0 edges (errno 0.3.15, quinn-udp 0.5.16, rustix
1.1.6, tempfile 3.27.0, winapi-util 0.1.11), and serde-saphyr 1.3.0's base64
0.23.1 to 0.22.1 edge. This is genuine graph drift, not equivalent identity
formatting. The strict validator still rejects that after-lock (SHA256
3f6bcc4d2e993b44bf2a15feefb8eff59350638fbc8eac828e003078f2211ba4).

The replacement method removes only the exact verified registry source and
archive checksum of the single overlay identity; it preserves every other
lock record. Cargo 1.100.1 must independently accept the result using
`metadata --offline --locked --filter-platform x86_64-unknown-linux-gnu`
and the lock must remain byte-for-byte unchanged. The actual native-target
resolved package IDs, feature sets and dependency-kind records must also
match, normalizing solely the exact overlay identity and ordering of
set-like Cargo metadata lists. Both isolated experiments passed locked
offline fetch and metadata checks: GPUI 810 lock records, 573 resolved
nodes and 1,721 dependency records; egui 432 lock records, 312 resolved
nodes and 857 dependency records. The candidate saves raw locks and
structured lock delta evidence before Cargo admission, then saves the
post-admission lock comparison and resolved graph digest. Fourteen positive
and negative regression controls passed, including wrong target version,
checksum, transitive edge, non-overlay source, feature and target edge
changes. These are lock-only observations; actual native build and
managed/bare accessibility observations remain unqualified.

## Hosted native run 53246767999

Both exact graph gates, builds and the original patched GPUI chessboard
interaction test passed (17 actual checks, including 64 accessible squares,
keyboard, drag, promotion, 200% and narrow geometry). The origin matrix
stopped during the first managed session, before toolkit startup: Openbox
reported that it failed to open the display from DISPLAY. GPUI origin
observations and managed desktop verdicts therefore remain unavailable.
Both completed bare egui sessions (scale 1 and 2) recorded 28/35 correct
samples each: the second pure move changed the actual client origin from
100,80 to 310,220, but all seven AT-SPI samples stayed at 100,80, including
after the actual pointer/click and repaint. The observed native AccessKit
event log had no move or resize event for that action. The combined
move/resize corrected the origin. This confirms bare-X11 origin staleness;
it does not establish an egui defect on a managed desktop.

The next bounded harness correction waits for authenticated X connectivity
before starting Openbox and independently retains all 12 lane exit codes,
preflight logs and reports, rather than losing subsequent observations when
one lane fails. Distinct disposable display-number starting points avoid
immediate reuse. The aggregate remains fail-closed for every missing,
failed or incomplete observation and every failed patched-GPUI contract.
The witness's actual WM identity, reparenting, physical coordinate and
interaction assertions are unchanged. No X authentication is disabled.
