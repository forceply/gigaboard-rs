#!/usr/bin/env python3
"""Disposable hosted native pilot. Never grants permissions or fabricates observations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from check_board import initial_board, pure_move, resized

AUTH = "GB_TEST_DISPOSABLE_DESKTOP"


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def command(platform, observer, pid, output, action="observe", a=0, b=0):
    if platform == "windows-uia":
        return ["powershell.exe","-NoProfile","-NonInteractive","-File",str(observer),
                "-TargetPid",str(pid),"-Output",str(output),"-Action",action,"-A",str(a),"-B",str(b)]
    return [str(observer),str(pid),str(output),action,str(a),str(b)]


def collect(platform, observer, child, root, stem, action="observe", a=0, b=0):
    if child.poll() is not None:
        raise RuntimeError(f"target exited {child.returncode}")
    output = root / f"{stem}.json"
    result = subprocess.run(command(platform,observer,child.pid,output,action,a,b),
                            capture_output=True, timeout=30)
    (root / f"{stem}.observer.log").write_bytes(result.stdout+result.stderr)
    if not output.exists():
        raise RuntimeError("native observer failed without receipt")
    report = json.loads(output.read_text(encoding="utf-8"))
    if report.get("pid") != child.pid or report.get("platform") != platform:
        raise ValueError("observer identity mismatch")
    return report, result.returncode


def await_scene(platform, observer, child, root, stem, validate, wait_until=14):
    deadline = time.monotonic() + wait_until
    attempt = 0
    last = None
    previous_geometry = None
    while time.monotonic() < deadline:
        attempt += 1
        report, rc = collect(platform,observer,child,root,f"{stem}-{attempt:02}")
        if report["status"] == "blocked":
            raise PermissionError(report.get("error","native environment blocked"))
        try:
            if rc or report["status"] != "observed":
                raise ValueError(report.get("error","native observation failed"))
            verdict = validate(report)
            geometry = [report["window_bounds"], sorted((node["name"],node["bounds"]) for node in report["cells"])]
            if geometry == previous_geometry:
                dump(root/f"{stem}.json", report)
                return report, verdict
            previous_geometry = geometry
            last = "waiting for stable independent geometry"
        except (ValueError,KeyError,TypeError) as exc:
            previous_geometry = None
            last = str(exc)
        time.sleep(.3)
    raise RuntimeError(f"{stem}: {last}")


def run(args):
    root = args.output.resolve()
    root.mkdir(parents=True,exist_ok=False)
    report = {"status":"failed","platform":args.platform,"toolkit":args.toolkit}
    child = None
    try:
        if os.environ.get(AUTH)!="1" or os.environ.get("GITHUB_ACTIONS")!="true":
            raise PermissionError("authorized disposable hosted desktop required")
        with args.binary.open("rb") as binary:
            report["binary_sha256"]=hashlib.file_digest(binary,"sha256").hexdigest()
        with (root/"target.log").open("wb") as log:
            child = subprocess.Popen([str(args.binary.resolve())],stdout=log,stderr=subprocess.STDOUT)
            before, initial = await_scene(args.platform,args.observer,child,root,"initial",initial_board)
            report["initial"]=initial
            x,y,w,h = before["window_bounds"]
            dx = -100 if x>=150 else 100
            dy = -80 if y>=150 else 80
            req,rc=collect(args.platform,args.observer,child,root,"move-request","move",round(x+dx),round(y+dy))
            if rc or req["status"]!="requested" or req.get("window_id")!=before["window_id"]:
                raise RuntimeError("actual owned-window move request refused")
            moved, move = await_scene(args.platform,args.observer,child,root,"moved",lambda p:pure_move(before,p))
            report["move"]=move
            _,_,ww,hh=moved["window_bounds"]
            neww=round(ww-80 if ww>=400 else ww+80)
            newh=round(hh-80 if hh>=400 else hh+80)
            req,rc=collect(args.platform,args.observer,child,root,"resize-request","resize",neww,newh)
            if rc or req["status"]!="requested" or req.get("window_id")!=before["window_id"]:
                raise RuntimeError("actual owned-window resize request refused")
            _, resize = await_scene(args.platform,args.observer,child,root,"resized",lambda p:resized(moved,p))
            report["resize"]=resize
            report["status"]="passed"
    except PermissionError as exc:
        report["status"]="blocked"
        report["error"]=str(exc)
    except (OSError,RuntimeError,ValueError,KeyError,TypeError,subprocess.TimeoutExpired) as exc:
        report["error"]=str(exc)
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)
        dump(root/"pilot-summary.json",report)
    print(json.dumps(report,indent=2))
    return 0 if report["status"]=="passed" else 2 if report["status"]=="blocked" else 1


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--platform",choices=["windows-uia","macos-ax"],required=True)
    p.add_argument("--toolkit",choices=["gpui","egui"],required=True)
    p.add_argument("--observer",type=Path,required=True)
    p.add_argument("--binary",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    sys.exit(run(p.parse_args()))
