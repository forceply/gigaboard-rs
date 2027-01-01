#!/usr/bin/env python3
"""Actual independent non-chess egui origin observations and repaint witness."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from native_board_benchmark import (Atspi, Gio, GLib, PersistentX11, command,
                                    geometry, owned_app, nodes, rect, stop, wait)

TITLE = "egui accessibility origin witness"
ORIGINS = [(120, 90), (320, 210)]


def probe_button(app):
    matches=[n for n,role,name,state in nodes(app)
             if role=="push button" and name=="Origin probe" and state.contains(Atspi.StateType.ENABLED)]
    assert len(matches)==1, f"expected one enabled native button, got {len(matches)}"
    return matches[0]


def find_window(child,app):
    found=[]
    result=subprocess.run(["xdotool","search","--onlyvisible","--pid",str(child.pid)],
                          capture_output=True,text=True,timeout=12)
    assert result.returncode in (0,1)
    for w in sorted(set(result.stdout.split())):
        try:
            if command("xdotool","getwindowpid",w)==str(child.pid) and command("xdotool","getwindowname",w)==TITLE:
                probe_button(app)
                found.append(w)
        except (AssertionError,subprocess.CalledProcessError,GLib.Error):
            continue
    assert len(found)<=1
    return found[0] if found else None


def frames(log):
    result=[]
    # Read only complete lines while the real witness is concurrently
    # writing. A partial final stdout line is not a platform failure.
    for line in log.read_bytes().split(b"\n")[:-1]:
        if line.startswith(b'{"'):
            record=json.loads(line)
            if record.get("type")=="origin-witness-frame":
                result.append(record)
    return result


def snapshot(app,window,log,requested,phase):
    g=geometry(window)
    assert g[:2]==list(requested), (requested,g)
    button=probe_button(app)
    local=rect(button,Atspi.CoordType.WINDOW)
    screen=rect(button,Atspi.CoordType.SCREEN)
    x,y,w,h=local
    assert min(w,h)>=12 and 0<=x and 0<=y and x+w<=g[2] and y+h<=g[3]
    assert screen[2:]==local[2:]
    offset=[screen[0]-x,screen[1]-y]
    observed=frames(log)
    assert observed
    return {"phase":phase,"monotonic_ns":time.monotonic_ns(),"actual_x11_geometry":g,
            "local":local,"screen":screen,"offset":offset,
            "screen_origin_contract":all(abs(a-b)<=2 for a,b in zip(offset,requested)),
            "latest_app_frame":observed[-1]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("log",type=Path)
    args=p.parse_args()
    if (os.environ.get("GB_TEST_DISPOSABLE_X11")!="1" or not os.environ.get("DISPLAY")
            or not os.environ.get("DBUS_SESSION_BUS_ADDRESS")
            or os.environ.get("GDK_BACKEND")!="x11" or os.environ.get("LIBGL_ALWAYS_SOFTWARE")!="1"):
        raise SystemExit("Run only in a disposable software-rendered Xvfb/private D-Bus session")
    bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
    for prop in ("IsEnabled","ScreenReaderEnabled"):
        bus.call_sync("org.a11y.Bus","/org/a11y/bus","org.freedesktop.DBus.Properties","Set",
                      GLib.Variant("(ssv)",("org.a11y.Status",prop,GLib.Variant("b",True))),
                      None,Gio.DBusCallFlags.NONE,5000,None)
    Atspi.init()
    report={"status":"failed","scope":"non-chess egui X11/AT-SPI origin delayed/repaint observations","positions":[]}
    x11=PersistentX11()
    with args.log.open("w") as f:
        child=subprocess.Popen([str(args.binary.resolve())],stdout=f,stderr=subprocess.STDOUT)
    try:
        app=wait(lambda:owned_app(child.pid),"actual witness PID",child,25)
        window=wait(lambda:find_window(child,app),"unique titled witness and button",child)
        command("xdotool","windowraise",window,"windowfocus","--sync",window)
        wait(lambda:frames(args.log),"actual witness frame",child)
        for requested in ORIGINS:
            x,y=requested
            command("xdotool","windowmove","--sync",window,x,y)
            wait(lambda:geometry(window)[:2]==[x,y],"actual moved native window",child)
            point={"requested_origin":[x,y],"observations":[]}
            report["positions"].append(point)
            start=time.monotonic()
            for delay in (0.,.25,1.,2.):
                time.sleep(max(0.,start+delay-time.monotonic()))
                reading=wait(lambda:snapshot(app,window,args.log,requested,f"before_repaint_{delay}s"),
                             "actual moved-window AT-SPI sample",child,3)
                reading["actual_seconds_since_move_observed"]=time.monotonic()-start
                point["observations"].append(reading)
            # Deliberate pointer movement can itself cause a render pass;
            # record that separately from the explicit button repaint.
            x11.pointer(window,rect(probe_button(app),Atspi.CoordType.WINDOW),geometry(window))
            time.sleep(.25)
            point["observations"].append(snapshot(app,window,args.log,requested,"after_pointer_before_click"))
            before=frames(args.log)[-1]
            dispatch=x11.click()
            clicked=wait(lambda:next((f for f in frames(args.log)
                         if f["clicks"]==before["clicks"]+1 and f["clicked"]),None),
                         "actual native witness click",child)
            wait(lambda:frames(args.log)[-1]["frames"]>clicked["frames"],"explicit repaint subsequent frame",child)
            point["click_dispatch"]=dispatch
            repaint_start=time.monotonic()
            for delay in (.25,1.):
                time.sleep(max(0.,repaint_start+delay-time.monotonic()))
                reading=wait(lambda:snapshot(app,window,args.log,requested,f"after_confirmed_repaint_{delay}s"),
                             "actual post-repaint AT-SPI sample",child,3)
                reading["actual_seconds_since_repaint_observed"]=time.monotonic()-repaint_start
                point["observations"].append(reading)
        report["status"]="observed"
        report["screen_origin_contract_all_observations"]=all(
            observation["screen_origin_contract"]
            for position in report["positions"] for observation in position["observations"]
        )
    except BaseException as exc:
        report["failure"]=str(exc)
        raise
    finally:
        stop(child)
        x11.close()
        args.output.write_text(json.dumps(report,indent=2)+"\n")
    print("Observed egui two-origin/repaint contract:",report["screen_origin_contract_all_observations"])


if __name__=="__main__":
    main()
