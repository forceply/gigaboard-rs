#!/usr/bin/env python3
"""Real egui X11/AT-SPI exercise, same checked fixtures as GPUI research.

No screen-reader speech, native Windows UIA, or physical display claim.
The actual accessibility SCREEN coordinate contract is reported separately.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"shared"))
from contrast_pixels import monochrome_pixels

from PIL import Image
import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, Gio, GLib

EXPECTED = {f"{letter}{rank}" for letter in "ABCDEFGH" for rank in range(1, 9)}
CELL = re.compile(r"^([A-H][1-8]) (?:empty|(?:white|black) (?:pawn|knight|bishop|rook|queen|king))$")
TITLE = "GigaBoard Native • egui"
START = "7ddfbb59a142bf0a7f916d16a444d79b126b775527a973230b8419c8c8876fed"
E4 = "51591c0c064a84f80044370e157e60924247d3d4241a5290c85b189ac0938b58"
E5 = "25afdf1711a9ba7d8d20b920812c9182d6c6fbbbfcc28ebb45250f2b1178fafc"
QUEEN = "ae1a32a0fa5f096d89e82fc46c2dc485b5a50e69161e74b797851c9b788d424c"


def command(*args):
    return subprocess.check_output([str(a) for a in args], text=True, timeout=12).strip()


def wait(predicate, label, child, timeout=20):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        assert child.poll() is None, f"prototype exited before {label}: {child.returncode}"
        try:
            last = predicate()
            if last:
                return last
        except (AssertionError, GLib.Error, RuntimeError, json.JSONDecodeError, subprocess.CalledProcessError) as exc:
            last = str(exc)
        time.sleep(.12)
    raise AssertionError(f"failed {label}: {last!r}")


def tree(root):
    out, queue = [], [root]
    while queue:
        assert len(out) < 500, "unexpectedly large native accessibility tree"
        node = queue.pop(0)
        out.append((node, node.get_role_name(), node.get_name(), node.get_state_set()))
        for i in range(node.get_child_count()):
            child = node.get_child_at_index(i)
            if child is not None:
                queue.append(child)
    return out


def owned_app(pid):
    desktop = Atspi.get_desktop(0)
    matches = [desktop.get_child_at_index(i) for i in range(desktop.get_child_count())]
    owned = [app for app in matches if app and app.get_process_id() == pid]
    assert len(owned) <= 1
    return owned[0] if owned else None


def grid(app, modal=False):
    matches = [node for node, role, name, _ in tree(app)
               if role in ("table", "tree table") and name == "Chessboard"]
    assert len(matches) == 1, f"expected single semantic board grid, saw {len(matches)}"
    out = {}
    for node, role, name, state in tree(matches[0]):
        if role != "table cell":
            continue
        m = CELL.fullmatch(name or "")
        assert m and m.group(1) not in out, f"invalid/duplicate cell: {name!r}"
        if modal:
            assert not state.contains(Atspi.StateType.ENABLED), f"underlying modal cell enabled: {name}"
            assert not state.contains(Atspi.StateType.FOCUSABLE), f"underlying modal cell focusable: {name}"
        else:
            assert state.contains(Atspi.StateType.FOCUSABLE), f"native AT cell not focusable: {name}"
        out[m.group(1)] = (node, name, state)
    assert set(out) == EXPECTED, f"missing actual grid cells: {EXPECTED-set(out)}"
    return out


def inert_modal_board(app):
    # Hiding the background entirely is an equivalent native modal contract,
    # provided no stray board cells remain exposed. If present, require
    # all 64 cells to be inert, not merely a working Tab sequence.
    nodes = tree(app)
    visible_grids = [node for node, role, name, _ in nodes
                     if role in ("table", "tree table") and name == "Chessboard"]
    if not visible_grids:
        assert not any(role == "table cell" and CELL.fullmatch(name or "") for _,role,name,_ in nodes)
        return "hidden"
    assert grid(app,modal=True)["A7"][1] == "A7 white pawn"
    return "inert"


def rect(node, space):
    component = node.get_component_iface()
    assert component is not None, "native geometry interface missing"
    r = component.get_extents(space)
    return [r.x, r.y, r.width, r.height]


def window_geometry(window):
    raw = dict(line.split("=", 1) for line in command(
        "xdotool", "getwindowgeometry", "--shell", window
    ).splitlines() if "=" in line)
    return [int(raw[k]) for k in ("X", "Y", "WIDTH", "HEIGHT")]


def grid_geometry(app, window):
    x, y, width, height = window_geometry(window)
    cells = {}
    for square, (node, name, state) in sorted(grid(app).items()):
        local = rect(node, Atspi.CoordType.WINDOW)
        screen = rect(node, Atspi.CoordType.SCREEN)
        wx, wy, sw, sh = local
        assert sw >= 16 and sh >= 16 and abs(sw-sh) <= 2
        assert -2 <= wx and -2 <= wy and wx+sw <= width+2 and wy+sh <= height+2
        cells[square] = {"name": name, "local": local, "screen": screen,
                         "focused": state.contains(Atspi.StateType.FOCUSED)}
    assert len({tuple(c["local"][:2]) for c in cells.values()}) == 64
    offsets = [[v["screen"][0]-v["local"][0], v["screen"][1]-v["local"][1]] for v in cells.values()]
    screen_contract = all(abs(a-x) <= 2 and abs(b-y) <= 2 for a,b in offsets)
    return {"window_geometry": [x,y,width,height], "cells": cells,
            "screen_origin_contract": screen_contract,
            "screen_aliases_window": all(v["screen"] == v["local"] for v in cells.values())}


def find_window(child, app, path):
    result = subprocess.run(
        ["xdotool", "search", "--onlyvisible", "--pid", str(child.pid)],
        capture_output=True, text=True, timeout=12,
    )
    assert result.returncode in (0, 1), result.stderr
    candidates, matches = [], []
    for w in sorted(set(result.stdout.split())):
        item = {"id": w}
        candidates.append(item)
        try:
            item["pid"] = int(command("xdotool", "getwindowpid", w))
            item["title"] = command("xdotool", "getwindowname", w)
            if item["pid"] == child.pid and item["title"] == TITLE and app.get_process_id() == child.pid:
                item["geometry"] = grid_geometry(app, w)
                matches.append(w)
        except (AssertionError, subprocess.CalledProcessError, GLib.Error) as exc:
            item["failure"] = str(exc)
    path.write_text(json.dumps({"pid": child.pid, "candidates": candidates, "matches": matches}, indent=2)+"\n")
    assert len(matches) <= 1, f"ambiguous real native window {matches}"
    return matches[0] if matches else None


def focus(app):
    return [name for _, name, state in grid(app).values() if state.contains(Atspi.StateType.FOCUSED)]


def named(app, label, roles=("push button",)):
    found = [node for node, role, name, state in tree(app) if name == label and role in roles
             and state.contains(Atspi.StateType.ENABLED)]
    assert len(found) == 1, f"expected one enabled native control {label!r}, saw {len(found)}"
    return found[0]


def visible_bounds(app, window, label):
    # A hover tooltip may share a label; require the actual interactive
    # semantic node for toolbar controls (never the tooltip's geometry).
    roles=("push button","check box","toggle button") if label in (
        "Flip board","Undo","Redo","Reset","High contrast","100% text","200% text") else None
    nodes=[node for node,role,name,_ in tree(app) if name==label and
           (role in roles if roles else role!="table cell")]
    assert len(nodes)==1, f"expected exactly one visible semantic label {label!r}, saw {len(nodes)}"
    x,y,w,h=rect(nodes[0],Atspi.CoordType.WINDOW)
    _,_,ww,wh=window_geometry(window)
    assert w>0 and h>0 and x>=-2 and y>=-2 and x+w<=ww+2 and y+h<=wh+2, (label,(x,y,w,h),(ww,wh))
    return [x,y,w,h]


def center(node):
    x,y,w,h = rect(node, Atspi.CoordType.WINDOW)
    assert x >= 0 and y >= 0 and w >= 12 and h >= 12
    return x+w//2,y+h//2


def click(window, node):
    command("xdotool", "mousemove", "--window", window, *center(node), "click", 1)


def key(*keys):
    command("xdotool", "key", "--clearmodifiers", *keys)


def at_click(node):
    iface = node.get_action_iface()
    assert iface is not None
    actions = [iface.get_action_name(i).lower() for i in range(iface.get_n_actions())]
    selected = next(i for i,a in enumerate(actions) if a in ("click","activate","press"))
    assert iface.do_action(selected)
    return actions


def events(log):
    records = []
    for line in log.read_text(errors="strict").splitlines():
        if line.startswith('{"'):
            record = json.loads(line)
            if record.get("type") == "native-ui-event":
                records.append(record)
    return records


def latest(log, predicate):
    records = events(log)
    return records[-1] if records and predicate(records[-1]) else None


def screen(window, path, geometry=None, contrast=False):
    deadline = time.monotonic()+10
    last = "no visible frame"
    while time.monotonic()<deadline:
        command("import", "-window", window, path)
        with Image.open(path) as image:
            rgb = image.convert("RGB")
            colors = rgb.getcolors(maxcolors=32)
            checks = []
            if geometry:
                for sq, expected in (("A3",(0,0,0) if contrast else (118,150,86)),("A4",(255,255,255) if contrast else (238,238,210))):
                    x,y,w,h=geometry["cells"][sq]["local"]
                    actual=rgb.getpixel((x+w//2,y+h//2))
                    checks.append(all(abs(a-b)<=15 for a,b in zip(actual,expected)))
            last = f"{rgb.size}, color checks {checks}, varied={colors is None or len(colors)>=24}"
            if path.stat().st_size>1000 and (colors is None or len(colors)>=24) and all(checks):
                if not contrast:
                    return
                try:
                    return monochrome_pixels(rgb,geometry["cells"],"local")
                except AssertionError as exc:
                    last=f"actual monochrome pixels: {exc}"
        time.sleep(.2)
    raise AssertionError(f"actual rendered window absent/incorrect: {last}")


def focus_pixels(app, square, path):
    x,y,w,h = rect(grid(app)[square][0],Atspi.CoordType.WINDOW)
    with Image.open(path) as image:
        pixels = image.convert("RGB").crop((x,y,x+w,y+h)).getdata()
        # Actual egui standard focus #1151b1; distinguish from green tiles.
        return sum(1 for r,g,b in pixels if r<=45 and 45<=g<=110 and 145<=b<=220)


def start(binary, output, label, fen=None):
    log=output/f"{label}.log"
    args=[str(binary),"--audit"] + (["--fen",fen] if fen else [])
    with log.open("w") as file:
        child=subprocess.Popen(args,stdout=file,stderr=subprocess.STDOUT)
    try:
        app=wait(lambda:owned_app(child.pid),"real AT-SPI PID",child,25)
        window=wait(lambda:find_window(child,app,output/f"{label}-window.json"),"unique titled real X11 semantic window",child)
        command("xdotool","windowraise",window,"windowfocus","--sync",window)
        wait(lambda:latest(log,lambda _:True),"native initial Board96",child)
        return child,app,window,log
    except BaseException:
        stop(child)
        raise


def stop(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=3)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=3)


def standard(binary,output,report):
    child,app,window,log=start(binary,output,"standard")
    try:
        check=report["checks"]
        initial=grid_geometry(app,window)
        report["standard_grid"]=initial
        check["standard_status_bounds"]=visible_bounds(app,window,"Board ready • White to move")
        check["standard_control_bounds"]=visible_bounds(app,window,"200% text")
        check["standard_targets"]={name:visible_bounds(app,window,name)
                                   for name in ("Flip board","Undo","Redo","Reset","High contrast","200% text")}
        assert all(w>=42 and h>=42 for _,_,w,h in check["standard_targets"].values())
        assert max(v[1] for v in check["standard_targets"].values())-min(v[1] for v in check["standard_targets"].values())<=2
        assert events(log)[0]["board96_sha256"]==START
        assert grid(app)["E2"][1]=="E2 white pawn"
        screen(window,output/"standard.png",initial)
        click(window,grid(app)["E2"][0])
        wait(lambda:latest(log,lambda e:e["selected"]==12 and not e["navigation_active"] and e["board96_sha256"]==START),"pointer select no keyboard navigation",child)
        screen(window,output/"pointer-selection.png")
        pointer_blue=focus_pixels(app,"E2",output/"pointer-selection.png")
        assert pointer_blue<15
        click(window,grid(app)["E2"][0])
        wait(lambda:latest(log,lambda e:e["selected"] is None),"pointer clear",child)
        cell=grid(app)["E2"][0]
        assert cell.get_component_iface().grab_focus(), "actual AT-SPI focus request rejected"
        wait(lambda:focus(app)==["E2 white pawn"],"AT focus",child)
        check["atspi_activation"]=at_click(cell)
        wait(lambda:latest(log,lambda e:e["selected"]==12 and e["navigation_active"]),"AT selection",child)
        key("Up","Up")
        wait(lambda:focus(app)==["E4 empty"],"keyboard focus E4",child)
        screen(window,output/"keyboard-focus.png")
        keyboard_blue=focus_pixels(app,"E4",output/"keyboard-focus.png")
        assert keyboard_blue>=50
        check["focus_indicator_pixels"]={"pointer":pointer_blue,"keyboard":keyboard_blue}
        key("Return")
        wait(lambda:grid(app)["E4"][1]=="E4 white pawn" and grid(app)["E2"][1]=="E2 empty","real e2e4",child)
        wait(lambda:latest(log,lambda e:e["board96_sha256"]==E4),"exact shared e2e4 digest",child)
        check["keyboard_move_sha256"]=E4
        key("Tab")
        wait(lambda:not focus(app),"one board Tab stop exit",child)
        key("shift+Tab")
        wait(lambda:focus(app)==["E4 white pawn"],"one board Tab stop reentry",child)
        check["one_tab_stop_and_reentry"]=True
        cells=grid(app)
        sx,sy=center(cells["E7"][0]); tx,ty=center(cells["E5"][0])
        command("xdotool","mousemove","--window",window,sx,sy,"mousedown",1,"sleep","0.15",
                "mousemove","--window",window,sx,sy+12,"sleep","0.15",
                "mousemove","--window",window,tx,ty,"sleep","0.15","mouseup",1)
        wait(lambda:grid(app)["E5"][1]=="E5 black pawn" and grid(app)["E7"][1]=="E7 empty","real drag e7e5",child)
        wait(lambda:latest(log,lambda e:e["board96_sha256"]==E5),"exact shared e7e5 digest",child)
        check["drag_move_sha256"]=E5
        screen(window,output/"moves.png")
        for name,digest in (("Undo",E4),("Undo",START),("Redo",E4)):
            click(window,named(app,name))
            wait(lambda:latest(log,lambda e:e["board96_sha256"]==digest),"exact "+name,child)
        check["undo_redo"]=True
        before=grid_geometry(app,window)["cells"]["A1"]["local"]
        flip=named(app,"Flip board")
        assert flip.get_component_iface().grab_focus(), "actual toolbar AT focus refused"
        wait(lambda:flip.get_state_set().contains(Atspi.StateType.FOCUSED),"native toolbar keyboard focus",child)
        flips=sum(e["event"]=="flip" for e in events(log))
        key("Return")
        wait(lambda:grid_geometry(app,window)["cells"]["A1"]["local"]!=before,"actual orientation",child)
        wait(lambda:latest(log,lambda e:e["orientation"]=="Black" and e["board96_sha256"]==E4),"keyboard flip shared parity",child)
        assert sum(e["event"]=="flip" for e in events(log))==flips+1
        key("space")
        wait(lambda:latest(log,lambda e:e["orientation"]=="White" and e["board96_sha256"]==E4),"Space flip back",child)
        assert sum(e["event"]=="flip" for e in events(log))==flips+2
        click(window,named(app,"Flip board"))
        wait(lambda:latest(log,lambda e:e["orientation"]=="Black" and e["board96_sha256"]==E4),"pointer flip shared parity",child)
        assert sum(e["event"]=="flip" for e in events(log))==flips+3
        check["toolbar_enter_space_pointer_single_activation"]=True
        screen(window,output/"flipped.png")
        click(window,named(app,"High contrast",("check box","toggle button")))
        wait(lambda:latest(log,lambda e:e["high_contrast"]),"contrast toggle",child)
        wait(lambda:named(app,"High contrast",("check box","toggle button")).get_state_set().contains(Atspi.StateType.CHECKED),"native contrast toggle checked state",child)
        check["monochrome_standard_pixels"]=screen(window,output/"high-contrast.png",grid_geometry(app,window),contrast=True)
        click(window,named(app,"200% text"))
        wait(lambda:latest(log,lambda e:e["text_scale"]==200),"actual native text scale",child)
        command("xdotool","windowsize","--sync",window,760,850)
        time.sleep(.3)
        wait(lambda:named(app,"100% text"),"scale control rendered",child)
        check["scale_200_control_bounds"]=wait(
            lambda:b if (b:=visible_bounds(app,window,"100% text"))[3]>=1.5*check["standard_control_bounds"][3] else None,
            "actual enlarged native control",child)
        check["scale_200_status_bounds"]=wait(
            lambda:b if (b:=visible_bounds(app,window,"Black orientation • Black to move"))[3]>=1.5*check["standard_status_bounds"][3] else None,
            "actual enlarged visible status",child)
        report["scale_200_grid"]=wait(lambda:grid_geometry(app,window),"200% native board bounds",child)
        assert report["scale_200_grid"]["window_geometry"][2:]==[760,850]
        # Prior exact qualified refined screenshot was 569px at 760x850.
        # Require material growth without clipping status, controls or cells.
        board=report["scale_200_grid"]["cells"]
        span=max(v["local"][0]+v["local"][2] for v in board.values())-min(v["local"][0] for v in board.values())
        assert span>=650, ("200% board width",span)
        check["scale_200_board_width"]=span
        check["scale_200_targets"]={name:visible_bounds(app,window,name)
                                    for name in ("Flip board","Undo","Redo","Reset","High contrast","100% text")}
        assert all(w>=84 and h>=84 for _,_,w,h in check["scale_200_targets"].values())
        assert max(v[1] for v in check["scale_200_targets"].values())-min(v[1] for v in check["scale_200_targets"].values())<=2
        check["monochrome_200_pixels"]=screen(window,output/"scale-200.png",report["scale_200_grid"],contrast=True)
        check["flip_contrast_and_200_geometry"]=True
        click(window,named(app,"100% text"))
        wait(lambda:latest(log,lambda e:e["text_scale"]==100),"restore actual text scale",child)
        command("xdotool","windowsize","--sync",window,360,420)
        time.sleep(.3)
        report["narrow_grid"]=wait(lambda:grid_geometry(app,window),"narrow 64-cell board",child)
        assert report["narrow_grid"]["window_geometry"][2:]==[360,420]
        check["narrow_targets"]={name:visible_bounds(app,window,name)
                                 for name in ("Flip board","Undo","Redo","Reset","High contrast","200% text")}
        assert all(w>=42 and h>=42 for _,_,w,h in check["narrow_targets"].values())
        assert max(v[1] for v in check["narrow_targets"].values())-min(v[1] for v in check["narrow_targets"].values())<=2
        board=report["narrow_grid"]["cells"]
        span=max(v["local"][0]+v["local"][2] for v in board.values())-min(v["local"][0] for v in board.values())
        assert span>=320, ("360x420 board width",span)
        check["narrow_board_width"]=span
        visible_bounds(app,window,"Black orientation • Black to move")
        check["monochrome_narrow_pixels"]=screen(window,output/"narrow.png",report["narrow_grid"],contrast=True)
    finally:
        stop(child)


def promotion(binary,output,report):
    child,app,window,log=start(binary,output,"promotion","7k/P7/8/8/8/8/8/7K w - - 0 1")
    try:
        before=events(log)[0]["board96_sha256"]
        initial_geometry=grid_geometry(app,window)["cells"]
        def request():
            a7=grid(app)["A7"][0]
            assert a7.get_component_iface().grab_focus()
            wait(lambda:focus(app)==["A7 white pawn"],"AT focus pawn",child)
            at_click(a7)
            wait(lambda:latest(log,lambda e:e["selected"]==48),"promotion source AT selection",child)
            key("Up","Return")
            wait(lambda:named(app,"Queen"),"real promotion modal",child)
            assert latest(log,lambda e:e["board96_sha256"]==before)
            report["checks"]["modal_background"]=inert_modal_board(app)
        request()
        screen(window,output/"promotion.png")
        for _ in range(6):
            key("Tab")
            wait(lambda:any(role=="push button" and name in ("Queen","Rook","Bishop","Knight","Cancel") and state.contains(Atspi.StateType.FOCUSED)
                            for _,role,name,state in tree(app)),"native modal focus trap",child)
        key("Escape")
        wait(lambda:focus(app)==["A7 white pawn"] and latest(log,lambda e:e["board96_sha256"]==before and e["navigation_active"] and e["selected"] is None),"promotion Escape restores source board focus and exact position",child)
        assert all(v["local"]==initial_geometry[sq]["local"] for sq,v in grid_geometry(app,window)["cells"].items()), "board geometry changed after modal cancellation"
        request()
        at_click(named(app,"Queen"))
        wait(lambda:grid(app)["A8"][1]=="A8 white queen" and grid(app)["A7"][1]=="A7 empty","explicit promotion",child)
        wait(lambda:focus(app)==["A8 white queen"] and latest(log,lambda e:e["board96_sha256"]==QUEEN and e["navigation_active"]),"exact shared queen digest and restored target focus",child)
        report["checks"]["explicit_promotion_and_escape"]=QUEEN
        screen(window,output/"promoted.png")
    finally:
        stop(child)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary",type=Path); parser.add_argument("output",type=Path)
    args=parser.parse_args()
    if os.environ.get("GB_TEST_DISPOSABLE_X11")!="1" or not os.environ.get("DISPLAY") or not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        raise SystemExit("Run only in a disposable Xvfb/private D-Bus session")
    output=args.output.resolve(); output.mkdir(parents=True,exist_ok=True)
    report={"status":"failed","scope":"Actual native X11/AT-SPI; no screen-reader speech or physical display","checks":{}}
    try:
        bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
        for property_name in ("IsEnabled","ScreenReaderEnabled"):
            bus.call_sync("org.a11y.Bus","/org/a11y/bus","org.freedesktop.DBus.Properties","Set",
                          GLib.Variant("(ssv)",("org.a11y.Status",property_name,GLib.Variant("b",True))),
                          None,Gio.DBusCallFlags.NONE,5000,None)
        Atspi.init()
        standard(args.binary.resolve(),output,report)
        promotion(args.binary.resolve(),output,report)
        report["status"]="passed"
    except BaseException as exc:
        report["failure"]=str(exc)
        raise
    finally:
        (output/"native-x11-report.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    main()
