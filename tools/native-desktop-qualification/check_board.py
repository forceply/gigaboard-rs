#!/usr/bin/env python3
"""OS-neutral validation of externally observed native chessboard trees.

The platform collector must scope descendants to an independently identified
owned window and preserve all matching raw nodes, not synthesize cells.
"""
import json
import math
import re
from pathlib import Path
import sys

EXPECTED = {f"{file}{rank}" for file in "ABCDEFGH" for rank in range(1, 9)}
CELL = re.compile(r"^([A-H][1-8]) (?:empty|(?:white|black) (?:pawn|knight|bishop|rook|queen|king))$")


def bounds(value):
    if len(value) != 4 or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in value) or min(value[2:]) < 12:
        raise ValueError("invalid native geometry")
    return value


def rows(report):
    if report["status"] != "observed" or report["platform"] not in ("windows-uia", "macos-ax"):
        raise ValueError("native collection not observed")
    result = {}
    for node in report["cells"]:
        match = CELL.fullmatch(node["name"])
        if not match or match[1] in result:
            raise ValueError("invalid or duplicate native cell")
        bounds(node["bounds"])
        if not node["role"]:
            raise ValueError("missing native cell role")
        result[match[1]] = node
    if set(result) != EXPECTED:
        raise ValueError("native tree does not expose all 64 squares")
    return result


def initial_board(report):
    cells = rows(report)
    names = ["rook","knight","bishop","queen","king","bishop","knight","rook"]
    for i, file in enumerate("ABCDEFGH"):
        for rank in range(1,9):
            piece = {1: "white "+names[i], 2: "white pawn", 7: "black pawn", 8: "black "+names[i]}.get(rank, "empty")
            square = f"{file}{rank}"
            if cells[square]["name"] != f"{square} {piece}":
                raise ValueError(f"wrong initial native piece: {square}")
    fit(report)
    return {"status":"passed","squares":64}


def fit(report, tolerance=2):
    cells = rows(report)
    wx,wy,ww,wh = bounds(report["window_bounds"])
    rectangles = [node["bounds"] for node in cells.values()]
    for x,y,w,h in rectangles:
        if x < wx-tolerance or y < wy-tolerance or x+w > wx+ww+tolerance or y+h > wy+wh+tolerance:
            raise ValueError("native cell outside independently observed window")
        if abs(w-h) > tolerance:
            raise ValueError("native square is not square")
    for i,(x,y,w,h) in enumerate(rectangles):
        for xx,yy,ww,hh in rectangles[i+1:]:
            if min(x+w,xx+ww)-max(x,xx)>tolerance and min(y+h,yy+hh)-max(y,yy)>tolerance:
                raise ValueError("overlapping native cell geometry")
    return {"status":"passed","squares":64}


def resized(before, after):
    a,b = rows(before),rows(after)
    if any(before[k] != after[k] for k in ("platform","pid","window_id")):
        raise ValueError("native window identity changed")
    old,new = bounds(before["window_bounds"]), bounds(after["window_bounds"])
    if max(abs(old[i]-new[i]) for i in (2,3)) < 30:
        raise ValueError("independent window size did not change far enough")
    for square in EXPECTED:
        if a[square]["name"] != b[square]["name"] or a[square]["role"] != b[square]["role"]:
            raise ValueError("resize changed native semantics")
    fit(after)
    return {"status":"passed","squares":64,"independent_size":[new[2],new[3]]}


def pure_move(before, after, tolerance=2):
    """Compare actual origin displacement, not requested move or inferred screen origin."""
    a, b = rows(before), rows(after)
    if before["platform"] != after["platform"] or before["pid"] != after["pid"] or before["window_id"] != after["window_id"]:
        raise ValueError("native window identity changed")
    old, new = bounds(before["window_bounds"]), bounds(after["window_bounds"])
    if old[2:] != new[2:]:
        raise ValueError("pure move must not resize the independent window")
    dx, dy = new[0]-old[0], new[1]-old[1]
    if max(abs(dx), abs(dy)) < 30:
        raise ValueError("independent window did not move far enough")
    for square in EXPECTED:
        x, y, w, h = a[square]["bounds"]
        xx, yy, ww, hh = b[square]["bounds"]
        if a[square]["name"] != b[square]["name"] or a[square]["role"] != b[square]["role"] or max(abs(ww-w), abs(hh-h)) > tolerance:
            raise ValueError(f"pure move changed semantic or cell size: {square}")
        if max(abs(xx-x-dx), abs(yy-y-dy)) > tolerance:
            raise ValueError(f"screen geometry did not follow window: {square}")
    return {"status": "passed", "squares": 64, "independent_displacement": [dx, dy]}


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: check_board.py BEFORE AFTER")
    try:
        print(json.dumps(pure_move(*(json.loads(Path(p).read_text()) for p in sys.argv[1:])), indent=2))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        sys.exit(f"native move check failed: {exc}")
