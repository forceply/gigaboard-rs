#!/usr/bin/env python3
"""Experimental matched native *single-board* X11 response benchmark.

Use only disposable Xvfb/private D-Bus. Both binaries must be built from
the exact qualified public adapters, not downloaded arbitrary executables.
No physical presentation, multi-board, native screen-reader speech,
whole-application viewport parity, or toolkit winner is inferred.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import time

from PIL import Image
import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, Gio, GLib

PINNED = {
    "gpui": {
        "source": "67702e91d007efd68d70f973ea27ee291b8edc17",
        "tree": "68a34841a373e05c6665c529ca371b64341c84f6",
        "title": "GigaBoard Rust · GPUI prototype",
        "lock_git_blob": "181974767655c8f9be258342fe3ba6b9be113bed",
        "shared_model_git_blob": "7ec1d93c8a3ce60a939cf6c64341bcc2baa61b2a",
    },
    "egui": {
        "source": "858c9c786db9fd3cb1facc0165fadc47bf16cf63",
        "tree": "98e387bdb318bc2656a392aac483b690f8b70182",
        "title": "GigaBoard Native • egui",
        "lock_git_blob": "3d9befade0d1a16b16d6ada6fc6cf261ead89dc4",
        "shared_model_git_blob": "7ec1d93c8a3ce60a939cf6c64341bcc2baa61b2a",
    },
}
START = "7ddfbb59a142bf0a7f916d16a444d79b126b775527a973230b8419c8c8876fed"
E4 = "51591c0c064a84f80044370e157e60924247d3d4241a5290c85b189ac0938b58"
CELL = re.compile(r"^([A-H][1-8]) (?:empty|(?:white|black) (?:pawn|knight|bishop|rook|queen|king))$")
SQUARES = {f"{c}{r}" for c in "ABCDEFGH" for r in range(1, 9)}
TARGET = 512
ORIGINS = [(120, 90), (320, 210)]
ORDER = [("gpui","egui"), ("egui","gpui"), ("egui","gpui"), ("gpui","egui")]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def command(*args):
    return subprocess.check_output([str(a) for a in args], text=True, timeout=12).strip()


def wait(predicate, label, child, timeout=20):
    deadline = time.monotonic()+timeout
    last = None
    while time.monotonic()<deadline:
        assert child.poll() is None, f"{label}: child exited {child.returncode}"
        try:
            last=predicate()
            if last:
                return last
        except (AssertionError, GLib.Error, RuntimeError, subprocess.CalledProcessError) as exc:
            last=str(exc)
        time.sleep(.12)
    raise AssertionError(f"{label}: {last!r}")


def nodes(root):
    queue=[root]
    seen=0
    while queue:
        seen+=1
        assert seen<500
        node=queue.pop(0)
        yield node,node.get_role_name(),node.get_name(),node.get_state_set()
        for i in range(node.get_child_count()):
            child=node.get_child_at_index(i)
            if child:
                queue.append(child)


def owned_app(pid):
    desktop=Atspi.get_desktop(0)
    matches=[]
    for i in range(desktop.get_child_count()):
        node=desktop.get_child_at_index(i)
        if node and node.get_process_id()==pid:
            matches.append(node)
    assert len(matches)<=1
    return matches[0] if matches else None


def rect(node, space):
    component=node.get_component_iface()
    assert component is not None
    r=component.get_extents(space)
    return [r.x,r.y,r.width,r.height]


def geometry(window):
    info=dict(line.split("=",1) for line in command(
        "xdotool","getwindowgeometry","--shell",window
    ).splitlines() if "=" in line)
    return [int(info[k]) for k in ("X","Y","WIDTH","HEIGHT")]


def semantic_grid(app, window):
    grids=[n for n,role,name,_ in nodes(app) if role in ("table","tree table") and name=="Chessboard"]
    assert len(grids)==1, "one actual semantic board required"
    x,y,w,h=geometry(window)
    entries={}
    for node,role,name,state in nodes(grids[0]):
        if role!="table cell":
            continue
        m=CELL.fullmatch(name or "")
        assert m and m.group(1) not in entries
        assert state.contains(Atspi.StateType.FOCUSABLE)
        local=rect(node,Atspi.CoordType.WINDOW)
        screen=rect(node,Atspi.CoordType.SCREEN)
        lx,ly,lw,lh=local
        assert min(lw,lh)>=16 and abs(lw-lh)<=2
        assert -2<=lx and -2<=ly and lx+lw<=w+2 and ly+lh<=h+2
        entries[m.group(1)]={"name":name,"local":local,"screen":screen}
    assert set(entries)==SQUARES
    assert len({tuple(v["local"][:2]) for v in entries.values()})==64
    locals_=[v["local"] for v in entries.values()]
    left=min(v[0] for v in locals_); top=min(v[1] for v in locals_)
    right=max(v[0]+v[2] for v in locals_); bottom=max(v[1]+v[3] for v in locals_)
    offsets=[[v["screen"][0]-v["local"][0],v["screen"][1]-v["local"][1]] for v in entries.values()]
    return {"cells":entries,"board":[left,top,right-left,bottom-top],"window":[x,y,w,h],
            "screen_contract":all(abs(ox-x)<=2 and abs(oy-y)<=2 for ox,oy in offsets),
            "screen_alias":all(v["screen"]==v["local"] for v in entries.values())}


def own_window(child,app,title):
    found=[]
    result=subprocess.run(["xdotool","search","--onlyvisible","--pid",str(child.pid)],
                          capture_output=True,text=True,timeout=12)
    assert result.returncode in (0,1)
    for w in sorted(set(result.stdout.split())):
        try:
            if command("xdotool","getwindowpid",w)==str(child.pid) and command("xdotool","getwindowname",w)==title:
                semantic_grid(app,w)
                found.append(w)
        except (AssertionError,subprocess.CalledProcessError,GLib.Error):
            continue
    assert len(found)<=1, f"ambiguous titled semantic window {found}"
    return found[0] if found else None


def undo_button(app):
    items=[n for n,r,name,state in nodes(app) if r=="push button" and name=="Undo"
           and state.contains(Atspi.StateType.ENABLED)]
    assert len(items)==1
    return rect(items[0],Atspi.CoordType.WINDOW)


def stable_grid(app,window,child,expected_size=None):
    last=None; consecutive=0
    def observe():
        nonlocal last,consecutive
        current=semantic_grid(app,window)
        key=(current["board"],current["window"])
        if expected_size and current["window"][2:]!=expected_size:
            consecutive=0
            return None
        consecutive=consecutive+1 if key==last else 1
        last=key
        return current if consecutive>=3 else None
    return wait(observe,"stable native semantic geometry",child)


def fit_board(app,window,child):
    # Fit actual visible board pixel area. Different surrounding chrome may
    # require slightly different outer widths; record rather than hide.
    width,height=TARGET+96,TARGET+320
    for _ in range(10):
        command("xdotool","windowsize","--sync",window,width,height)
        fitted=stable_grid(app,window,child,[width,height])
        bw,bh=fitted["board"][2:]
        if abs(bw-TARGET)<=1 and abs(bh-TARGET)<=1:
            return fitted
        assert abs(bw-bh)<=2
        width+=TARGET-bw
        assert TARGET<=width<=TARGET+180, (width,bw)
    raise AssertionError(f"could not match actual board extent: {fitted['board']}")


def capture(window,board):
    x,y,w,h=board
    start=time.monotonic_ns()
    data=subprocess.check_output(["import","-window",str(window),"-crop",f"{w}x{h}+{x}+{y}",
                                  "-depth","8","rgb:-"],timeout=12)
    end=time.monotonic_ns()
    assert len(data)==w*h*3, f"capture byte size {len(data)} vs {w*h*3}"
    return data,start,end


def roi_rect(board, cell):
    x,y,w,h=cell
    bx,by,_,_=board
    # Center half-square captures the piece or destination dot rather than
    # unrelated chrome, highlights, or coordinates.
    left=x-bx+w//4; top=y-by+h//4
    return [left,top,w//2,h//2]


def changed_pixels(before,after,width,roi):
    x,y,w,h=roi
    count=0
    for row in range(y,y+h):
        for col in range(x,x+w):
            offset=(row*width+col)*3
            if any(abs(before[offset+i]-after[offset+i])>15 for i in range(3)):
                count+=1
    return count


def valid_board_image(image,grid):
    board=grid["board"]; width=board[2]
    # Two known unoccupied centers in the untouched start position.
    for square,expected in (("A3",(118,150,86)),("A4",(238,238,210))):
        x,y,w,h=grid["cells"][square]["local"]
        offset=((y-board[1]+h//2)*width+x-board[0]+w//2)*3
        assert all(abs(a-b)<=15 for a,b in zip(image[offset:offset+3],expected))


class AuditReader:
    def __init__(self,path):
        self.file=path.open("rb")
        self.partial=b""
        self.latest=None
    def read(self):
        data=self.partial+self.file.read()
        parts=data.split(b"\n")
        self.partial=parts.pop()
        for line in parts:
            if line.startswith(b'{"'):
                record=json.loads(line)
                if record.get("type")=="native-ui-event":
                    self.latest=record
        return self.latest
    def close(self):
        self.file.close()


def state_matches(record,digest,selected):
    return record is not None and record["board96_sha256"]==digest and record["selected"]==selected


def stable_capture(window,board,child):
    previous=None
    def sample():
        nonlocal previous
        now,_,_=capture(window,board)
        result=now if now==previous else None
        previous=now
        return result
    return wait(sample,"stable board pixels",child)


def pointer(window,bounds):
    x,y,w,h=bounds
    command("xdotool","mousemove","--window",window,x+w//2,y+h//2)


def measured_action(app,window,grid,reader,child,action,target,roi_squares,digest,selected,proof=None):
    # Do not time a changed layout, since matched board pixels and true
    # stable actionable geometry are part of the comparison contract.
    current=stable_grid(app,window,child)
    assert current["board"]==grid["board"] and current["window"]==grid["window"], (action,current["board"],grid["board"])
    assert all(current["cells"][sq]["local"]==grid["cells"][sq]["local"] for sq in SQUARES)
    board=grid["board"]
    pointer(window,target)
    before=stable_capture(window,board,child)
    regions=[roi_rect(board,grid["cells"][s]["local"]) for s in roi_squares]
    start=time.monotonic_ns()
    command("xdotool","click",1)
    dispatch_end=time.monotonic_ns()
    captures=[]
    deadline=time.monotonic()+8
    while time.monotonic()<deadline:
        assert child.poll() is None
        after,cap_start,cap_end=capture(window,board)
        state=reader.read()
        observed_end=time.monotonic_ns()
        counts=[changed_pixels(before,after,board[2],r) for r in regions]
        captures.append({"start_ms":(cap_start-start)/1e6,"end_ms":(cap_end-start)/1e6,
                         "roi_changed_pixels":counts,"observed_digest":state and state.get("board96_sha256")})
        if min(counts)>=16 and state_matches(state,digest,selected):
            observed=stable_grid(app,window,child)
            assert observed["board"]==grid["board"] and observed["window"]==grid["window"]
            assert all(observed["cells"][sq]["local"]==grid["cells"][sq]["local"] for sq in SQUARES)
            result={"action":action,"elapsed_ms":(observed_end-start)/1e6,
                    "dispatch_ms":(dispatch_end-start)/1e6,"captures":captures,
                    "before_pixels_sha256":sha(before),"after_pixels_sha256":sha(after),
                    "board96_sha256":digest,"selected":selected}
            if proof:
                for label,pixels in (("before",before),("after",after)):
                    path=Path(str(proof)+"-"+label+".png")
                    Image.frombytes("RGB",(board[2],board[3]),pixels).save(path)
                    result[label+"_proof_png"]={"name":path.name,"sha256":sha(path.read_bytes())}
            return result
        time.sleep(.005)
    raise AssertionError(f"{action}: real visual/state contract not satisfied: {captures[-3:]}")


def process_stats(pid):
    values={}
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        for key in ("VmRSS","VmHWM"):
            if line.startswith(key+":"):
                values[key+"_KiB"]=int(line.split()[1])
    fields=Path(f"/proc/{pid}/stat").read_text().rsplit(")",1)[1].split()
    values["cpu_ticks"]=int(fields[11])+int(fields[12])
    return values


def stop(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=3)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=3)


def session(tool,binary,out,warmups,iterations,idle,block,save):
    log=out/f"{block}-{tool}.log"
    started=time.monotonic_ns()
    with log.open("w") as file:
        child=subprocess.Popen([str(binary),"--audit"],stdout=file,stderr=subprocess.STDOUT)
    reader=AuditReader(log)
    try:
        app=wait(lambda:owned_app(child.pid),"actual AT-SPI PID",child,25)
        window=wait(lambda:own_window(child,app,PINNED[tool]["title"]),"unique same-PID/titled/semantic window",child)
        command("xdotool","windowraise",window,"windowfocus","--sync",window)
        wait(lambda:state_matches(reader.read(),START,None),"initial exact Board96",child)
        initial_grid=stable_grid(app,window,child)
        initial_image=stable_capture(window,initial_grid["board"],child)
        valid_board_image(initial_image,initial_grid)
        # This startup is individual and uses each prototype's unmatched
        # initial viewport, not a fair cold startup comparison.
        startup_ms=(time.monotonic_ns()-started)/1e6
        origin_receipts=[]
        for px,py in ORIGINS:
            command("xdotool","windowmove","--sync",window,px,py)
            moved=stable_grid(app,window,child)
            assert moved["window"][:2]==[px,py], moved["window"]
            origin_receipts.append(moved)
        assert origin_receipts[0]["cells"]["E2"]["local"]==origin_receipts[1]["cells"]["E2"]["local"]
        # Restore a common nonzero origin; root window geometry is admitted
        # by actual X11 and independent semantic local rectangle, not title alone.
        command("xdotool","windowmove","--sync",window,120,90)
        grid=fit_board(app,window,child)
        assert grid["window"][:2]==[120,90]
        image=stable_capture(window,grid["board"],child)
        valid_board_image(image,grid)
        calibration=[]
        for _ in range(20):
            _,a,b=capture(window,grid["board"]); calibration.append((b-a)/1e6)
        row={"type":"session","toolkit":tool,"block":block,"individual_startup_ms":startup_ms,
             "initial_window":initial_grid["window"],"grid":grid,"origin_receipts":origin_receipts,
             "capture_calibration_ms":calibration,"initial_resource":process_stats(child.pid)}
        save(row)
        for j in range(warmups+iterations):
            # Identical actual native pointer workflow and exact shared model
            # digest. Coordinates never invoke a model shortcut.
            for name,target,rois,digest,selected in (
                ("select_e2",grid["cells"]["E2"]["local"],["E3"],START,12),
                ("move_e2e4",grid["cells"]["E4"]["local"],["E2","E4"],E4,None),
                ("undo",undo_button(app),["E2","E4"],START,None),
            ):
                proof=out/f"{block}-{tool}-{name}" if j==warmups else None
                sample=measured_action(app,window,grid,reader,child,name,target,rois,digest,selected,proof)
                save(dict(sample,type="action",toolkit=tool,block=block,iteration=j,warmup=j<warmups))
            save({"type":"resources","toolkit":tool,"block":block,"iteration":j,**process_stats(child.pid)})
        before=process_stats(child.pid); t=time.monotonic_ns()
        time.sleep(idle)
        after=process_stats(child.pid); elapsed=(time.monotonic_ns()-t)/1e9
        save({"type":"idle","toolkit":tool,"block":block,"duration_s":elapsed,"before":before,"after":after,
              "cpu_percent_one_core":100*(after["cpu_ticks"]-before["cpu_ticks"])/os.sysconf("SC_CLK_TCK")/elapsed})
    finally:
        reader.close()
        stop(child)


def verify_provenance(path,binary,tool):
    provenance=json.loads(path.read_text())
    assert provenance["source"]==PINNED[tool]["source"] and provenance["tree"]==PINNED[tool]["tree"]
    assert provenance["binary_sha256"]==sha(binary.read_bytes())
    assert provenance["lock_git_blob"]==PINNED[tool]["lock_git_blob"]
    assert provenance["shared_model_git_blob"]==PINNED[tool]["shared_model_git_blob"]
    for field in ("compiler","target","profile","build_flags","dependency_graph_sha256"):
        assert field in provenance
    assert provenance["profile"]=="release"
    assert re.fullmatch("[0-9a-f]{64}",provenance["dependency_graph_sha256"])
    return provenance


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for tool in PINNED:
        p.add_argument("--"+tool,type=Path,required=True)
        p.add_argument("--"+tool+"-provenance",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--warmups",type=int,default=10)
    p.add_argument("--iterations",type=int,default=100)
    p.add_argument("--idle",type=int,default=30)
    a=p.parse_args()
    assert 1<=a.warmups<=10 and 1<=a.iterations<=100 and 1<=a.idle<=30
    if (os.environ.get("GB_TEST_DISPOSABLE_X11")!="1" or not os.environ.get("DISPLAY")
            or not os.environ.get("DBUS_SESSION_BUS_ADDRESS")
            or os.environ.get("GDK_BACKEND")!="x11" or os.environ.get("LIBGL_ALWAYS_SOFTWARE")!="1"):
        raise SystemExit("Run only in a disposable software-rendered Xvfb/private D-Bus session")
    out=a.output.resolve(); out.mkdir(parents=True,exist_ok=False)
    summary={"status":"failed","scope":"actual native single-board virtual X11 external observed pixels+Board96; matched board pixels only",
             "full_measurement":a.warmups==10 and a.iterations==100 and a.idle==30,
             "order":ORDER,"target_board":TARGET,"pins":PINNED,
             "warmups":a.warmups,"iterations":a.iterations,
             "host":command("uname","-a"),
             "cpu_models":sorted({l.split(":",1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name")}),
             "cpu_count":os.cpu_count(),"total_memory":Path("/proc/meminfo").read_text().splitlines()[0],
             "software_rendering_requested":True,"provenance":{}}
    samples=[]
    with (out/"raw.jsonl").open("x") as raw:
        def save(record):
            raw.write(json.dumps(record,separators=(",",":"))+"\n"); raw.flush()
            if record.get("type")=="action" and not record["warmup"]:
                samples.append(record)
        try:
            for tool in PINNED:
                summary["provenance"][tool]=verify_provenance(getattr(a,tool+"_provenance"),getattr(a,tool),tool)
            first,second=(summary["provenance"][tool] for tool in PINNED)
            for field in ("compiler","target","profile","build_flags"):
                assert first[field]==second[field], f"unmatched build {field}"
            bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
            for prop in ("IsEnabled","ScreenReaderEnabled"):
                bus.call_sync("org.a11y.Bus","/org/a11y/bus","org.freedesktop.DBus.Properties","Set",
                              GLib.Variant("(ssv)",("org.a11y.Status",prop,GLib.Variant("b",True))),
                              None,Gio.DBusCallFlags.NONE,5000,None)
            Atspi.init()
            for number,order in enumerate(ORDER):
                for tool in order:
                    session(tool,getattr(a,tool).resolve(),out,a.warmups,a.iterations,a.idle,number,save)
            summary["timings"]={}
            for tool in PINNED:
                summary["timings"][tool]={}
                for action in ("select_e2","move_e2e4","undo"):
                    values=sorted(r["elapsed_ms"] for r in samples if r["toolkit"]==tool and r["action"]==action)
                    assert len(values)==len(ORDER)*a.iterations
                    summary["timings"][tool][action]={"count":len(values),"p50_ms":statistics.median(values),
                        "p95_ms":values[(95*len(values)+99)//100-1],"p99_ms":values[(99*len(values)+99)//100-1]}
            summary["paired_block_medians"]={}
            for action in ("select_e2","move_e2e4","undo"):
                pairs=[]
                for block in range(len(ORDER)):
                    medians={tool:statistics.median(r["elapsed_ms"] for r in samples
                              if r["toolkit"]==tool and r["action"]==action and r["block"]==block)
                             for tool in PINNED}
                    pairs.append(dict(medians,block=block,gpui_over_egui=medians["gpui"]/medians["egui"]))
                summary["paired_block_medians"][action]=pairs
            summary["status"]="observed"
        except BaseException as exc:
            summary["failure"]=str(exc)
            raise
        finally:
            (out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")


if __name__=="__main__":
    main()
