"""Receipt-only controls, no UI input."""
import json
import tempfile
import unittest
from pathlib import Path
from summarize_host_focus import summarize, focus_events

CHECKS={"one_enter_and_space_transaction":True,"tab_single_entry_exit":True,
        "modal_tab_trap_and_escape":True,"flip":True,"undo_redo":True,
        "keyboard_e2e4":"51591c0c064a84f80044370e157e60924247d3d4241a5290c85b189ac0938b58",
        "physical_drag_d7d5":"9369e06e8af76cdc29231b80037734c279eff56a75f01cd2903f6f3adb39365a",
        "explicit_promotion":"ae1a32a0fa5f096d89e82fc46c2dc485b5a50e69161e74b797851c9b788d424c",
        "background_focus_loss_and_reentry":True}
GAIN='{"type":"native-host-focus-reconcile","previous":false,"actual":true}\n'


class HostFocusReceipt(unittest.TestCase):
    def fixture(self, root):
        (root/"order-exits.json").write_text(json.dumps({"standard_first_exit":0,"promotion_first_exit":0}))
        for order in ("standard-first","promotion-first"):
            folder=root/order
            folder.mkdir()
            (folder/"interaction-summary.json").write_text(json.dumps({"status":"passed","checks":CHECKS}))
            for scene in ("standard","promotion"):
                (folder/scene).mkdir()
                (folder/scene/"target.log").write_text(GAIN if order=="standard-first" and scene=="promotion" else "")
        (root/"standard-first"/"background"/"peer").mkdir(parents=True)
        (root/"standard-first"/"background"/"target.log").write_text("")
        (root/"standard-first"/"background"/"peer"/"target.log").write_text("")

    def test_only_actual_second_process_causal_gain_qualifies(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.fixture(root)
            self.assertEqual(summarize(root)["status"],"passed")
            (root/"standard-first"/"promotion"/"target.log").write_text("")
            (root/"standard-first"/"standard"/"target.log").write_text(GAIN)
            self.assertEqual(summarize(root)["status"],"behavior-passed-cause-unproven")

    def test_missing_background_does_not_pass(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.fixture(root)
            (root/"standard-first"/"interaction-summary.json").write_text(json.dumps({"status":"passed","checks":dict(CHECKS,background_focus_loss_and_reentry=False)}))
            self.assertEqual(summarize(root)["status"],"failed")

    def test_rejected_malformed_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"log"
            for row in ('{"type":"native-host-focus-reconcile","previous":false,"actual":false}', '{"type":"native-host-focus-reconcile","previous":"false","actual":true}'):
                p.write_text(row)
                with self.assertRaises(ValueError): focus_events(p)


if __name__=="__main__":
    unittest.main()
