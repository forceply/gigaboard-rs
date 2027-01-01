#!/usr/bin/env python3
"""One isolated X11/AT-SPI geometry proof. No synthetic movement notification."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from native_board_benchmark import (Atspi, Gio, GLib, PersistentX11, command,
                                    owned_app, nodes, rect, stop, wait)
from Xlib import X
from Xlib.protocol.event import ClientMessage

def frames(log):
    return [json.loads(line) for line in log.read_bytes().split(b"\n")[:-1]
            if line.startswith(b'{"') and b'"origin-witness-frame"' in line]

def button(app):
    found=[n for n,role,name,state in nodes(app)
           if role=="push button" and name=="Origin probe" and state.contains(Atspi.StateType.ENABLED)]
    assert len(found)==1
    return found[0]

def unique_window(child,title):
    result=subprocess.run(["xdotool","search","--onlyvisible","--pid",str(child.pid)],
                          capture_output=True,text=True,timeout=12)
    assert result.returncode in (0,1)
    found=[]
    for w in set(result.stdout.split()):
        try:
            if command("xdotool","getwindowpid",w)==str(child.pid) and command("xdotool","getwindowname",w)==title:
                found.append(w)
        except subprocess.CalledProcessError:
            continue
    assert len(found)<=1
    return found[0] if found else None

def actual(x11,win):
    w,_=x11.window(win)
    geom=w.get_geometry()
    origin=x11.root.translate_coords(w,0,0)
    assert origin.same_screen
    return [int(origin.x),int(origin.y),int(geom.width),int(geom.height)]

def wm_identity(x11):
    atom=x11.conn.intern_atom("_NET_SUPPORTING_WM_CHECK")
    prop=x11.root.get_full_property(atom,X.AnyPropertyType)
    if not prop:
        return None
    assert len(prop.value)==1
    owner=x11.conn.create_resource_object("window",int(prop.value[0]))
    check=owner.get_full_property(atom,X.AnyPropertyType)
    assert check is not None and list(check.value)==[owner.id]
    name=owner.get_full_property(x11.conn.intern_atom("_NET_WM_NAME"),X.AnyPropertyType)
    return {"window":owner.id,"name":name.value.decode(errors="strict") if name else None}

def drain(x11):
    result=[]
    x11.conn.sync()
    while x11.conn.pending_events():
        event=x11.conn.next_event()
        if event.type==X.ConfigureNotify:
            result.append({"send_event":bool(event.send_event),"x":event.x,"y":event.y,
                           "width":event.width,"height":event.height})
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("binary", type=Path)
    p.add_argument("kind", choices=["egui","gpui"])
    p.add_argument("mode", choices=["bare","managed"])
    p.add_argument("scale", type=int, choices=[1,2])
    p.add_argument("output", type=Path)
    p.add_argument("log", type=Path)
    a=p.parse_args()
    assert os.environ.get("GB_TEST_DISPOSABLE_X11")=="1" and os.environ.get("DISPLAY") and os.environ.get("DBUS_SESSION_BUS_ADDRESS")
    bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
    for prop in ("IsEnabled","ScreenReaderEnabled"):
        bus.call_sync("org.a11y.Bus","/org/a11y/bus","org.freedesktop.DBus.Properties","Set",
                      GLib.Variant("(ssv)",("org.a11y.Status",prop,GLib.Variant("b",True))),
                      None,Gio.DBusCallFlags.NONE,5000,None)
    Atspi.init()
    x11=PersistentX11()
    title=("GPUI" if a.kind=="gpui" else "egui")+" accessibility origin witness"
    wm=wm_identity(x11)
    assert (wm is not None)==(a.mode=="managed")
    if wm:
        assert "openbox" in wm["name"].lower()
    report={"status":"failed","kind":a.kind,"mode":a.mode,"requested_scale":a.scale,"wm":wm,"actions":[]}
    with a.log.open("w") as log:
        child=subprocess.Popen([str(a.binary.resolve())],stdout=log,stderr=subprocess.STDOUT)
    try:
        app=wait(lambda:owned_app(child.pid),"actual witness PID",child,25)
        win=wait(lambda:unique_window(child,title),"exact titled window",child)
        w,_=x11.window(win)
        parent=w.query_tree().parent.id
        if wm:
            parent=wait(lambda: w.query_tree().parent.id if w.query_tree().parent.id!=x11.root.id else None,
                        "WM client reparented",child)
        assert (parent!=x11.root.id)==bool(wm)
        report["client_parent"]=parent
        w.change_attributes(event_mask=X.StructureNotifyMask)
        x11.conn.sync()
        wait(lambda:frames(a.log),"first witness render",child)
        assert frames(a.log)[-1]["pixels_per_point"]==a.scale, "actual native scale differs"
        initial=actual(x11,win)
        operations=[("initial",None,None),("move1",(100,80),None),
                    ("resize",None,(380*a.scale,260*a.scale)),
                    ("move2",(310,220),None),
                    ("move_resize",(180,140),(360*a.scale,250*a.scale))]
        for name,position,size in operations:
            before=actual(x11,win)
            drain(x11)
            prev_log=len(a.log.read_bytes())
            if position or size:
                if wm:
                    # EWMH _NET_MOVERESIZE_WINDOW request to the actual WM,
                    # not an artificial ConfigureNotify from the harness.
                    flags=1 | (1<<12)
                    if position: flags|=(1<<8)|(1<<9)
                    if size: flags|=(1<<10)|(1<<11)
                    x,y=position or before[:2]
                    width,height=size or before[2:]
                    request=ClientMessage(window=w, client_type=x11.conn.intern_atom("_NET_MOVERESIZE_WINDOW"),
                                          data=(32,[flags,x,y,width,height]))
                    x11.root.send_event(request,event_mask=X.SubstructureRedirectMask|X.SubstructureNotifyMask)
                else:
                    args={}
                    if position: args.update(x=position[0],y=position[1])
                    if size: args.update(width=size[0],height=size[1])
                    w.configure(**args)
                x11.conn.flush()
            def arrived():
                g=actual(x11,win)
                if position and g[:2]==before[:2]: return None
                if size and g[2:]==before[2:]: return None
                return g
            geom=wait(arrived,"actual requested native geometry change",child)
            if name != "initial": assert geom[0]>0 and geom[1]>0
            # Require stable actual client geometry; never use requested outer coordinates.
            time.sleep(.15)
            assert actual(x11,win)==geom
            row={"name":name,"requested_position":position,"requested_size":size,
                 "before":before,"actual_client":geom,"observations":[],"configure_events":drain(x11)}
            report["actions"].append(row)
            start=time.monotonic()
            def sample(phase):
                assert actual(x11,win)==geom
                n=button(app)
                local,screen=rect(n,Atspi.CoordType.WINDOW),rect(n,Atspi.CoordType.SCREEN)
                lx,ly,lw,lh=local
                assert 0<=lx and 0<=ly and min(lw,lh)>=12 and lx+lw<=geom[2] and ly+lh<=geom[3]
                assert local[2:]==screen[2:]
                offset=[screen[0]-lx,screen[1]-ly]
                return {"phase":phase,"seconds_since_geometry_observed":time.monotonic()-start,
                        "local":local,"screen":screen,"offset":offset,
                        "contract":all(abs(x-y)<=2 for x,y in zip(offset,geom[:2])),
                        "frame":frames(a.log)[-1]}
            for delay in (0.,.25,1.,2.):
                time.sleep(max(0.,start+delay-time.monotonic()))
                row["observations"].append(wait(lambda:sample(f"before_{delay}"),"native AT sample",child,3))
            x11.pointer(win,rect(button(app),Atspi.CoordType.WINDOW),geom)
            time.sleep(.25)
            row["observations"].append(sample("after_pointer"))
            prev=frames(a.log)[-1]
            row["click_dispatch"]=x11.click()
            wait(lambda:frames(a.log)[-1]["clicks"]==prev["clicks"]+1,"actual button click",child)
            assert frames(a.log)[-1]["frames"]>prev["frames"]
            for delay in (.25,1.):
                time.sleep(delay)
                row["observations"].append(sample(f"after_click_{delay}"))
            row["configure_events"]+=drain(x11)
            row["accesskit_event_log"]=[s for s in a.log.read_bytes()[prev_log:].decode(errors="replace").splitlines()
                                        if s.startswith("ORIGIN_EVENT ")]
        assert len({tuple(row["actual_client"][:2]) for row in report["actions"]})>=3
        report["status"]="observed"
        report["screen_origin_contract"]=all(o["contract"] for r in report["actions"] for o in r["observations"])
    except BaseException as exc:
        report["failure"]=str(exc)
        raise
    finally:
        stop(child)
        x11.close()
        a.output.write_text(json.dumps(report,indent=2)+"\n")

if __name__=="__main__":
    main()
