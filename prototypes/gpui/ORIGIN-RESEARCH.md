# Experimental layout and native coordinate follow-up

The exact prior public GPUI run 53117639868 (candidate c210bc0) proves
native X11 pointer/keyboard/AT-SPI activation and the explicit platform
limitation: both fixtures returned SCREEN rectangles equal to WINDOW
rectangles even at X11 origin (272,150). This is not a screen-reader
qualification pass. The existing native pointer harness uses the verified
window-relative coordinates, without modifying the semantic tree.

The MIT/Apache-2.0 public registry dependency source supports a specific
hypothesis, not yet a demonstrated upstream fix. The pinned
`gpui-pre 0.3.15` (registry checksum
`933811cd383807da1024c6804f7edc070075d2459c36b2f6981e159f11407086`)
declares `PlatformWindow::a11y_update_window_bounds` in `src/platform.rs`;
no caller was found in the pinned GPUI pre/base/kit source. Its
`Window::bounds_changed` in `src/window.rs` does not invoke this hook.
The pinned `gpui-pre-linux 0.3.15` (checksum
`e91cb845a791ee8ce6b8b150eb2214eda5ccbf23b84367cc366422e2269754cb`)
X11 window implementation has the appropriate `set_root_window_bounds`
call in that hook, while `a11y_init` places the adapter without invoking
it. `accesskit_unix 0.24.2` and `accesskit_atspi_common 0.21.2` use the
root inner-window origin for SCREEN and zero for WINDOW (util.rs).
No dependency source is copied, patched, or vendored in this experiment.

After reviewed native qualification, execute a separate toolkit-only
example within an explicitly disposable Xvfb/private D-Bus session:

```sh
cargo +1.100.1 build --locked --release --example native_origin_witness
GB_TEST_DISPOSABLE_X11=1 GDK_BACKEND=x11 LIBGL_ALWAYS_SOFTWARE=1 NO_AT_BRIDGE=0 \
  xvfb-run -a -s '-screen 0 1440x1080x24' dbus-run-session -- \
  /usr/bin/python3 tests/native_origin_x11.py \
    target/release/examples/native_origin_witness origin-witness.json
```

The script requires actual separate nonzero positions, identical local
control rectangle, and records stable SCREEN/WINDOW observations. Status
`observed` means the experiment ran, not that screen coordinates are
correct; `screen_origin_contract` is the independent contract result.
A synthetic chess workaround is not proposed. If reproduced, qualify an
upstream initialization/move/resize origin-propagation correction in a
separate branch and toolkit-only test, subject to independent review.

No native run, framework selection, release or owner-device test is
claimed by this source-only follow-up.
