# Native X11 origin qualification (research)

The persistent input pilot reproduced GPUI's all-zero screen origin and egui's stale origin after a real window move in **bare Xvfb**, not a desktop session. See [pilot2 evidence](https://github.com/forceply/gigaboard-rs/actions/runs/53133328147/artifacts/18400250518).

## Source evidence and hypotheses

- GPUI's exact published gpui-pre-linux 0.3.15 does not initialize or update AccessKit root bounds (unused hook). Frame-relative configure events and decorations invalidate a naive origin fix. [Upstream #203](https://github.com/zed-industries/gpui/issues/203) independently reports the same issue on a managed desktop. [Open PR1265](https://github.com/zed-industries/gpui/pull/1265) proposes a fix on a newer GPUI tree; attribution and exact backport differences are in the research overlay NOTICE. Do not claim upstream author tests as independent qualification.
- In exact winit 0.30.13 X11 event_processor.rs:625–686, only synthetic ConfigureNotify can produce Moved. egui passes events normally to accesskit_winit 0.34.3, whose Unix adapter updates root bounds on movement/resize events. winit directly translates client origin for app viewport reads, explaining differing geometry. Bare X11 direct move may lack a WM-generated synthetic event. [Winit #4443](https://github.com/rust-windowing/winit/issues/4443) describes a distinct managed move+resize issue with the same guard. Need actual managed evidence before classifying a desktop defect.

## Bounded matrix

Single research-only Ubuntu24.04 x64 CI run. Original adapter SHAs and lock IDs verified, exact registry archives SHA-pinned, unchanged graph verified after the sole experiment-local path replacement. Rust1.100.1 same release flags. GPUI baseline and one exact narrow patch, egui with event-log-only overlay. 3 release compile lanes (GPUI target reused only for its changed dependency); no live code or production dependencies change.

Each witness: bare Xvfb versus real reparenting Openbox, actual scale 1 and 2. Initial, move, resize, move, combined move/resize via one native ConfigureWindow call or legitimate EWMH request to the WM (never inject a fake ConfigureNotify). Capture actual XTranslateCoordinates client origin/size, actual reparent/WM identity, raw configure events, AccessKit-admitted Moved/Resized logs for egui, actual frame and click counts, local/screen extents and delay/repaint. Baseline failures are observations; all patched GPUI coordinates must pass. The original actual GPUI board native interaction regression still runs on the patched binary (unchanged test, pointer/drag/promotion/undo and Board96 semantics). No speed comparison or toolkit selection.

Separate native owner-coordinated VoiceOver/AX and Windows ARM JAWS/UIA tests required, as are actual visual low-vision/zoom and physical/focus checks; compiled targets and Xvfb AT-SPI are not screen-reader speech or physical desktop proof.
