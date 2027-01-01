# Measured board layout follow-up

The exact prior run 53117639868 shows the standard 900x780 status clipped
and a 760x850 200% board unnecessarily shrunk with empty space beneath.
The fixed guessed reserve cannot match the actual wrapped toolbar/status.

Use a fixed, actually laid-out toolbar and status, plus optional actual
promotion panel; the board is absolutely centered inside the measured
flexible remaining slot. The measured square size is quantized to the
largest whole-pixel square that fits, with a bounded 2048px board, and
deferred only on changed size. The small window's minimum board slot
can scroll if unavoidable. No cell identities, chess model, selection,
input semantics, modal behavior, or semantic grid are replaced.

GPUI Kit 0.12's component root WindowState::prepare
(`gpui-component-0.12.0/src/root.rs:770`) resets window rem to
the theme font, explaining why toggling window rem alone did not
reliably enlarge controls. Local explicit 16px/32px text and 40px/80px
button height avoid changing other windows or toolkit theme. Buttons
use the existing native Button role/focus/action and exact explicit
accessible names; their visible label is the same text.

Native tests now wait for a settled measured board before observing
pixels, verify normal and 200% status/control visibility and enlargement,
narrow 360x420 reflow, modal measured fit and restored slot, retaining
all prior actual pointer/drag/keyboard/AT-SPI/color/Board96/focus gates.
The earlier frame-callback timing starts only after observed measured
layout; this is still not physical presentation or an equivalent egui
benchmark. No native result is claimed for this source-only follow-up.
