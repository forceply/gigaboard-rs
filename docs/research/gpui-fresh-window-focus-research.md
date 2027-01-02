# GPUI fresh-window focus investigation (2027-01-02)

No production toolkit decision or upstream post. Preserve egui 419cd5c
(ten green jobs and actual compact board) as the experimental reference;
the GPUI adapter is the integration target for an existing GPUI host,
subject to independently demonstrated keyboard operability and native AT.
Both use the neutral checked GigaChess 0.6.1 / Board96 model. Do not embed
a second GUI event loop into PlyBridge or rewrite the app merely because
the independent reference uses egui.

## Actual failures, not hypotheses

Exact GPUI adapter 652e6dd97b41b63515e435e7c19f43ebb53244ff
in [53257906548](https://github.com/forceply/gigaboard-rs/actions/runs/53257906548):
Linux 19/19 actual board checks passed. Windows ordinary six groups passed,
including single physical Enter and Space activation, checked e2e4, drag,
Tab exit/re-entry, undo/redo, flip. Fresh separately launched promotion
fixture: independent actual UIA initial 64-cell board correct, foreground
activation and 12 native SendInput receipts returned success; all sampled
cell/control focus flags remained false and target audit retained only
initial state/layout. This locates the failure before the promotion modal,
not in promotion legality or Escape restoration. Existing observer omitted
Reset, so the first standard Tab can appear as no recorded focus; that
omission alone cannot explain all twelve promotion Tabs.

Exact pinned Apache-2.0 source inspection:
- gpui-pre-windows 0.3.15 archive SHA-256
  `b0613af77cece0b3ed9086a77a4f799010ff9f0ce2be32766e5eea738a7c1858`.
  `window.rs:815` toolkit activate path calls SetActiveWindow/SetFocus
  and simulates Alt before SetForegroundWindow. Do not copy or replay that
  behavior as a test workaround. `events.rs:800` WM_ACTIVATE updates
  AccessKit focus and clears modifier tracking; `platform.rs:1199`
  dispatches owned HWND keydowns. `events.rs:1553` reads native key state
  for modifiers; Tab is an immutable key. Foreground HWND success alone
  does not establish actual focused HWND or input delivery to GPUI.
- gpui-base 0.12.0 archive SHA-256
  `0296d93e971b951da67b429d718f38aee2779e14d0dd400fe40ee52e69475d90`.
  `root.rs:42` binds Tab/ShiftTab in Root context; `root.rs:205`
  observes unbound first Tab when no internal focus exists. No chess FEN
  difference in initial board focus (both square4) or toolbar setup.
- GPUI global X11 origin defect is separately reproduced and qualified
  at [53249190049](https://github.com/forceply/gigaboard-rs/actions/runs/53249190049):
  baseline0/140, exact Apache-2.0 registry-overlay backport140/140 and original
  board checks17/17. See existing origin qualification and full notice.
  [Upstream issue203](https://github.com/zed-industries/gpui/issues/203)
  and [PR1265](https://github.com/zed-industries/gpui/pull/1265) remain
  open/unmerged at this review. Prefer qualified upstream release; do not
  change an adapter's coordinate arithmetic or merge provisional dependency
  patch into a production consumer. Current origin evidence is Linux only.

A separate owner-authorized real native Mac review of existing exact binaries
confirmed GPUI first immediate AX read exposed titlebar only, a later
independent trusted AX read exposed 64 correctly named board cells and six
controls. Actual six toolbar Tab stops then E1, arrows, Enter select,
Space clear/reselect and checked e2e4 single transaction succeeded before
the owned window ceased being foreground; input guard stopped. No automatic
refocusing, no actual native speech or magnifier claim. Egui exact compact
candidate passed real Mac standard and fresh promotion keyboard/AX in the
same review. Real screenshots/evidence retained privately, not published.

## One bounded diagnostic, not a speculative runtime fix

Observe exact GPUI native Tab before/after dispatch using
`intercept_keystrokes` and `observe_keystrokes` with no focus changes,
propagation changes, manual activation, or other key observation.
Explicit --focus-trace requires --audit plus the existing disposable GitHub
fixture authorization. No trace in regular app invocation.

Retain independent GetGUIThreadInfo (target thread active/focus HWND,
root owner, flags) and modifier readbacks before/after OS input, actual
global UIA focused element's ownership, and native Reset role/name.
Do not send a key unless the exact owned foreground and keyboard-focus
HWND are verified. Never use unrelated focus labels, AttachThreadInput,
synthetic modifier cleanup, permission edits or automatic fallback click.
Retain failure, not a pass, when focus receipt absent/conflicting.

One public Windows x64 diagnostic job, no automatic expansion: same exact
adapter source/locked graph except audit-only trace, normal existing
compile/test/Clippy gates, explicit independent FEN oracle. Run original
standard→fresh promotion, and separately fresh promotion→standard, retain
both exit codes/logs; fail aggregate if either strict scenario fails.
The second order is a diagnostic contrast, not a retry/waiver. If the
first scenario receives no Tab at toolkit boundary despite owned actual
keyboard HWND, investigate upstream Win32 dispatch/window lifecycle; if
Tab arrives modified, diagnose actual modifier state; if unmodified but
no action/internal focus, investigate Root focus traversal; if internal
focus advances but global UIA does not, diagnose AccessKit focus publication.
Only a demonstrated owning-layer defect warrants a narrow upstream fix
and regression. Do not publish or post an upstream issue automatically.

Mac real device promotion/GPUI remaining controls, actual VoiceOver/JAWS
listening, screen magnification, Windows ARM physical input remain separate
owner-coordinated gates. No production accessibility claims.
