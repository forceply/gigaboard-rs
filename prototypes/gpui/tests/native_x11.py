#!/usr/bin/env python3
"""Actual isolated X11/AT-SPI exercise; no screen-reader listening claim."""
import argparse
import json
import os
import re
import subprocess
import time
from pathlib import Path
from PIL import Image

import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, Gio, GLib

CELL_NAME = re.compile(r"^([A-H][1-8]) (?:empty|(?:white|black) (?:pawn|knight|bishop|rook|queen|king))$")
EXPECTED_SQUARES = {f"{letter}{rank}" for letter in "ABCDEFGH" for rank in range(1, 9)}

def command(*args):
    return subprocess.check_output([str(a) for a in args], text=True, timeout=12).strip()

def probe_until(predicate, name, child=None, timeout=12):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        if child is not None and child.poll() is not None:
            raise AssertionError(f"prototype exited before {name}: {child.returncode}")
        try:
            last = predicate()
            if last:
                return last
        except (GLib.Error, RuntimeError, AssertionError, json.JSONDecodeError) as exc:
            # Native tree transitions are asynchronous; retain latest exact
            # diagnostic and require the same invariant within bounded time.
            last = str(exc)
        time.sleep(.12)
    raise AssertionError(f"failed {name}: last={last!r}")

def tree(root, maximum=500):
    result = []
    queue = [root]
    while queue:
        if len(result) >= maximum:
            raise AssertionError("unexpectedly large real accessibility tree")
        node = queue.pop(0)
        state = node.get_state_set()
        result.append((node, node.get_role_name(), node.get_name(), state))
        for index in range(node.get_child_count()):
            child = node.get_child_at_index(index)
            if child is not None:
                queue.append(child)
    return result

def app_for(child):
    desktop = Atspi.get_desktop(0)
    for index in range(desktop.get_child_count()):
        app = desktop.get_child_at_index(index)
        if app and app.get_process_id() == child.pid:
            return app
    return None

def grid(app, require_focusable=True):
    matches = [node for node, role, name, _ in tree(app)
               if name == "Chessboard" and role in ("table", "tree table")]
    assert len(matches) == 1, f"expected one semantic chess grid, saw {len(matches)}"
    nodes = tree(matches[0])
    cells = {}
    for node, role, name, state in nodes:
        if role != "table cell":
            continue
        match = CELL_NAME.fullmatch(name or "")
        assert match, f"bad cell name {name!r}"
        square = match.group(1)
        assert square not in cells, f"duplicate real semantic square {square}"
        if require_focusable:
            assert state.contains(Atspi.StateType.FOCUSABLE), f"unfocusable {square}"
        else:
            assert not state.contains(Atspi.StateType.FOCUSABLE), f"underlying modal square remains focusable: {square}"
        cells[square] = (node, name, state)
    assert set(cells) == EXPECTED_SQUARES, f"missing real grid cells: {EXPECTED_SQUARES - set(cells)}"
    rows = [node for node, role, *_ in nodes if role == "table row"]
    # Native AccessKit may expose table-row grouping by its table interface
    # rather than explicit row nodes; actual 64 cells and stable names mandatory.
    return cells, len(rows)

def actual_focus(app):
    cells, _ = grid(app)
    return [name for _, name, state in cells.values() if state.contains(Atspi.StateType.FOCUSED)]

def position(app, square, expected, require_focusable=True):
    return grid(app,require_focusable)[0][square][1] == expected

def center(node):
    component = node.get_component_iface()
    assert component is not None, "native component geometry missing"
    # The hosted actual GPUI AT-SPI backend reports SCREEN and WINDOW
    # identically despite a nonzero X11 origin. Use proven window-relative
    # semantic geometry and let X11 translate pointer coordinates.
    rect = component.get_extents(Atspi.CoordType.WINDOW)
    assert rect.width >= 12 and rect.height >= 12 and rect.x >= 0 and rect.y >= 0, f"nonvisible geometry {rect}"
    return rect.x + rect.width // 2, rect.y + rect.height // 2

def mouse_click(window, node):
    x, y = center(node)
    command("xdotool", "mousemove", "--window", window, x, y, "click", 1)

def button(app, name):
    matches = [node for node, role, label, state in tree(app)
               if role == "push button" and label == name and state.contains(Atspi.StateType.ENABLED)]
    assert len(matches) == 1, f"enabled native button {name!r}: {len(matches)}"
    return matches[0]

def key(*keys):
    command("xdotool", "key", "--clearmodifiers", *keys)

def screen(window, output, *, initial_grid=None):
    # AT-SPI tree publication can precede the first visible GPU frame.
    # Never treat a captured black/blank window as visual evidence; allow a
    # bounded real presentation delay and require actual varied pixels. The
    # initial screenshot also independently requires the two expected empty
    # square colors at native semantic cell geometry.
    deadline=time.monotonic()+10
    reason="not captured"
    while time.monotonic()<deadline:
        command("import", "-window", window, output)
        with Image.open(output) as image:
            rgb=image.convert("RGB")
            colors=rgb.getcolors(maxcolors=32)
            varied=colors is None or len(colors)>=24
            checks=[]
            if initial_grid:
                for square, expected in (("A3",(118,150,86)),("A4",(238,238,210))):
                    x,y,w,h=initial_grid["squares"][square]["bounds"]
                    actual=rgb.getpixel((x+w//2,y+h//2))
                    checks.append((square,actual,expected,all(abs(a-b)<=15 for a,b in zip(actual,expected))))
            reason=f"{rgb.size}, colors={'>32' if colors is None else len(colors)}, board-colors={checks}"
            if output.stat().st_size>1000 and varied and all(c[3] for c in checks):
                return
        time.sleep(.2)
    raise AssertionError(f"Native rendered window never became nonblank with required board pixels: {reason}")

def focus_pixels(app, square, screenshot):
    x,y,w,h=snapshot(app)["squares"][square]["bounds"]
    with Image.open(screenshot) as image:
        rgb=image.convert("RGB")
        crop=rgb.crop((max(0,x),max(0,y),min(rgb.width,x+w),min(rgb.height,y+h)))
        # Focus-ring target is the actual #143bff high-saturation blue.
        return sum(1 for r,g,b in crop.getdata() if r <= 60 and 25 <= g <= 105 and b >= 220)

def events(log):
    result = []
    for line in log.read_text(errors="strict").splitlines():
        if line.startswith('{"'):
            obj = json.loads(line)
            if obj.get("type") == "native-ui-event":
                result.append(obj)
    return result

def stable_layout(app, log, scale, require_focusable=True):
    layouts = []
    for line in log.read_text(errors="strict").splitlines():
        if line.startswith('{"'):
            obj = json.loads(line)
            if obj.get("type") == "native-layout-fit":
                layouts.append(obj)
    if not layouts or layouts[-1]["text_scale"] != scale:
        return None
    fit = layouts[-1]
    side = fit["square_side"]
    expected = max(1, min(256, min(fit["slot_width"], fit["slot_height"]) // 8))
    assert side == expected and side * 8 <= min(fit["slot_width"], fit["slot_height"])
    cells, _ = grid(app, require_focusable)
    for node, _, _ in cells.values():
        rect = node.get_component_iface().get_extents(Atspi.CoordType.WINDOW)
        if abs(rect.width - side) > 2 or abs(rect.height - side) > 2:
            return None
    return fit


def visible_named_control(app, window, name):
    matches = [node for node, role, label, _ in tree(app)
               if label == name and role != "table cell"]
    assert len(matches) == 1, f"expected one visible control/status {name!r}, saw {len(matches)}"
    rect = matches[0].get_component_iface().get_extents(Atspi.CoordType.WINDOW)
    g = dict(line.split("=", 1) for line in command(
        "xdotool", "getwindowgeometry", "--shell", window
    ).splitlines() if "=" in line)
    assert rect.width > 0 and rect.height > 0 and rect.x >= -2 and rect.y >= -2
    assert rect.x + rect.width <= int(g["WIDTH"]) + 2 and rect.y + rect.height <= int(g["HEIGHT"]) + 2, (name, rect, g)
    return [rect.x, rect.y, rect.width, rect.height]


def compact_toolbar(app, window, scale, contrast=False):
    names = ["Reset", "Undo", "Redo", "Flip board",
             "Standard contrast" if contrast else "High contrast",
             "100% text" if scale == 200 else "200% text"]
    bounds = {name: visible_named_control(app, window, name) for name in names}
    for name, (_x, _y, width, height) in bounds.items():
        assert width >= 44 * scale / 100 and height >= 44 * scale / 100, (name, bounds)
    # All three tested viewports have room for six large targets in one row.
    assert max(rect[1] for rect in bounds.values()) - min(rect[1] for rect in bounds.values()) <= 2, bounds
    for left, right in zip(bounds.values(), list(bounds.values())[1:]):
        assert left[0] + left[2] <= right[0] + 1, bounds
    return bounds

def visible_glyphs(screenshot, controls):
    # Crop the interior, not border/shadow/hover ring: the visible button
    # must contain substantially different glyph pixels, not an empty icon.
    from collections import Counter
    counts = {}
    with Image.open(screenshot) as image:
        rgb = image.convert("RGB")
        for name, (x, y, w, h) in controls.items():
            crop = rgb.crop((x + w//4, y + h//4, x + 3*w//4, y + 3*h//4))
            pixels = list(crop.getdata())
            background = Counter(pixels).most_common(1)[0][0]
            distinct = sum(1 for pixel in pixels if
                           max(abs(a-b) for a,b in zip(pixel,background)) >= 45)
            assert distinct >= 8, (name, distinct, background)
            counts[name] = distinct
    return counts


def event_hash(log, name):
    found = [e for e in events(log) if e["event"] == name]
    return found[-1]["board96_sha256"] if found else None

def snapshot(app):
    cells, rows = grid(app)
    result = {"rows_exposed": rows, "squares": {}}
    for square, (node, name, state) in sorted(cells.items()):
        component = node.get_component_iface()
        bounds = component.get_extents(Atspi.CoordType.WINDOW)
        result["squares"][square] = {
            "name": name,
            "focused": state.contains(Atspi.StateType.FOCUSED),
            "selected": state.contains(Atspi.StateType.SELECTED),
            "bounds": [bounds.x, bounds.y, bounds.width, bounds.height],
        }
    return result

def verify_grid_geometry(app, window, report, key_name):
    snap = snapshot(app)
    g = dict(line.split("=", 1) for line in command("xdotool", "getwindowgeometry", "--shell", window).splitlines() if "=" in line)
    width, height = int(g["WIDTH"]), int(g["HEIGHT"])
    positions = set()
    for data in snap["squares"].values():
        x, y, w, h = data["bounds"]
        assert w >= 16 and h >= 16 and abs(w-h) <= 2
        assert x >= -2 and y >= -2 and x+w <= width+2 and y+h <= height+2, (data, width, height)
        positions.add((x,y))
    assert len(positions) == 64, "real grid overlapped squares"
    report[key_name] = snap

def matching_window(candidate, pid, cells):
    """Bind X11 geometry to the actual same-process semantic 64-cell grid."""
    if candidate.get("pid") != pid or not cells or len(cells) != 64:
        return False
    if "geometry" not in candidate:
        return False
    x, y, width, height = candidate["geometry"]
    if width <= 0 or height <= 0:
        return False
    # Direct screen/window origin evidence is strongest. A real hosted
    # receipt instead showed all 64 SCREEN rectangles exactly identical
    # to WINDOW despite x=272/y=150. Admit this precise coordinate alias
    # only with the exact application title, same PID, and unique full grid.
    direct_origin = True
    aliased_screen = True
    for cell in cells:
        sx, sy, sw, sh = cell["screen"]
        wx, wy, ww, wh = cell["window"]
        if min(sw, sh, ww, wh) < 16 or abs(sw - ww) > 2 or abs(sh - wh) > 2:
            return False
        if not (-2 <= wx and -2 <= wy and wx + ww <= width + 2 and wy + wh <= height + 2):
            return False
        direct_origin &= abs(sx - wx - x) <= 2 and abs(sy - wy - y) <= 2
        aliased_screen &= cell["screen"] == cell["window"]
    if direct_origin:
        return "translated-screen-origin"
    if aliased_screen and candidate.get("title") == "GigaBoard Rust · GPUI prototype":
        return "screen-aliases-window"
    return False


def discover_window(child, app, output, name):
    # A window title can arrive after native accessibility initialization, or
    # be absent under bare Xvfb. Do not use arbitrary first-listed windows:
    # enumerate visible PID-owned candidates and independently bind all real
    # cell geometry to their screen origin. Keep diagnostic receipts even on
    # failure; the existing screenshot/color/interaction checks still apply.
    search = subprocess.run(
        ["xdotool", "search", "--onlyvisible", "--pid", str(child.pid)],
        capture_output=True, text=True, timeout=12,
    )
    report = {"pid": child.pid, "search_returncode": search.returncode,
              "search_stderr": search.stderr, "windows": [], "matching": []}
    path = output / f"{name}-window-discovery.json"
    try:
        assert search.returncode in (0, 1), f"X11 discovery failed: {search.stderr}"
        for window in sorted(set(search.stdout.split())):
            item = {"id": window}
            report["windows"].append(item)
            try:
                item["pid"] = int(command("xdotool", "getwindowpid", window))
                # Title is descriptive evidence only; unset title must not
                # prevent geometry/provenance validation.
                title = subprocess.run(["xdotool", "getwindowname", window],
                                       capture_output=True, text=True, timeout=12)
                item["title"] = title.stdout.strip()
                item["title_returncode"] = title.returncode
                item["title_stderr"] = title.stderr
                g = dict(line.split("=", 1) for line in command(
                    "xdotool", "getwindowgeometry", "--shell", window
                ).splitlines() if "=" in line)
                item["geometry"] = [int(g[k]) for k in ("X", "Y", "WIDTH", "HEIGHT")]
            except (subprocess.SubprocessError, ValueError, KeyError) as exc:
                item["error"] = str(exc)
        assert app.get_process_id() == child.pid
        report["atspi_app_name"] = app.get_name()
        cells, _ = grid(app)
        geometry = []
        for node, _, _ in cells.values():
            component = node.get_component_iface()
            assert component is not None, "native cell geometry missing"
            item = {}
            for label, coord in (("screen", Atspi.CoordType.SCREEN),
                                 ("window", Atspi.CoordType.WINDOW)):
                rect = component.get_extents(coord)
                item[label] = [rect.x, rect.y, rect.width, rect.height]
            geometry.append(item)
        report["cell_geometry"] = geometry
        report["match_modes"] = {c["id"]: mode for c in report["windows"]
                                 if (mode := matching_window(c, child.pid, geometry))}
        report["matching"] = list(report["match_modes"])
        assert len(report["matching"]) == 1, f"expected unique PID/grid geometry window, saw {report['matching']}"
        report["selected"] = report["matching"][0]
        return report["selected"]
    except (AssertionError, GLib.Error, RuntimeError) as exc:
        report["failure"] = str(exc)
        raise
    finally:
        path.write_text(json.dumps(report, indent=2) + "\n")


def start(binary, output, name, fen=None):
    log = output / f"{name}.log"
    args = [str(binary), "--audit"]
    if fen:
        args += ["--fen", fen]
    with log.open("w") as file:
        child = subprocess.Popen(args, stdout=file, stderr=subprocess.STDOUT)
    try:
        app = probe_until(lambda: app_for(child), "native AT-SPI PID", child, timeout=25)
        window = probe_until(lambda: discover_window(child, app, output, name),
                             "unique PID and semantic-grid geometry X11 window", child, timeout=25)
        command("xdotool","windowraise",window,"windowfocus","--sync",window)
        probe_until(lambda: len(grid(app)[0]) == 64, "64 real semantic squares", child)
        probe_until(lambda: stable_layout(app, log, 100), "settled measured board slot", child)
        return child, app, window, log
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

def standard(binary, output, report):
    child, app, window, log = start(binary, output, "standard")
    try:
        checks = report["checks"]
        verify_grid_geometry(app, window, report, "standard_grid")
        checks["standard_fit"] = probe_until(lambda: stable_layout(app, log, 100), "standard fit", child)
        checks["standard_status_bounds"] = visible_named_control(app, window, "White to move")
        checks["standard_control_bounds"] = visible_named_control(app, window, "200% text")
        assert position(app, "E2", "E2 white pawn") and position(app, "E4", "E4 empty")
        checks["standard_toolbar"] = compact_toolbar(app, window, 100)
        screen(window, output/"standard.png", initial_grid=report["standard_grid"])
        checks["standard_glyph_pixels"] = visible_glyphs(output/"standard.png", checks["standard_toolbar"])
        before = probe_until(lambda:event_hash(log, "initial"), "initial board hash", child)
        # Pointer selection must have a selected mark but no permanent
        # keyboard-navigation ring; source is unchanged.
        mouse_click(window, grid(app)[0]["E2"][0])
        probe_until(lambda: any(e["selected"]==12 for e in events(log)),"pointer selection",child)
        screen(window,output/"pointer-selection.png")
        pointer_blue=focus_pixels(app,"E2",output/"pointer-selection.png")
        assert pointer_blue < 15, f"pointer-only focus ring pixels {pointer_blue}"
        mouse_click(window, grid(app)[0]["E2"][0])
        probe_until(lambda:events(log) and events(log)[-1]["selected"] is None,"clear pointer selection",child)
        # Real AT-SPI activation is separately verified, not just a mouse.
        cell = grid(app)[0]["E2"][0]
        iface = cell.get_action_iface()
        assert iface is not None and iface.get_n_actions() > 0, "no real grid cell AT action"
        available = [iface.get_action_name(i).lower() for i in range(iface.get_n_actions())]
        index = next(i for i,n in enumerate(available) if n in ("click","activate","press"))
        assert iface.do_action(index)
        probe_until(lambda:any(e["selected"]==12 for e in events(log)), "AT selection", child)
        probe_until(lambda:actual_focus(app)==["E2 white pawn"], "AT focus", child)
        checks["native_atspi_activation"] = available
        # Native keyboard input, not calling the pure model from the test.
        key("Up","Up")
        probe_until(lambda:actual_focus(app)==["E4 empty"], "keyboard roving focus E4", child)
        screen(window,output/"keyboard-focus.png")
        keyboard_blue=focus_pixels(app,"E4",output/"keyboard-focus.png")
        assert keyboard_blue >= 50, f"keyboard focus not visibly rendered: {keyboard_blue}"
        checks["focus_indicator_pixels"]={"pointer_blue":pointer_blue,"keyboard_blue":keyboard_blue}
        before_key = len(events(log))
        key("Return")
        probe_until(lambda:position(app,"E4","E4 white pawn") and position(app,"E2","E2 empty"),"checked e2e4",child)
        # A physical activation must have exactly one semantic select dispatch,
        # not a direct key-down plus a framework-generated key-up click.
        time.sleep(.25)
        select_events = [event for event in events(log)[before_key:] if event["event"] == "select"]
        assert len(select_events) == 1, f"one Enter, one selection transaction: {select_events}"
        assert position(app,"E4","E4 white pawn") and position(app,"E2","E2 empty")
        checks["single_enter_activation"] = True
        e4 = probe_until(lambda: (h if (h := event_hash(log,"select")) and h != before else None), "move event hash", child)
        assert e4 != before
        checks["keyboard_move_sha256"] = e4
        # Space must use the same single activation owner. Exercise selecting
        # and deselecting the black pawn without changing the actual board.
        key("Up", "Up", "Up")
        probe_until(lambda:actual_focus(app)==["E7 black pawn"], "native focus E7", child)
        for expected in (52, None):
            before_space = len(events(log))
            key("space")
            probe_until(lambda:len(events(log))>before_space and events(log)[-1]["selected"]==expected,
                        "single Space selection toggle", child)
            time.sleep(.25)
            selected_events = [event for event in events(log)[before_space:] if event["event"]=="select"]
            assert len(selected_events)==1 and selected_events[0]["selected"]==expected
            assert events(log)[-1]["board96_sha256"]==e4
            assert actual_focus(app)==["E7 black pawn"]
        key("Down", "Down", "Down")
        probe_until(lambda:actual_focus(app)==["E4 white pawn"], "restore E4 roving focus", child)
        checks["single_space_activation"] = True
        key("Tab")
        probe_until(lambda:not actual_focus(app), "single roving Tab exit",child)
        key("shift+Tab")
        probe_until(lambda:actual_focus(app)==["E4 white pawn"], "Tab re-enters current square",child)
        checks["one_tab_stop_and_reentry"] = True
        # Real OS drag from e7 to e5. Must observe an actual drop event.
        cells,_ = grid(app)
        sx,sy = center(cells["E7"][0]); tx,ty = center(cells["E5"][0])
        command("xdotool","mousemove","--window",window,sx,sy,"mousedown",1,"sleep","0.15",
                "mousemove","--window",window,sx,sy+12,"sleep","0.15",
                "mousemove","--window",window,tx,ty,"sleep","0.15","mouseup",1)
        probe_until(lambda:position(app,"E5","E5 black pawn") and position(app,"E7","E7 empty"),"real e7e5 drag",child)
        drag = probe_until(lambda:event_hash(log,"drag-drop"),"real drop event",child)
        assert drag not in (before,e4)
        checks["drag_move_sha256"] = drag
        screen(window, output/"moves.png")
        mouse_click(window, button(app,"Undo"))
        probe_until(lambda:event_hash(log,"undo")==e4,"exact undo parity",child)
        mouse_click(window, button(app,"Undo"))
        probe_until(lambda:event_hash(log,"undo")==before,"exact starting board restored",child)
        mouse_click(window, button(app,"Redo"))
        probe_until(lambda:event_hash(log,"redo")==e4,"exact redo parity",child)
        checks["undo_redo"] = True
        initial_bounds = snapshot(app)["squares"]["A1"]["bounds"]
        mouse_click(window, button(app,"Flip board"))
        probe_until(lambda:snapshot(app)["squares"]["A1"]["bounds"]!=initial_bounds,"actual flip geometry",child)
        assert position(app,"E4","E4 white pawn")
        screen(window, output/"flipped.png")
        mouse_click(window, button(app,"High contrast"))
        probe_until(lambda:button(app,"Standard contrast"),"contrast control",child)
        screen(window, output/"high-contrast.png")
        mouse_click(window, button(app,"200% text"))
        probe_until(lambda:button(app,"100% text"),"text scale control",child)
        command("xdotool","windowsize","--sync",window,760,850)
        time.sleep(.25)
        checks["scale_200_fit"] = probe_until(lambda: stable_layout(app, log, 200), "200% measured fit", child)
        checks["scale_200_status_bounds"] = visible_named_control(app, window, "Black orientation · Black to move")
        checks["scale_200_control_bounds"] = visible_named_control(app, window, "100% text")
        assert checks["scale_200_status_bounds"][3] >= 1.5 * checks["standard_status_bounds"][3]
        assert checks["scale_200_control_bounds"][3] >= 1.5 * checks["standard_control_bounds"][3]
        verify_grid_geometry(app,window,report,"scale_200_grid")
        checks["scale_200_toolbar"] = compact_toolbar(app, window, 200, contrast=True)
        screen(window,output/"scale-200.png")
        checks["scale_200_glyph_pixels"] = visible_glyphs(output/"scale-200.png", checks["scale_200_toolbar"])
        checks["flip_contrast_and_200_geometry"] = True
        report["standard_final_tree"] = snapshot(app)
        mouse_click(window, button(app, "100% text"))
        command("xdotool","windowsize","--sync",window,360,420)
        time.sleep(.25)
        checks["narrow_fit"] = probe_until(lambda: stable_layout(app, log, 100), "narrow measured fit", child)
        g = dict(line.split("=", 1) for line in command("xdotool", "getwindowgeometry", "--shell", window).splitlines() if "=" in line)
        assert int(g["WIDTH"]) == 360 and int(g["HEIGHT"]) == 420, g
        checks["narrow_status_bounds"] = visible_named_control(app, window, "Black orientation · Black to move")
        verify_grid_geometry(app,window,report,"narrow_grid")
        checks["narrow_toolbar"] = compact_toolbar(app, window, 100, contrast=True)
        screen(window,output/"narrow.png")
        checks["narrow_glyph_pixels"] = visible_glyphs(output/"narrow.png", checks["narrow_toolbar"])
    finally:
        stop(child)

def promotion(binary, output, report):
    child, app, window, log = start(binary,output,"promotion","7k/P7/8/8/8/8/8/7K w - - 0 1")
    try:
        before = probe_until(lambda:event_hash(log,"initial"),"promotion start",child)
        initial_fit = probe_until(lambda:stable_layout(app,log,100),"promotion initial layout",child)
        def request():
            mouse_click(window, grid(app)[0]["A7"][0])
            mouse_click(window, grid(app)[0]["A8"][0])
            probe_until(lambda:button(app,"Queen"),"real promotion dialog",child)
            assert event_hash(log,"select")==before
            assert position(app,"A7","A7 white pawn",False) and position(app,"A8","A8 empty",False)
            fit = probe_until(lambda:f if (f := stable_layout(app,log,100,False)) and f["slot_height"] < initial_fit["slot_height"] else None,
                              "measured modal board fit",child)
            report["checks"]["promotion_modal_fit"] = fit
            visible_named_control(app,window,"Queen")
        request()
        screen(window,output/"promotion.png")
        for _ in range(6):
            key("Tab")
            probe_until(lambda: any(name in ("Queen","Rook","Bishop","Knight","Cancel") and state.contains(Atspi.StateType.FOCUSED)
                        for _,role,name,state in tree(app) if role=="push button"), "native focus trap",child)
        key("Escape")
        probe_until(lambda:actual_focus(app)==["A7 white pawn"],"promotion cancellation returns focus",child)
        assert event_hash(log,"promotion")==before
        probe_until(lambda:f if (f := stable_layout(app,log,100)) and f["slot_height"] == initial_fit["slot_height"] else None,
                    "restored board slot after modal",child)
        request()
        key("q")
        probe_until(lambda:position(app,"A8","A8 white queen") and position(app,"A7","A7 empty"),"explicit keyboard Queen",child)
        changed = probe_until(lambda:(h if (h := event_hash(log,"promotion")) and h != before else None),"promotion result hash",child)
        assert changed != before
        report["checks"]["explicit_promotion_and_escape"] = changed
        screen(window,output/"promoted.png")
    finally:
        stop(child)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary",type=Path); parser.add_argument("output",type=Path)
    args=parser.parse_args()
    if os.environ.get("GB_TEST_DISPOSABLE_X11") != "1" or not os.environ.get("DISPLAY") or not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        raise SystemExit("Run only in a disposable Xvfb/private D-Bus session")
    output=args.output.resolve(); output.mkdir(parents=True,exist_ok=True)
    result={"status":"failed","scope":"Actual X11 and AT-SPI in isolated test session; no screen-reader speech", "checks":{}}
    try:
        # Enable AT on this explicitly private session bus only.
        bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
        for property_name in ("IsEnabled","ScreenReaderEnabled"):
            bus.call_sync("org.a11y.Bus","/org/a11y/bus","org.freedesktop.DBus.Properties","Set",
                          GLib.Variant("(ssv)",("org.a11y.Status",property_name,GLib.Variant("b",True))),
                          None,Gio.DBusCallFlags.NONE,5000,None)
        Atspi.init()
        standard(args.binary.resolve(),output,result)
        promotion(args.binary.resolve(),output,result)
        result["status"]="passed"
    except BaseException as error:
        result["failure"]=str(error)
        raise
    finally:
        (output/"native-x11-report.json").write_text(json.dumps(result,indent=2)+"\n")
    assert result["status"]=="passed"

if __name__=="__main__":
    main()
