#!/usr/bin/env python3
"""Retain every independent lane's evidence; fail if any required lane is missing."""
import json
from pathlib import Path
import sys

KINDS = ("egui-observed", "gpui-base", "gpui-patched")


def summarize(root):
    lanes = []
    for name in KINDS:
        for mode in ("bare", "managed"):
            for scale in (1, 2):
                lane = f"{name}-{mode}-{scale}"
                result = {"lane": lane, "status": "failed"}
                try:
                    rc = int((root / f"{lane}-exit.txt").read_text())
                    result["exit"] = rc
                    if rc:
                        raise ValueError(f"native observation exited {rc}")
                    p = json.loads((root / f"{lane}.json").read_text())
                    if p["status"] != "observed" or len(p["actions"]) != 5:
                        raise ValueError("incomplete native observation")
                    if p["kind"] != name.split("-")[0] or p["mode"] != mode or p["requested_scale"] != scale:
                        raise ValueError("native observation identity mismatch")
                    contract = p["screen_origin_contract"]
                    if not isinstance(contract, bool):
                        raise ValueError("invalid origin contract")
                    expected_actions = ["initial", "move1", "resize", "move2", "move_resize"]
                    if [action["name"] for action in p["actions"]] != expected_actions:
                        raise ValueError("native action sequence mismatch")
                    expected_phases = ["before_0.0", "before_0.25", "before_1.0", "before_2.0", "after_pointer", "after_click_0.25", "after_click_1.0"]
                    observations = []
                    for action in p["actions"]:
                        if [o["phase"] for o in action["observations"]] != expected_phases:
                            raise ValueError("incomplete native samples")
                        observations.extend(o["contract"] for o in action["observations"])
                    if not all(isinstance(o, bool) for o in observations) or all(observations) != contract:
                        raise ValueError("origin contract disagrees with samples")
                    result["screen_origin_contract"] = contract
                    if name == "gpui-patched" and not contract:
                        raise ValueError("patched origin contract failed")
                    result["status"] = "observed"
                except (OSError, KeyError, TypeError, ValueError) as exc:
                    result["failure"] = str(exc)
                lanes.append(result)
    return {"status": "passed" if all(lane["status"] == "observed" for lane in lanes) else "failed", "lanes": lanes}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    result = summarize(root)
    (root / "origin-matrix-summary.json").write_text(json.dumps(result, indent=2) + "\n")
    for lane in result["lanes"]:
        print(json.dumps(lane, sort_keys=True))
    if result["status"] != "passed":
        sys.exit("native origin matrix failed (see all recorded lanes)")
