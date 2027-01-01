#!/usr/bin/env bash
set -euo pipefail
binary="$1" kind="$2" mode="$3" scale="$4" prefix="$5"
export GB_TEST_DISPOSABLE_X11=1 GDK_BACKEND=x11 LIBGL_ALWAYS_SOFTWARE=1 NO_AT_BRIDGE=0
export WINIT_X11_SCALE_FACTOR="$scale" GPUI_X11_SCALE_FACTOR="$scale"
if [[ "$mode" == managed ]]; then
    openbox --sm-disable > "$prefix-wm.log" 2>&1 &
    wm=$!
    trap 'kill "$wm" 2>/dev/null || true; wait "$wm" 2>/dev/null || true' EXIT
    for _ in {1..50}; do
        kill -0 "$wm"
        if xprop -root _NET_SUPPORTING_WM_CHECK | grep -q 'window id #'; then break; fi
        sleep .1
    done
fi
/usr/bin/python3 tools/origin-qualification/native_origin_matrix.py "$binary" "$kind" "$mode" "$scale" "$prefix.json" "$prefix.log"
