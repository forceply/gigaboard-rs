#!/usr/bin/env bash
set -euo pipefail
binary="$1" kind="$2" mode="$3" scale="$4" prefix="$5"
export GB_TEST_DISPOSABLE_X11=1 GDK_BACKEND=x11 LIBGL_ALWAYS_SOFTWARE=1 NO_AT_BRIDGE=0
export WINIT_X11_SCALE_FACTOR="$scale" GPUI_X11_SCALE_FACTOR="$scale"
# xvfb-run owns the cookie and server. Wait for a genuine authenticated
# connection rather than assuming its startup notification means X is ready.
: "${DISPLAY:?missing X display}" "${XAUTHORITY:?missing X authority}"
[[ -r "$XAUTHORITY" ]]
printf 'display=%s mode=%s scale=%s\n' "$DISPLAY" "$mode" "$scale" > "$prefix-preflight.log"
ready=0
for _ in {1..20}; do
    if timeout 1s xdpyinfo -display "$DISPLAY" >/dev/null 2>> "$prefix-preflight.log"; then
        ready=1
        break
    fi
    sleep .1
done
if [[ "$ready" != 1 ]]; then
    echo "Authenticated X display never became ready" | tee -a "$prefix-preflight.log" >&2
    exit 1
fi
echo "Authenticated X display ready" >> "$prefix-preflight.log"
if [[ "$mode" == managed ]]; then
    openbox --sm-disable > "$prefix-wm.log" 2>&1 &
    wm=$!
    trap 'kill "$wm" 2>/dev/null || true; wait "$wm" 2>/dev/null || true' EXIT
    ready=0
    for _ in {1..50}; do
        if ! kill -0 "$wm" 2>/dev/null; then
            cat "$prefix-wm.log" >&2
            echo "Window manager exited" >> "$prefix-preflight.log"
            exit 1
        fi
        if timeout 1s xprop -root _NET_SUPPORTING_WM_CHECK 2>> "$prefix-preflight.log" | grep -q 'window id #'; then
            ready=1
            break
        fi
        sleep .1
    done
    if [[ "$ready" != 1 ]]; then
        echo "Window manager identity never became ready" | tee -a "$prefix-preflight.log" >&2
        exit 1
    fi
    # The witness independently verifies exact WM name/owner and client reparenting.
    echo "WM identity advertised" >> "$prefix-preflight.log"
fi
/usr/bin/python3 tools/origin-qualification/native_origin_matrix.py "$binary" "$kind" "$mode" "$scale" "$prefix.json" "$prefix.log"
