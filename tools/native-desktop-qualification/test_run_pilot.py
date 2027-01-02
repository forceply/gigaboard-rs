"""Synthetic process/permission gate tests, not native desktop evidence."""
import argparse
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from run_pilot import run, collect, command, await_scene


class PilotGuards(unittest.TestCase):
    def test_without_hosted_disposable_authorization_no_launch(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ",{},clear=True), patch("run_pilot.subprocess.Popen") as launch:
            root=Path(tmp)/"evidence"
            args=argparse.Namespace(output=root,platform="windows-uia",toolkit="gpui",binary=Path("must-not-launch"),observer=Path("unused"))
            self.assertEqual(run(args),2)
            launch.assert_not_called()
            self.assertEqual(json.loads((root/"pilot-summary.json").read_text())["status"],"blocked")

    def test_exited_child_not_observed(self):
        with tempfile.TemporaryDirectory() as tmp:
            child=Mock(pid=123,returncode=1)
            child.poll.return_value=1
            with patch("run_pilot.subprocess.run") as observer, self.assertRaisesRegex(RuntimeError,"target exited"):
                collect("windows-uia",Path("observer"),child,Path(tmp),"initial")
            observer.assert_not_called()

    def test_blocked_receipt_is_not_a_pass(self):
        with patch("run_pilot.collect", return_value=({"status":"blocked","error":"AX denied"},2)), self.assertRaises(PermissionError):
            await_scene("macos-ax",Path("observer"),Mock(),Path("."),"initial", Mock())

    def test_window_request_explicit_argument_binding(self):
        win=command("windows-uia",Path("observer.ps1"),123,Path("receipt.json"),"move",100,80)
        self.assertEqual(win[-6:],["-Action","move","-A","100","-B","80"])
        mac=command("macos-ax",Path("observer"),123,Path("receipt.json"),"resize",400,500)
        self.assertEqual(mac[-3:],["resize","400","500"])


if __name__=="__main__":
    unittest.main()
