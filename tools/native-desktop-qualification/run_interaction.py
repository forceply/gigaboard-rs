#!/usr/bin/env python3
"""Actual native input and independent AX/UIA + Board96 audit gate.
No model invocation, permission grants, or screen-reader listening claims.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from check_board import initial_board, rows, fit
from run_pilot import collect, dump

START="7ddfbb59a142bf0a7f916d16a444d79b126b775527a973230b8419c8c8876fed"
E4="51591c0c064a84f80044370e157e60924247d3d4241a5290c85b189ac0938b58"
QUEEN="ae1a32a0fa5f096d89e82fc46c2dc485b5a50e69161e74b797851c9b788d424c"
PROMOTION="7k/P7/8/8/8/8/8/7K w - - 0 1"
CHOICES={"Queen","Rook","Bishop","Knight","Cancel"}


def golden(path):
    found={}
    for line in path.read_text().splitlines():
        name,raw=line.split()
        value=bytes.fromhex(raw)
        if len(value)!=96 or name in found:
            raise ValueError("invalid golden fixture")
        found[name]=hashlib.sha256(value).hexdigest()
    if set(found)!={"start","e4","d5","promotion_start","queen"}:
        raise ValueError("missing independent golden fixture")
    if [found[k] for k in ("start","e4","queen")]!=[START,E4,QUEEN]:
        raise ValueError("explicit FEN golden disagrees with prior qualified fixtures")
    return found


def audit(log, toolkit):
    out=[]
    for line in log.read_bytes().split(b"\n")[:-1]:
        if not line.startswith(b"{"):
            continue
        value=json.loads(line)
        if value.get("type")=="native-ui-event" and value.get("toolkit")==toolkit:
            out.append(value)
    return out


def focus(scene):
    return [node["name"].split()[0] for node in scene["cells"] if node.get("focused") is True]


def selected_piece(scene, square, name):
    return rows(scene)[square]["name"]==f"{square} {name}"


def center(node):
    x,y,w,h=node["bounds"]
    return round(x+w/2),round(y+h/2)


def control(scene, name):
    matches=[n for n in scene.get("controls",[]) if n["name"]==name and n.get("enabled") is True
             and not n.get("offscreen",False) and n["role"] in ("AXButton","AXCheckBox","ControlType.Button","ControlType.CheckBox")]
    if len(matches)!=1:
        raise ValueError(f"expected exactly one enabled native control {name!r}")
    return matches[0]


def input_command(platform, input_observer, pid, window, action, key="", xy=(0,0), to=(0,0)):
    if platform=="windows-uia":
        return ["powershell.exe","-NoProfile","-NonInteractive","-File",str(input_observer),
                "-TargetPid",str(pid),"-WindowId",str(window),"-Action",action,
                "-Key",key or "Tab","-X",str(xy[0]),"-Y",str(xy[1]),"-ToX",str(to[0]),"-ToY",str(to[1])]
    return [str(input_observer),str(pid),str(window),action,key or "Tab",str(xy[0]),str(xy[1]),str(to[0]),str(to[1])]


def windows_focus_receipt(data, action):
    """Diagnostic focus readbacks are independent of GPUI's own audit."""
    if not isinstance(data,dict):
        raise ValueError("missing independent Windows focus receipt")
    for phase in ("before","after"):
        value=data.get(phase)
        if not isinstance(value,dict) or value.get("available") is not True:
            raise ValueError(f"Windows focus observation unavailable: {phase}")
        if action=="key" and value.get("ownedKeyboardFocus") is not True:
            raise ValueError(f"Owned keyboard focus unavailable: {phase}")
    return data


class Session:
    def __init__(self,args,root,fen=None):
        self.args=args
        self.root=root
        root.mkdir()
        self.log=root/"target.log"
        self.logfile=self.log.open("wb")
        cli=[str(args.binary.resolve()),"--audit"]
        if getattr(args,"focus_trace",False):
            cli.append("--focus-trace")
        if fen:
            cli += ["--fen",fen]
        self.child=subprocess.Popen(cli,stdout=self.logfile,stderr=subprocess.STDOUT)
        self.ordinal=0
        self.window=None
        self.scene=None

    def close(self):
        if self.child.poll() is None:
            self.child.terminate()
            try: self.child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.child.kill();self.child.wait(timeout=5)
        self.logfile.close()

    def sample(self,label):
        self.ordinal+=1
        value,rc=collect(self.args.platform,self.args.observer,self.child,self.root,f"{self.ordinal:04}-{label}")
        if value["status"]=="blocked":
            raise PermissionError(value.get("error","native observation blocked"))
        if rc or value["status"]!="observed":
            raise ValueError(value.get("error","native observation unavailable"))
        if self.window is not None and value["window_id"]!=self.window:
            raise ValueError("owned native window identity changed")
        rows(value)
        self.window=value["window_id"]
        return value

    def wait(self,label,predicate,seconds=10):
        deadline=time.monotonic()+seconds
        last=None
        while time.monotonic()<deadline:
            try:
                scene=self.sample(label)
                events=audit(self.log,self.args.toolkit)
                if predicate(scene,events):
                    self.scene=scene
                    dump(self.root/f"accepted-{label}.json",scene)
                    return scene,events
                last="native state or audit not yet expected"
            except (ValueError,KeyError,TypeError) as exc:
                last=str(exc)
            time.sleep(.2)
        raise RuntimeError(f"{label}: {last}")

    def send(self,label,action,key="",xy=(0,0),to=(0,0)):
        if self.child.poll() is not None or self.window is None:
            raise RuntimeError("owned fixture unavailable")
        # Exact HWND/WindowServer ID is taken only from independent receipt.
        self.ordinal+=1
        result=subprocess.run(input_command(self.args.platform,self.args.input,self.child.pid,self.window,action,key,xy,to),capture_output=True,timeout=20)
        (self.root/f"{self.ordinal:04}-{label}-input.log").write_bytes(result.stdout+result.stderr)
        receipt={"pid":self.child.pid,"window_id":self.window,"action":action,"key":key,"xy":xy,"to":to,"exit":result.returncode}
        diagnostic=getattr(self.args,"focus_trace",False)
        if diagnostic:
            try:
                receipt["focus_observation"]=json.loads(result.stdout.decode("utf-8-sig"))
            except (UnicodeDecodeError,json.JSONDecodeError) as exc:
                receipt["focus_observation_error"]=str(exc)
        dump(self.root/f"{self.ordinal:04}-{label}-input.json",receipt)
        if result.returncode == 3:
            raise PermissionError("Native input permission unavailable; no permission modified")
        if result.returncode:
            raise RuntimeError(f"native input refused: {label}")
        if diagnostic:
            windows_focus_receipt(receipt.get("focus_observation"),action)

    def key(self,key,label=None):
        self.send(label or key,"key",key=key)

    def click(self,name):
        self.send(name.replace(" ","-"),"click",xy=center(control(self.scene,name)))

    def enter_board(self):
        for count in range(1,13):
            self.key("Tab",f"board-entry-{count}")
            time.sleep(.25)
            scene=self.sample(f"board-entry-{count}")
            if len(focus(scene))==1:
                self.scene=scene
                return focus(scene)[0]
            time.sleep(.15)
        raise RuntimeError("Tab did not enter the actual semantic board")

    def rove(self,target):
        if len(focus(self.scene))!=1:
            raise RuntimeError("native board focus absent or ambiguous")
        source=focus(self.scene)[0]
        while source!=target:
            if source[0]!=target[0]:
                key="Right" if source[0]<target[0] else "Left"
                nxt=chr(ord(source[0])+(1 if key=="Right" else -1))+source[1]
            else:
                key="Up" if source[1]<target[1] else "Down"
                nxt=source[0]+str(int(source[1])+(1 if key=="Up" else -1))
            self.key(key,f"rove-{nxt}")
            self.wait(f"focus-{nxt}",lambda s,e:focus(s)==[nxt])
            source=nxt

    def expect(self,label,digest,checks,prior_count,extra=lambda s,e:True):
        def ok(s,events):
            return (len(events)>prior_count and events[-1]["board96_sha256"]==digest
                    and all(selected_piece(s,square,piece) for square,piece in checks.items()) and extra(s,events[-1]))
        return self.wait(label,ok)



def single_gpui_select(events, prior_count, expected, digest):
    """Reject an extra activation even when a later state happens to match."""
    fresh = [e for e in events[prior_count:] if e["event"] == "select"]
    if len(fresh) != 1 or fresh[0]["selected"] != expected or fresh[0]["board96_sha256"] != digest:
        raise ValueError("one physical activation must yield one exact GPUI select transaction")
    if events[-1]["selected"] != expected or events[-1]["board96_sha256"] != digest:
        raise ValueError("final GPUI selection state differs after physical activation")
    return True


def settle_select(session, label, prior_count, expected, digest, square, piece):
    time.sleep(.25)
    scene, events=session.expect(label,digest,{square:piece},prior_count,
                                 lambda p,e:e["selected"]==expected and focus(p)==[square])
    single_gpui_select(events,prior_count,expected,digest)
    return scene


def standard(args,root,g):
    s=Session(args,root)
    evidence={}
    try:
        _,events=s.wait("initial",lambda p,e:initial_board(p)["status"]=="passed" and bool(e) and e[0]["board96_sha256"]==g["start"])
        s.send("activate","activate")
        s.enter_board()
        s.rove("E2")
        count=len(audit(s.log,args.toolkit)); s.key("Enter","select-e2")
        s.expect("selected-e2",g["start"],{"E2":"white pawn"},count,lambda p,e:e["selected"]==12 and focus(p)==["E2"])
        if args.toolkit=="gpui":
            settle_select(s,"single-enter-e2",count,12,g["start"],"E2","white pawn")
            for expected,label in ((None,"space-clear-e2"),(12,"space-select-e2")):
                count=len(audit(s.log,args.toolkit))
                s.key("Space",label)
                settle_select(s,label,count,expected,g["start"],"E2","white pawn")
            evidence["one_enter_and_space_transaction"]=True
        s.rove("E4")
        count=len(audit(s.log,args.toolkit)); s.key("Enter","e2-e4")
        s.expect("e4",g["e4"],{"E2":"empty","E4":"white pawn"},count)
        if args.toolkit=="gpui":
            settle_select(s,"single-enter-move",count,None,g["e4"],"E4","white pawn")
        evidence["keyboard_e2e4"]=g["e4"]
        s.key("Tab","board-exit")
        s.wait("board-exit",lambda p,e:not focus(p))
        s.key("ShiftTab","board-reentry")
        s.wait("board-reentry",lambda p,e:focus(p)==["E4"])
        evidence["tab_single_entry_exit"]=True
        cells=rows(s.scene)
        count=len(audit(s.log,args.toolkit)); s.send("d7-d5","drag",xy=center(cells["D7"]),to=center(cells["D5"]))
        s.expect("d5",g["d5"],{"D7":"empty","D5":"black pawn"},count,
                 lambda p,e: e["event"]=="drag-drop" if args.toolkit=="gpui" else "Moved" in e.get("last_action",""))
        evidence["physical_drag_d7d5"]=g["d5"]
        for label,button,digest,checks in (
            ("undo-d5","Undo",g["e4"],{"D7":"black pawn","D5":"empty"}),
            ("undo-e4","Undo",g["start"],{"E2":"white pawn","E4":"empty"}),
            ("redo-e4","Redo",g["e4"],{"E2":"empty","E4":"white pawn"})):
            count=len(audit(s.log,args.toolkit));s.click(button)
            s.expect(label,digest,checks,count)
        evidence["undo_redo"]=True
        before=rows(s.scene)["A1"]["bounds"]
        count=len(audit(s.log,args.toolkit));s.click("Flip board")
        s.expect("flip",g["e4"],{"E4":"white pawn"},count,lambda p,e:e.get("orientation")=="Black" and rows(p)["A1"]["bounds"]!=before)
        fit(s.scene)
        evidence["flip"]=True
        return evidence
    finally:
        s.close()


def promotion(args,root,g):
    s=Session(args,root,PROMOTION)
    try:
        s.wait("promotion-initial",lambda p,e:bool(e) and e[0]["board96_sha256"]==g["promotion_start"] and selected_piece(p,"A7","white pawn") and selected_piece(p,"A8","empty"))
        s.send("activate","activate")
        s.enter_board()
        s.rove("A7")
        def request(label):
            count=len(audit(s.log,args.toolkit));s.key("Enter",label+"-select")
            s.expect(label+"-selected",g["promotion_start"],{"A7":"white pawn"},count,lambda p,e:e["selected"]==48)
            s.rove("A8")
            s.key("Enter",label+"-open")
            s.wait(label+"-modal",lambda p,e:bool(control(p,"Queen")) and e[-1]["board96_sha256"]==g["promotion_start"] and selected_piece(p,"A7","white pawn"))
        request("cancel")
        for i in range(6):
            s.key("Tab",f"modal-tab-{i}")
            s.wait(f"modal-focus-{i}",lambda p,e:not focus(p) and any(n["name"] in CHOICES and n.get("focused") for n in p["controls"]))
        count=len(audit(s.log,args.toolkit));s.key("Escape","cancel-modal")
        s.expect("cancelled",g["promotion_start"],{"A7":"white pawn","A8":"empty"},count,lambda p,e:focus(p)==["A7"] and not any(n["name"]=="Queen" for n in p["controls"]))
        request("choose")
        count=len(audit(s.log,args.toolkit));s.click("Queen")
        s.expect("promoted",g["queen"],{"A7":"empty","A8":"white queen"},count,lambda p,e:focus(p)==["A8"])
        return {"modal_tab_trap_and_escape":True,"explicit_promotion":g["queen"]}
    finally:
        s.close()


def owns_board_focus(scene, square):
    global_focus=scene.get("global_uia_focus",{})
    if focus(scene)!=[square]:
        return False
    cell=rows(scene)[square]
    return (global_focus.get("available") is True
            and global_focus.get("present") is True
            and global_focus.get("owned") is True
            and global_focus.get("focused") is True
            and global_focus.get("name")==cell["name"]
            and global_focus.get("role")=="ControlType.DataItem"
            and scene.get("root_keyboard_focus") is False
            and all(node.get("focused") is False for node in scene["controls"]))


def background_has_no_focus(scene):
    # UIA global focus is independently read from the desktop; the observer
    # never discloses another process's name. All target subtree focus flags
    # must be clear, not just the board cells.
    global_focus=scene.get("global_uia_focus",{})
    return (global_focus.get("available") is True
            and global_focus.get("present") is True
            and global_focus.get("owned") is False
            and scene.get("root_keyboard_focus") is False
            and not focus(scene)
            and {"Reset","Undo","Redo","Flip board","High contrast","200% text"}.issubset(
                {node["name"] for node in scene["controls"]})
            and all(node.get("focused") is False for node in scene["controls"]))


def background_focus(args,root,g):
    # Two separately owned, disposable native fixture processes. Never send
    # input into a background HWND or a user's unrelated application.
    primary=Session(args,root)
    peer=None
    try:
        primary.wait("primary-initial",lambda p,e:initial_board(p)["status"]=="passed" and bool(e) and e[0]["board96_sha256"]==g["start"])
        primary.send("primary-activate","activate")
        original=primary.enter_board()
        primary.wait("primary-owned-focus",lambda p,e:owns_board_focus(p,original) and e[-1]["board96_sha256"]==g["start"])
        peer=Session(args,root/"peer",PROMOTION)
        peer.wait("peer-initial",lambda p,e:bool(e) and e[0]["board96_sha256"]==g["promotion_start"] and selected_piece(p,"A7","white pawn"))
        peer.send("peer-activate","activate")
        second=peer.enter_board()
        peer.wait("peer-owned-focus",lambda p,e:owns_board_focus(p,second) and e[-1]["board96_sha256"]==g["promotion_start"])
        primary.wait("primary-background",lambda p,e:background_has_no_focus(p) and e[-1]["board96_sha256"]==g["start"])
        peer.wait("peer-still-foreground",lambda p,e:owns_board_focus(p,second) and e[-1]["board96_sha256"]==g["promotion_start"])
        # Reactivate, without any Tab/click or synthetic native focus setting.
        # Require the exact previously focused semantic square to reappear.
        primary.send("primary-reactivate","activate")
        primary.wait("primary-restored-focus",lambda p,e:owns_board_focus(p,original) and e[-1]["board96_sha256"]==g["start"])
        peer.wait("peer-background",lambda p,e:background_has_no_focus(p) and e[-1]["board96_sha256"]==g["promotion_start"])
        primary.wait("primary-still-foreground",lambda p,e:owns_board_focus(p,original) and e[-1]["board96_sha256"]==g["start"])
        return {"background_focus_loss_and_reentry":True}
    finally:
        if peer is not None:
            peer.close()
        primary.close()


def run(args):
    args.output.mkdir(exist_ok=False)
    report={"status":"failed","toolkit":args.toolkit,"platform":args.platform,"checks":{}}
    try:
        if os.environ.get("GB_TEST_DISPOSABLE_DESKTOP")!="1" or os.environ.get("GITHUB_ACTIONS")!="true":
            raise PermissionError("authorized disposable hosted session required")
        if getattr(args,"focus_trace",False) and (args.platform!="windows-uia" or args.toolkit!="gpui"):
            raise ValueError("focus trace requires exact GPUI Windows disposable lane")
        if getattr(args,"background_focus",False) and not (getattr(args,"focus_trace",False) and args.platform=="windows-uia" and args.toolkit=="gpui"):
            raise ValueError("background focus negative control requires exact GPUI Windows diagnostic")
        g=golden(args.golden)
        report["expected_board96"]=g
        with args.binary.open("rb") as f: report["binary_sha256"]=hashlib.file_digest(f,"sha256").hexdigest()
        promotion_first=getattr(args,"promotion_first",False)
        report["order"]="promotion-then-standard" if promotion_first else "standard-then-promotion"
        scenarios=((promotion,"promotion"),(standard,"standard")) if promotion_first else ((standard,"standard"),(promotion,"promotion"))
        for scenario,name in scenarios:
            report["checks"].update(scenario(args,args.output/name,g))
        if getattr(args,"background_focus",False):
            report["checks"].update(background_focus(args,args.output/"background",g))
        report["status"]="passed"
    except PermissionError as exc:
        report["status"]="blocked";report["error"]=str(exc)
    except (OSError,RuntimeError,ValueError,KeyError,TypeError,subprocess.TimeoutExpired) as exc:
        report["error"]=str(exc)
    finally:
        dump(args.output/"interaction-summary.json",report)
    print(json.dumps(report,indent=2))
    return 0 if report["status"]=="passed" else 2 if report["status"]=="blocked" else 1


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--platform",choices=["windows-uia","macos-ax"],required=True)
    p.add_argument("--toolkit",choices=["gpui","egui"],required=True)
    p.add_argument("--focus-trace",action="store_true")
    p.add_argument("--promotion-first",action="store_true")
    p.add_argument("--background-focus",action="store_true")
    for name in ("observer","input","binary","golden","output"):
        p.add_argument(f"--{name}",type=Path,required=True)
    sys.exit(run(p.parse_args()))