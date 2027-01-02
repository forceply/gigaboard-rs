# Experimental native desktop qualification: Windows UIA and macOS AX

## Evidence and scope

Linux receipt run 53249190049 (86df2dd732cbe0806b69ea6a328cee21a0607b49):
12 actual lanes, 420 accessibility geometry observations. GPUI baseline
0/140, exact research-only Linux origin patch 140/140 (zero pixel error),
egui 126/140 (70/70 in managed Openbox; pure second move stale in both bare
sessions). The patched GPUI native board also passed 17 original checks.
This is not evidence of VoiceOver, JAWS, NVDA, Wayland, physical magnifier
behavior or a Windows/macOS accessibility defect or fix.

At the time of review, upstream [GPUI #1265](https://github.com/zed-industries/gpui/pull/1265)
is OPEN/unmerged: proposed X11 window position accessibility fix; exact
research patch is independently derived for older gpui-pre-linux 0.3.15
and not an upstream release. [winit #4443](https://github.com/rust-windowing/winit/issues/4443)
is OPEN; its managed move+resize issue is distinct from our bare pure-move
observation. [GPUI #85](https://github.com/zed-industries/gpui/issues/85)
records the introduction of AccessKit Windows tree support, not our tested
Windows board behavior. Do not choose a toolkit or migrate published
dependencies based on these reports. Prefer accepted upstream fixes and
actual released packages; keep the Linux patch isolated unless a separate
tracked external mitigation is explicitly accepted.

## Next bounded experiment (source reviewed; hosted execution pending)

Use the exact public existing original adapter revisions, without the
Linux overlay on either platform:
- GPUI 67702e91d007efd68d70f973ea27ee291b8edc17, tree 68a34841a373e05c6665c529ca371b64341c84f6,
  lock Git blob 181974767655c8f9be258342fe3ba6b9be113bed.
- egui 858c9c786db9fd3cb1facc0165fadc47bf16cf63, tree 98e387bdb318bc2656a392aac483b690f8b70182,
  lock Git blob 3d9befade0d1a16b16d6ada6fc6cf261ead89dc4.
- Shared checked GigaChess model blob 7ec1d93c8a3ce60a939cf6c64341bcc2baa61b2a.
- Reuse the reviewed Rust 1.100.1 and release profile, locked builds. Record
  native host, arch, exact lock/adapter/model/executable checksums and OS
  DPI/backing scale. No new Rust dependencies, no binary publication.

Start with one Windows x64 and one macOS ARM public hosted job, sequential
two toolkit lanes per runner, 40-minute ceilings with existing disk guards.
Windows ARM follows only when x64 capability is established, using the
existing public runner label. Prefer actual native APIs over browser or
toolkit self-report. Only owned test application windows in disposable
runner sessions; no unrelated desktop enumeration retained. Explicit
GB_TEST_DISPOSABLE_DESKTOP=1 required. Stop if actual session unavailable.
Never grant accessibility/screen recording permission by editing system
databases, run elevated to evade policy, disable security, or assume trust.
Hosted job should distinguish compile, observed native behavior, environment
blocked, and failed. Blocked is never a pass or basis for package release.

## OS API and geometry plan

Windows external observer: Windows PowerShell + existing OS .NET UI Automation
assemblies. Verify the owned main HWND and actual PID via AutomationElement.FromHandle,
bound RawViewWalker traversal, actual Name, ControlType, focus/enabled/offscreen
and BoundingRectangle (physical screen coordinate space). Independent Win32
GetWindowRect under an explicit per-monitor-v2 thread DPI context. For
later actual movement/resize dispatch use documented SetWindowPos on the
owned HWND, record GetClientRect/ClientToScreen and unchanged window ID.
Use UIA InvokePattern where actually supported; real keyboard/drag only on
the positively verified foreground owned test window with documented SendInput.
Reference [UIA FromHandle](https://learn.microsoft.com/en-us/dotnet/api/system.windows.automation.automationelement.fromhandle),
[TreeWalker](https://learn.microsoft.com/en-us/dotnet/api/system.windows.automation.treewalker),
[SetThreadDpiAwarenessContext](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setthreaddpiawarenesscontext),
[GetWindowRect](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getwindowrect),
[SetWindowPos](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setwindowpos),
[SendInput](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput).

macOS independent Swift AX observer built with system SDK, no copied upstream
implementation. AXIsProcessTrusted must already be true; do not prompt,
edit TCC or use a different target's credentials. If no trust/GUI session,
report blocked. CGWindowListCopyWindowInfo independently identifies the
unique onscreen owned window number/bounds, AXUIElementCreateApplication
provides actual AX windows and children scoped to same PID. AXPosition/AXSize
are compared in documented screen points (do not treat Retina backing pixels
as points); report actual backing scale independently. For later
movement/resize use settable AXPosition/AXSize APIs only after trust; the
independent WindowServer geometry—not requested location—controls admission.
For physical input later use CGEvent only after positive owned-window
foreground and permission checks. No screen capture unless standard
authorization exists; if not, visual qualification remains unavailable.
Reference [AX trust](https://developer.apple.com/documentation/applicationservices/1460720-axisprocesstrusted),
[AXUIElement](https://developer.apple.com/documentation/applicationservices/axuielement_h),
[AX attribute access](https://developer.apple.com/documentation/applicationservices/1462085-axuielementcopyattributevalue),
[Quartz Window Services](https://developer.apple.com/documentation/coregraphics/quartz-window-services).

## Required evidence stages

1. Launch exact release binary with test fixture, bounded wait for one
   owned native window. Each external collector emits actual nodes only;
   64 unique labels and roles, correct start-position names and focus
   semantics must be evaluated before treating the tree as qualified.
   Preserve raw role mapping instead of assuming cross-platform role names.
2. Move the actual window (no resize), then read external native tree and
   independently observed window bounds again. Same PID/window, size,
   semantic names, roles and 64 cell dimensions; all coordinates track
   actual displacement within two units in that platform's coordinate space.
   Repeat move after resize, record every 0/.25/1/2s and after actual
   pointer/repaint sample. Pure movement controlled separately from resizing.
   Resize checks nonclipping/positive geometry and relative fit, not a
   fabricated equal offset from old dimensions.
3. Actual board interactions: one Tab entry, roving arrow focus, keyboard
   e2-e4, pointer drag d7-d5, selected-square semantics, undo/redo, flip,
   promotion and Escape return focus; compare audit Board96 exact golden
   endpoint hashes independently of the native tree. Check actual screenshots
   at normal, high contrast, 200% app text/board scale and narrow dimensions.
   OS DPI 100%/200% is a separate measurement, never inferred from app zoom.
4. Controlled native interaction with compatible screen reader and magnifier
   on authorized real devices remains separate; report any actual listening
   results only after real listening, never from accessibility tree evidence.

The preceding source-only checkpoint provided draft read-only collectors
`tools/native-desktop-qualification/probe_windows.ps1` and
`probe_macos.swift`, plus independent single pure-move validator with six
synthetic regression controls. Collectors are not compiled/executed in the
current Linux environment. Actual launch, move/resize/interaction driver,
platform role acceptance, screen capture and hosted workflow still require
the next reviewed stage, not a fabricated passing matrix. New source is
first-party MIT and uses only documented native APIs; no external code or
runtime dependency is included. The proposed workflow is not installed or
dispatched in this checkpoint.

## Hosted pilot candidate

The next source-only change implements the first bounded native runner
entry point. The workflow is trigger-scoped to the dedicated research branch
and workflow file, permissions contents:read, no tags, releases or binary
artifact uploads. Each native x64/ARM host is verified explicitly, uses
two sequential exact original adapter builds, and retains both independent
lane receipts. Native observer compilation/syntax admission occurs first.
Windows uses SetWindowPos with NOACTIVATE/NOZORDER and separate NOSIZE or
NOMOVE flags; macOS uses settable AXPosition/AXSize on the uniquely owned
AX window. The Python driver starts only its own exact binary, polls
independent observers, verifies two successive stable complete reports,
checks actual start-position pieces, 64 labels and geometry, requires
unchanged size and real origin displacement for pure move, then requires
a real size change and complete nonoverlapping in-window geometry.
Failed or blocked lanes fail aggregate qualification. It never sends
keyboard events, grants permission, or captures screenshots. The macOS
AX trust denial may prevent observation on public hosted runners; this is
recorded rather than bypassed. Full keyboard/drag/zoom/physical listening
remains the separately staged qualification. The current Linux environment
has no Swift or Windows PowerShell compiler; these native sources are
uncompiled and must pass the first actual runner step before any
observation is admitted. Thirteen synthetic controls pass locally for
geometry, environment authorization, process liveness and blocked state.

## Native interaction successor (source-only; approval pending)

The preceding actual desktop pilot 53252092220 passed both hosted platforms
with both original toolkit adapters. It measured 64 actual AXCell/DataItem
names in each of initial, translated and resized windows, with zero measured
coordinate translation error. Windows per-window DPI was 96; macOS backing
scale was not measured.

The next dedicated branch/workflow is separate from both completed origin
branches. It uses the same exact adapters and shared model, native x64
Windows / ARM macOS, with native PowerShell syntax / Swift compilation gates.
New source-only test wrappers dispatch real OS keyboard and drag events only
in an explicitly authorized disposable hosted desktop, after exact owned
PID/window and native foreground checks; coordinates are independently
observed native element centers. Windows verifies actual pointer hit HWND
ownership/ancestry and uses per-monitor V2 physical coordinates, SetCursorPos
and SendInput. macOS uses standard AX trust and existing post-event
authorization only, verifies real owned focused window and AX hit-test PID,
then uses CGEvent. A failed ownership/permission check stops dispatch. Key
or mouse release cleanup is scoped to an action already pressed. No TCC
changes, focus-stealing bypass or other desktop activity.

The fixture starts the exact app with --audit; independent external native
trees and fresh app native-ui-event audit records are jointly required
for Tab/arrow entry, keyboard e2-e4, one Tab exit/Shift-Tab reentry,
physical pointer drag d7-d5, undo twice/redo, and flip. The promotion
fixture separately requires native modal focus after six Tabs, Escape
returning to source without changing Board96, then explicit Queen
activation and restored target focus. The independent authored FEN corpus
is encoded via exact published GigaChess0.6.1, never replayed through either
adapter: known prior START/e4/queen hashes must match before admitting
the new d7-d5 and promotion-start golden fixtures. Every native observer
receipt, input exit/coordinates, and fresh audit step are retained.

This is a bounded second hosted pilot, not a release gate or complete
accessibility test. It records actual native accessibility focus/state
readbacks and actual app native-ui-event records; it does not subscribe
to asynchronous platform AX/UIA event notifications. Those, actual
keyboard/mouse magnifier behavior and screen-reader listening remain
separate qualification. No screen capture is attempted in this candidate
and no screen recording permission is requested; visual screenshot and
200% OS/native-DPI qualification remain unmeasured. Windows ARM is a
separate capability lane after the x64/macOS interaction outcome.
Host permission denial remains blocked, not a toolkit failure or pass.
Native PowerShell/C#/Swift source cannot be compiled on this Linux review
host; the actual hosted compile/parse gate is mandatory. Thirteen prior
geometry/process controls and the new source-only interaction controls
must not be mistaken for actual native input evidence.
