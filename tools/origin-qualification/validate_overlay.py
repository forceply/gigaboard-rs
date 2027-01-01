#!/usr/bin/env python3
"""Allow only one registry package identity replaced by a local experiment."""
import sys,tomllib
from pathlib import Path
before,after,name,version=sys.argv[1:]
a=tomllib.loads(Path(before).read_text())
b=tomllib.loads(Path(after).read_text())
assert a.keys()==b.keys() and a["version"]==b["version"]
def normalized(d, local):
    pkgs=d["package"]
    target=[x for x in pkgs if x["name"]==name and x["version"]==version]
    assert len(target)==1
    if local:
        assert "source" not in target[0] and "checksum" not in target[0]
    else:
        assert target[0]["source"].startswith("registry+") and len(target[0]["checksum"])==64
        target[0].pop("source"); target[0].pop("checksum")
    return sorted(pkgs,key=lambda x:(x["name"],x["version"],x.get("source","")))
assert normalized(a,False)==normalized(b,True), "unexpected lock graph delta"
