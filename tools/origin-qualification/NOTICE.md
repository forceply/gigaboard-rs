# Research-only overlays (not production dependencies)

Apache-2.0 patch contexts originate from exact registry archives
gpui-pre-linux 0.3.15 (Zed/GPUI; package metadata zed-rev a36d4850f3c087bfef8a3552e2e15d72d97efdf4) and
accesskit_winit 0.34.3 (Copyright 2022 The AccessKit Authors;
source 6d0a5fef47a2b4a4395b8689eb6db9d35874f7f8). Full Apache-2.0 text retained beside these diffs.
No new upstream implementation is distributed beyond these narrow diffs; original archives remain registry-owned.

GPUI origin correction independently backports the approach reported in
[GPUI #203](https://github.com/zed-industries/gpui/issues/203) and
[SDSLeon PR1265, exact reviewed head 361dd72158e92790ba559cedb4a195fee2e1ca67](https://github.com/zed-industries/gpui/pull/1265).
This older platform crate does not use the new PR's layout or exact implementation.
TranslateCoordinates/GetGeometry supplies the actual physical client rectangle; the original node coordinates remain unchanged. This is experimental, not author-tested by us until the hosted evidence exists.
The separate AccessKit diff adds diagnostic logging only; it does not emit additional events or update bounds differently.

Openbox is an external installed executable, not linked, copied or vendored. Its installed copyright and package identity are recorded in the hosted evidence. Xlib is likewise a test-only installed package. No runtime binaries are distributed.
