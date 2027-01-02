#!/usr/bin/env python3
"""Prove the only lock change is one verified registry-to-path identity.

Cargo still has to accept the prepared lock with --locked. Never run an
unrestricted resolver update just to replace an experiment's source.
"""
import argparse
import hashlib
import json
import re
import sys
import tomllib
from pathlib import Path

REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"


def target(doc, name, version, *, local, checksum):
    candidates = [p for p in doc["package"] if p["name"] == name and p["version"] == version]
    if len(candidates) != 1:
        raise ValueError(f"expected exactly one {name} {version}, found {len(candidates)}")
    item = candidates[0]
    if local:
        if "source" in item or "checksum" in item:
            raise ValueError("overlay package is not a local path identity")
    elif item.get("source") != REGISTRY or item.get("checksum") != checksum:
        raise ValueError("baseline package registry identity/checksum mismatch")
    return item


def prepare(before, name, version, checksum):
    if not re.fullmatch(r"[0-9a-f]{64}", checksum):
        raise ValueError("invalid expected archive SHA256")
    doc = tomllib.loads(before)
    target(doc, name, version, local=False, checksum=checksum)
    exact = (
        f'name = "{name}"\nversion = "{version}"\n'
        f'source = "{REGISTRY}"\nchecksum = "{checksum}"\n'
    )
    replacement = f'name = "{name}"\nversion = "{version}"\n'
    # Only accept the exact Cargo-generated identity block; no rewrite of
    # any dependency entry or unrelated package, even on other targets.
    if before.count(exact) != 1:
        raise ValueError("exact registry identity block not unique")
    return before.replace(exact, replacement, 1)


def package_map(doc):
    result = {}
    for package in doc["package"]:
        key = (package["name"], package["version"], package.get("source", ""))
        if key in result:
            raise ValueError(f"duplicate package identity: {key!r}")
        result[key] = package
    return result


def compare(before, after, name, version, checksum):
    receipt = {
        "baseline_sha256": hashlib.sha256(before.encode("utf-8")).hexdigest(),
        "overlay_sha256": hashlib.sha256(after.encode("utf-8")).hexdigest(),
        "expected_identity": {"name": name, "version": version, "registry": REGISTRY, "checksum": checksum},
        "status": "rejected",
    }
    try:
        a = tomllib.loads(before)
        b = tomllib.loads(after)
        if not re.fullmatch(r"[0-9a-f]{64}", checksum):
            raise ValueError("invalid expected archive SHA256")
        base = target(a, name, version, local=False, checksum=checksum)
        target(b, name, version, local=True, checksum=checksum)
        base.pop("source")
        base.pop("checksum")
        old = package_map(a)
        new = package_map(b)
        receipt["normalized_package_counts"] = [len(old), len(new)]
        receipt["removed"] = [list(k) for k in sorted(old.keys() - new.keys())]
        receipt["added"] = [list(k) for k in sorted(new.keys() - old.keys())]
        receipt["changed"] = [
            {"identity": list(k), "before": old[k], "after": new[k]}
            for k in sorted(old.keys() & new.keys()) if old[k] != new[k]
        ]
        atop = {k: v for k, v in a.items() if k != "package"}
        btop = {k: v for k, v in b.items() if k != "package"}
        receipt["top_level_equal"] = atop == btop
        if atop != btop:
            receipt["top_level_delta"] = {"before": atop, "after": btop}
        if not any((receipt["removed"], receipt["added"], receipt["changed"], atop != btop)):
            receipt["status"] = "accepted"
    except (KeyError, TypeError, ValueError) as exc:
        receipt["error"] = str(exc)
    return receipt



def resolved_graph(doc, name, version, *, local):
    """Canonicalize only the exact overlay package ID and set-like ordering."""
    candidates = [p for p in doc["packages"] if p["name"] == name and p["version"] == version]
    if len(candidates) != 1:
        raise ValueError("resolved overlay package is not unique")
    target = candidates[0]
    canonical_id = f"{REGISTRY}#{name}@{version}"
    if local:
        if target["source"] is not None or not target["id"].startswith("path+file://"):
            raise ValueError("resolved overlay package is not the local path source")
    elif target["source"] != REGISTRY or target["id"] != canonical_id:
        raise ValueError("resolved baseline package is not the pinned registry source")

    def normalize(value):
        if isinstance(value, str):
            return canonical_id if value == target["id"] else value
        if isinstance(value, dict):
            return {key: normalize(item) for key, item in value.items()}
        if isinstance(value, list):
            # Cargo's resolve arrays are unordered nodes/edges, feature sets
            # and dependency-kind records. Keep all records, including duplicates.
            return sorted((normalize(item) for item in value), key=lambda item: json.dumps(item, sort_keys=True))
        return value

    graph = normalize(doc["resolve"])
    if not graph or not graph["nodes"]:
        raise ValueError("missing resolved graph")
    if len({n["id"] for n in graph["nodes"]}) != len(graph["nodes"]):
        raise ValueError("duplicate resolved package identity")
    if not any(n["id"] == canonical_id for n in graph["nodes"]):
        raise ValueError("exact overlay package absent from target graph")
    return graph


def compare_resolved(before, after, name, version):
    result = {"status": "rejected"}
    try:
        a = resolved_graph(before, name, version, local=False)
        b = resolved_graph(after, name, version, local=True)
        old = {node["id"]: node for node in a["nodes"]}
        new = {node["id"]: node for node in b["nodes"]}
        result.update(
            normalized_node_counts=[len(old), len(new)],
            dependency_record_counts=[sum(len(n["deps"]) for n in nodes.values()) for nodes in (old, new)],
            removed=sorted(old.keys() - new.keys()),
            added=sorted(new.keys() - old.keys()),
            changed=sorted(k for k in old.keys() & new.keys() if old[k] != new[k]),
            normalized_graph_sha256=[
                hashlib.sha256(json.dumps(g, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
                for g in (a, b)
            ],
        )
        if a == b:
            result["status"] = "accepted"
    except (KeyError, TypeError, ValueError) as exc:
        result["error"] = str(exc)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "validate", "metadata"))
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("name")
    parser.add_argument("version")
    parser.add_argument("checksum")
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    if args.mode == "metadata":
        result = compare_resolved(json.loads(args.before.read_text()), json.loads(args.after.read_text()), args.name, args.version)
        args.receipt.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        if result["status"] != "accepted":
            sys.exit("unexpected target-resolved graph delta (see structured receipt)")
        return
    before = args.before.read_bytes().decode("utf-8")
    if args.mode == "prepare":
        try:
            after = prepare(before, args.name, args.version, args.checksum)
        except (KeyError, TypeError, ValueError) as exc:
            args.receipt.write_text(json.dumps({"status": "rejected", "error": str(exc)}, indent=2) + "\n")
            raise SystemExit("cannot prepare exact overlay lock") from exc
        args.after.write_bytes(after.encode("utf-8"))
    else:
        after = args.after.read_bytes().decode("utf-8")
    result = compare(before, after, args.name, args.version, args.checksum)
    args.receipt.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    if result["status"] != "accepted":
        sys.exit("unexpected lock graph delta (see structured receipt)")


if __name__ == "__main__":
    main()
