#!/usr/bin/env python3
"""Synthetic aggregate-only controls; not native geometry evidence."""
import json
import tempfile
import unittest
from pathlib import Path

from summarize_matrix import KINDS, summarize


class MatrixSummary(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.addCleanup(self.directory.cleanup)
        for name in KINDS:
            for mode in ("bare", "managed"):
                for scale in (1, 2):
                    lane = f"{name}-{mode}-{scale}"
                    self.write(lane, name == "gpui-patched")

    def write(self, lane, contract):
        name, mode, scale = lane.rsplit("-", 2)
        actions = [{"name": a, "observations": [{"phase": phase, "contract": contract}
                    for phase in ["before_0.0", "before_0.25", "before_1.0", "before_2.0", "after_pointer", "after_click_0.25", "after_click_1.0"]]}
                   for a in ["initial", "move1", "resize", "move2", "move_resize"]]
        report = {"status": "observed", "kind": name.split("-")[0], "mode": mode,
                  "requested_scale": int(scale), "actions": actions, "screen_origin_contract": contract}
        (self.root / f"{lane}.json").write_text(json.dumps(report))
        (self.root / f"{lane}-exit.txt").write_text("0")

    def test_baseline_failure_is_observation(self):
        r = summarize(self.root)
        self.assertEqual(r["status"], "passed")
        self.assertEqual(len(r["lanes"]), 12)

    def test_failed_launcher_does_not_hide_later_lanes(self):
        (self.root / "egui-observed-managed-1-exit.txt").write_text("1")
        r = summarize(self.root)
        self.assertEqual(r["status"], "failed")
        self.assertEqual(len(r["lanes"]), 12)
        self.assertEqual(r["lanes"][2]["status"], "failed")
        self.assertEqual(r["lanes"][-1]["status"], "observed")

    def test_missing_report_fails(self):
        (self.root / "gpui-base-bare-1.json").unlink()
        self.assertEqual(summarize(self.root)["status"], "failed")

    def test_patched_contract_failure_fails(self):
        self.write("gpui-patched-managed-2", False)
        self.assertEqual(summarize(self.root)["status"], "failed")

    def test_truncated_samples_fail(self):
        p = self.root / "gpui-patched-bare-1.json"
        d = json.loads(p.read_text())
        d["actions"][0]["observations"].pop()
        p.write_text(json.dumps(d))
        self.assertEqual(summarize(self.root)["status"], "failed")

    def test_mismatched_identity_fails(self):
        p = self.root / "gpui-patched-bare-2.json"
        d = json.loads(p.read_text())
        d["requested_scale"] = 1
        p.write_text(json.dumps(d))
        self.assertEqual(summarize(self.root)["status"], "failed")


if __name__ == "__main__":
    unittest.main()
