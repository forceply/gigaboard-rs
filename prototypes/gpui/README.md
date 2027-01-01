# GPUI native board comparison (experimental, not a product)

Independent non-publishing prototype against the common GigaBoard RS model.
GPUI Kit baseline **0.12.0**, not a recommendation or proof of compatibility
with future versions. No embedded webview, duplicate chess rules, PGN parser,
app integration, or release. The original shared Giga Diagram SVGs and MIT
notice are unchanged. GPUI's native monochrome SVG element is unsuitable for
the colored pieces; this adapter caches the toolkit's full-color SVG rasterizer
output. Its derived high-contrast black outline changes only the edge stroke,
not SVG geometry; original artwork and provenance remain with shared assets.

## Run and test

From this directory, with the common core and assets in the parent checkout:

```sh
cargo test --locked
cargo clippy --locked --all-targets -- -D warnings
cargo run --release --locked
cargo run --release --locked -- --fen '7k/P7/8/8/8/8/8/7K w - - 0 1'
cargo run --release --locked -- --frame-probe
```

The standalone experimental dependency lock pins the registry GigaChess 0.6.1
and GPUI Kit 0.12.0 graph independently. The complete lock contains optional
and multi-platform packages; it is not a claim that all are linked. Actual
target-specific notices and source inventory must be audited before any
executable distribution. Neither the CI nor this experiment uploads binaries. Actual Linux GUI qualification
requires the usual GPUI system development dependencies, Xvfb, AT-SPI,
python3-gi, xdotool, Python Pillow and ImageMagick. Run only in a disposable session:

```sh
GB_TEST_DISPOSABLE_X11=1 dbus-run-session -- xvfb-run -a -s '-screen 0 1440x1080x24' \
  /usr/bin/python3 tests/native_x11.py target/release/gigaboard-rs-gpui-prototype evidence
```

The harness invokes actual native AT-SPI cell action, keyboard, mouse drag,
promotion and flip/contrast/200% controls; preserves actual screenshot,
geometry, focus and board hash receipts. No screenshot or benchmark is claimed
until this runs. Native VoiceOver, NVDA/JAWS and Orca listening remain separate
physical-device qualification. Do not run this harness in an existing user's
desktop session.

A synthetic frame probe uses common starting position, explicit selection
e2, move e2e4, exact Board96, then undo/Board96 for 10 warmup and 100 measured
cycles, each action in a distinct native render callback. It records separate
model+Board96 time and action-to-later-native-frame-callback-after-observed-view-render
time, requiring an actual new view render serial and exact endpoint before
admitting percentiles. The pinned GPUI native scheduler calls queued
next-frame callbacks before the upcoming draw, so this interval includes
frame scheduling; it is not pure paint time. The initial callback may
precede first render and is retried at most three times before rejection. This is
**not physical frame presentation, OS input latency, a multi-board benchmark,
startup-to-visible timing, RSS, or an established superiority claim**. Match
host/backend/viewport/work and phase definitions before comparing adapters.
The separate `--audit` switch emits local synthetic interaction receipts (hash,
focus, selection, promotion, turn), disabled by default.
