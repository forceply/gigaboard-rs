#!/usr/bin/env python3
"""Observe actual AT-SPI screen/local origin on two real X11 window positions.

This diagnostic may complete with an explicitly failing origin contract; it
never represents an accessibility pass or an implementation workaround.
"""
import argparse
import json
import os
import subprocess
from pathlib import Path

from native_x11 import Atspi, Gio, GLib, app_for, button, command, probe_until, stop


def origin(window):
    info = dict(
        line.split("=", 1)
        for line in command("xdotool", "getwindowgeometry", "--shell", window).splitlines()
        if "=" in line
    )
    return [int(info[k]) for k in ("X", "Y", "WIDTH", "HEIGHT")]


def unique_window(child):
    result = subprocess.run(
        ["xdotool", "search", "--onlyvisible", "--pid", str(child.pid)],
        capture_output=True, text=True, timeout=12,
    )
    assert result.returncode in (0, 1), f"X11 search error: {result.stderr}"
    found = []
    for w in sorted(set(result.stdout.split())):
        try:
            if (command("xdotool", "getwindowpid", w) == str(child.pid)
                    and command("xdotool", "getwindowname", w) == "GPUI accessibility origin witness"):
                found.append(w)
        except subprocess.CalledProcessError:
            # A transient window may disappear or not yet have a title;
            # the bounded probe retries. No arbitrary window is selected.
            continue
    if not found:
        return None
    assert len(found) == 1, f"expected unique witness window; found {found}"
    return found[0]


def rect(node, coordinate_type):
    component = node.get_component_iface()
    assert component is not None
    value = component.get_extents(coordinate_type)
    return [value.x, value.y, value.width, value.height]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if os.environ.get("GB_TEST_DISPOSABLE_X11") != "1" or not os.environ.get("DISPLAY") or not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        raise SystemExit("Run only in a disposable Xvfb/private D-Bus session")
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    for property_name in ("IsEnabled", "ScreenReaderEnabled"):
        bus.call_sync(
            "org.a11y.Bus", "/org/a11y/bus", "org.freedesktop.DBus.Properties", "Set",
            GLib.Variant("(ssv)", ("org.a11y.Status", property_name, GLib.Variant("b", True))),
            None, Gio.DBusCallFlags.NONE, 5000, None,
        )
    Atspi.init()
    report = {"status": "failed", "screen_origin_contract": False, "positions": []}
    child = subprocess.Popen([str(args.binary.resolve())])
    try:
        app = probe_until(lambda: app_for(child), "actual witness PID", child, timeout=25)
        window = probe_until(lambda: unique_window(child), "exact witness window", child)
        for x, y in [(120, 90), (320, 210)]:
            command("xdotool", "windowmove", "--sync", window, x, y)
            geom = probe_until(
                lambda: g if (g := origin(window))[:2] == [x, y] else None,
                "actual moved X11 origin", child,
            )
            # Observe the backend after native re-layout/notification, not a
            # cached first sample. Retain all readings until stable.
            samples = []
            def read_stable():
                node = button(app, "Origin probe")
                sw = rect(node, Atspi.CoordType.SCREEN)
                ww = rect(node, Atspi.CoordType.WINDOW)
                samples.append({"screen": sw, "window": ww})
                return samples[-1] if len(samples) >= 4 and samples[-4:] == [samples[-1]] * 4 else None
            sample = probe_until(read_stable, "stable actual AT-SPI extents", child)
            local, screen = sample["window"], sample["screen"]
            assert 0 <= local[0] and 0 <= local[1] and min(local[2:]) >= 12
            assert local[0] + local[2] <= geom[2] and local[1] + local[3] <= geom[3]
            assert screen[2:] == local[2:]
            offset = [screen[0] - local[0], screen[1] - local[1]]
            report["positions"].append({"requested_origin": [x,y], "actual_geometry": geom,
                                        "samples": samples, "offset": offset})
        first, second = report["positions"]
        assert first["actual_geometry"][:2] != second["actual_geometry"][:2]
        assert first["samples"][-1]["window"] == second["samples"][-1]["window"]
        report["screen_origin_contract"] = all(
            all(abs(a-b) <= 2 for a,b in zip(p["offset"],p["actual_geometry"][:2]))
            for p in report["positions"]
        )
        report["screen_aliases_window"] = all(p["offset"] == [0,0] for p in report["positions"])
        report["status"] = "observed"
    except BaseException as exc:
        report["failure"] = str(exc)
        raise
    finally:
        stop(child)
        args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
