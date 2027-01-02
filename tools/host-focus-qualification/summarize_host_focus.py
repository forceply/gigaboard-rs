#!/usr/bin/env python3
"""Retain a causal result separately from actual interaction qualification."""
import json
import sys
from pathlib import Path

SECOND = {"standard-first":"promotion", "promotion-first":"standard"}
FIRST = {"standard-first":"standard", "promotion-first":"promotion"}


def focus_events(log):
    prefix=b'{"type":"native-host-focus-reconcile",'
    events=[]
    for line in log.read_bytes().splitlines():
        if not line.startswith(prefix):
            continue
        item=json.loads(line)
        if (type(item.get("previous")) is not bool or type(item.get("actual")) is not bool
            or item["previous"]==item["actual"]):
            raise ValueError("invalid host focus reconciliation receipt")
        events.append(item)
    return events


def summarize(root):
    report={"status":"failed","runtime_passed":False,"causal_gain_in_second_process":False,
            "orders":{},"error":None}
    try:
        exits=json.loads((root/"order-exits.json").read_text())
        report["order_exits"]=exits
        fully_qualified=True
        for order,second in SECOND.items():
            folder=root/order
            entry={}
            report["orders"][order]=entry
            summary=json.loads((folder/"interaction-summary.json").read_text())
            entry["status"]=summary.get("status")
            entry["checks"]=summary.get("checks",{})
            checks=entry["checks"]
            for scenario in (FIRST[order],second):
                log=folder/scenario/"target.log"
                entry[scenario]={"present":log.is_file(),
                                 "reconciliations":focus_events(log) if log.is_file() else []}
                fully_qualified &= log.is_file()
            gain=any(e["previous"] is False and e["actual"] is True
                     for e in entry[second]["reconciliations"])
            entry["second_process_host_focus_gain"]=gain
            report["causal_gain_in_second_process"] |= gain
            fully_qualified &= (summary.get("status")=="passed"
                and checks.get("one_enter_and_space_transaction") is True
                and checks.get("tab_single_entry_exit") is True
                and checks.get("modal_tab_trap_and_escape") is True
                and checks.get("flip") is True and checks.get("undo_redo") is True
                and checks.get("keyboard_e2e4")=="51591c0c064a84f80044370e157e60924247d3d4241a5290c85b189ac0938b58"
                and checks.get("physical_drag_d7d5")=="9369e06e8af76cdc29231b80037734c279eff56a75f01cd2903f6f3adb39365a"
                and checks.get("explicit_promotion")=="ae1a32a0fa5f096d89e82fc46c2dc485b5a50e69161e74b797851c9b788d424c")
            if order=="standard-first":
                fully_qualified &= checks.get("background_focus_loss_and_reentry") is True
                for scene in ("background","background/peer"):
                    log=folder/scene/"target.log"
                    entry[scene]={"present":log.is_file(),
                                  "reconciliations":focus_events(log) if log.is_file() else []}
                    fully_qualified &= log.is_file()
        report["runtime_passed"]=bool(fully_qualified and exits=={"standard_first_exit":0,"promotion_first_exit":0})
        if not report["runtime_passed"]:
            report["error"]="actual native interaction or background projection failed"
        elif not report["causal_gain_in_second_process"]:
            report["status"]="behavior-passed-cause-unproven"
            report["error"]="no actual host-focus reconciliation gain in either second process"
        else:
            report["status"]="passed"
    except (OSError,ValueError,TypeError,KeyError) as exc:
        report["error"]=str(exc)
    return report


if __name__=="__main__":
    root=Path(sys.argv[1])
    report=summarize(root)
    (root/"host-focus-summary.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))
    sys.exit(0 if report["status"]=="passed" else 1)
