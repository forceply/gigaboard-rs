#!/usr/bin/env python3
"""Independent negative controls for the exact-pinned lock transition."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from validate_overlay import REGISTRY, compare, compare_resolved, prepare

DIGEST = "a" * 64
DEPENDENCY_DIGEST = "b" * 64
OLD = f'''version = 4

[[package]]
name = "adapter"
version = "1.0.0"
dependencies = ["overlay", "other 2.0.0"]

[[package]]
name = "overlay"
version = "0.3.15"
source = "{REGISTRY}"
checksum = "{DIGEST}"
dependencies = ["other 2.0.0"]

[[package]]
name = "other"
version = "1.0.0"
source = "{REGISTRY}"
checksum = "{DEPENDENCY_DIGEST}"

[[package]]
name = "other"
version = "2.0.0"
source = "{REGISTRY}"
checksum = "{DEPENDENCY_DIGEST}"
'''


class ExactOverlay(unittest.TestCase):
    def setUp(self):
        self.overlay = prepare(OLD, "overlay", "0.3.15", DIGEST)

    def compare(self, candidate):
        return compare(OLD, candidate, "overlay", "0.3.15", DIGEST)

    def test_only_target_identity_changes(self):
        expected = OLD.replace(f'source = "{REGISTRY}"\nchecksum = "{DIGEST}"\n', "")
        self.assertEqual(self.overlay, expected)
        receipt = self.compare(self.overlay)
        self.assertEqual(receipt["status"], "accepted")
        self.assertEqual(receipt["normalized_package_counts"], [4, 4])
        self.assertEqual(receipt["changed"], [])

    def test_transitive_edge_drift_rejected_even_same_package_identities(self):
        receipt = self.compare(self.overlay.replace('["other 2.0.0"]', '["other 1.0.0"]'))
        self.assertEqual(receipt["status"], "rejected")
        self.assertEqual(receipt["removed"], [])
        self.assertEqual(receipt["added"], [])
        self.assertEqual(len(receipt["changed"]), 1)

    def test_unrelated_windows_edge_not_normalized(self):
        before = OLD.replace('other', 'windows-sys')
        patched = prepare(before, "overlay", "0.3.15", DIGEST)
        drift = patched.replace('["windows-sys 2.0.0"]', '["windows-sys 1.0.0"]')
        self.assertEqual(compare(before, drift, "overlay", "0.3.15", DIGEST)["status"], "rejected")

    def test_transitive_checksum_rejected(self):
        receipt = self.compare(self.overlay.replace(DEPENDENCY_DIGEST, "c" * 64, 1))
        self.assertEqual(receipt["status"], "rejected")
        self.assertEqual(len(receipt["changed"]), 1)

    def test_wrong_overlay_version_rejected(self):
        receipt = self.compare(self.overlay.replace('version = "0.3.15"', 'version = "0.3.16"'))
        self.assertEqual(receipt["status"], "rejected")
        self.assertIn("exactly one", receipt["error"])

    def test_wrong_baseline_checksum_rejected(self):
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            prepare(OLD, "overlay", "0.3.15", "d" * 64)
        self.assertEqual(compare(OLD, self.overlay, "overlay", "0.3.15", "d" * 64)["status"], "rejected")

    def test_local_identity_cannot_keep_registry_checksum_or_source(self):
        self.assertEqual(self.compare(OLD)["status"], "rejected")
        self.assertEqual(self.compare(self.overlay.replace('version = "0.3.15"', 'version = "0.3.15"\nchecksum = "' + DIGEST + '"'))["status"], "rejected")

    def test_duplicate_identity_rejected(self):
        self.assertEqual(self.compare(self.overlay + f'\n[[package]]\nname="other"\nversion="1.0.0"\nsource="{REGISTRY}"\nchecksum="{DEPENDENCY_DIGEST}"\n')["status"], "rejected")

    def test_top_level_change_rejected(self):
        receipt = self.compare(self.overlay.replace("version = 4", "version = 3", 1))
        self.assertEqual(receipt["status"], "rejected")
        self.assertFalse(receipt["top_level_equal"])

    def test_rejected_cli_keeps_raw_lock_and_delta(self):
        script = Path(__file__).with_name("validate_overlay.py")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            before, after, output = (root / name for name in ("before.lock", "after.lock", "delta.json"))
            before.write_text(OLD)
            changed = self.overlay.replace('["other 2.0.0"]', '["other 1.0.0"]')
            after.write_text(changed)
            result = subprocess.run([sys.executable, str(script), "validate", str(before), str(after), "overlay", "0.3.15", DIGEST, str(output)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(after.read_text(), changed)
            self.assertEqual(json.loads(output.read_text())["status"], "rejected")
            self.assertIn("unexpected lock graph delta", result.stderr)

    def graph(self, local=False):
        path = "path+file:///scratch/overlay#overlay@0.3.15"
        pinned = f"{REGISTRY}#overlay@0.3.15"
        identity = path if local else pinned
        root = "path+file:///scratch/root#adapter@1.0.0"
        return {
            "packages": [{"name": "overlay", "version": "0.3.15", "id": identity, "source": None if local else REGISTRY}],
            "resolve": {"root": root, "nodes": [
                {"id": root, "dependencies": [identity], "deps": [{"name": "overlay", "pkg": identity, "dep_kinds": [{"kind": None, "target": "cfg(unix)"}]}], "features": []},
                {"id": identity, "dependencies": [], "deps": [], "features": ["x", "y"]},
            ]},
        }

    def test_resolved_exact_identity_and_feature_order(self):
        after = self.graph(local=True)
        after["resolve"]["nodes"].reverse()
        after["resolve"]["nodes"][0]["features"].reverse()
        receipt = compare_resolved(self.graph(), after, "overlay", "0.3.15")
        self.assertEqual(receipt["status"], "accepted")
        self.assertEqual(receipt["normalized_graph_sha256"][0], receipt["normalized_graph_sha256"][1])

    def test_resolved_feature_drift_rejected(self):
        after = self.graph(local=True)
        after["resolve"]["nodes"][1]["features"].remove("x")
        self.assertEqual(compare_resolved(self.graph(), after, "overlay", "0.3.15")["status"], "rejected")

    def test_resolved_target_edge_drift_rejected(self):
        after = self.graph(local=True)
        after["resolve"]["nodes"][0]["deps"][0]["dep_kinds"][0]["target"] = "cfg(windows)"
        self.assertEqual(compare_resolved(self.graph(), after, "overlay", "0.3.15")["status"], "rejected")

    def test_resolved_non_overlay_source_drift_rejected(self):
        after = self.graph(local=True)
        after["resolve"]["nodes"][0]["id"] = "path+file:///other/root#adapter@1.0.0"
        self.assertEqual(compare_resolved(self.graph(), after, "overlay", "0.3.15")["status"], "rejected")


if __name__ == "__main__":
    unittest.main()
