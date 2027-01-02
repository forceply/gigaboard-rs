"""Synthetic harness controls only: no OS event dispatch."""
import argparse
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from run_interaction import run, input_command, focus, control, golden, Session, START, single_gpui_select, windows_focus_receipt
from test_check_board import fixture


class InteractionGuards(unittest.TestCase):
    def test_no_disposable_authorization_no_native_launch(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict("os.environ",{},clear=True), patch("run_interaction.subprocess.Popen") as launch:
            args=argparse.Namespace(output=Path(folder)/"out",toolkit="gpui",platform="windows-uia")
            self.assertEqual(run(args),2)
            launch.assert_not_called()

    def test_native_control_requires_unique_enabled_button(self):
        a,_=fixture()
        c={"name":"Queen","role":"AXButton","enabled":True,"bounds":[1,1,40,40]}
        a["controls"]=[c]
        self.assertEqual(control(a,"Queen"),c)
        a["controls"]=[c,c]
        self.assertRaises(ValueError,control,a,"Queen")
        a["controls"]=[dict(c,enabled=False)]
        self.assertRaises(ValueError,control,a,"Queen")

    def test_actual_focus_not_inferred_from_audit(self):
        a,_=fixture()
        a["cells"][12]["focused"]=True
        self.assertEqual(focus(a),[a["cells"][12]["name"].split()[0]])

    def test_fresh_audit_required(self):
        s=Session.__new__(Session)
        a,_=fixture()
        s.wait=Mock(side_effect=lambda label,predicate: (predicate(a,[{"board96_sha256":START}]),predicate(a,[{"board96_sha256":START},{"board96_sha256":START}])))
        stale,fresh=s.expect("test",START,{"A1":"empty"},1)
        self.assertFalse(stale)
        self.assertTrue(fresh)

    def test_native_command_is_explicit_pid_window_binding(self):
        result=input_command("windows-uia",Path("input.ps1"),123,"456","drag",xy=(12,34),to=(56,78))
        self.assertIn("-TargetPid",result);self.assertEqual(result[result.index("-TargetPid")+1],"123")
        self.assertEqual(result[result.index("-WindowId")+1],"456")
        self.assertEqual(result[-8:],["-X","12","-Y","34","-ToX","56","-ToY","78"])
        self.assertEqual(input_command("macos-ax",Path("input"),123,"456","key","Enter"),["input","123","456","key","Enter","0","0","0","0"])

    def test_extra_native_select_is_rejected_even_if_final_matches(self):
        one={"event":"select","selected":12,"board96_sha256":START}
        clear={"event":"select","selected":None,"board96_sha256":START}
        self.assertTrue(single_gpui_select([one],0,12,START))
        self.assertRaises(ValueError,single_gpui_select,[one,clear],0,12,START)
        self.assertRaises(ValueError,single_gpui_select,[one,clear,one],0,12,START)
        self.assertRaises(ValueError,single_gpui_select,[one],1,12,START)

    def test_windows_focus_receipt_requires_owned_keyboard_focus(self):
        actual={"available":True,"ownedKeyboardFocus":True}
        good={"before":actual,"after":actual}
        self.assertEqual(windows_focus_receipt(good,"key"),good)
        for bad in (None,{},{"before":actual,"after":None},
                    {"before":dict(actual,available=False),"after":actual},
                    {"before":dict(actual,ownedKeyboardFocus=False),"after":actual},
                    {"before":actual,"after":dict(actual,ownedKeyboardFocus=False)}):
            self.assertRaises(ValueError,windows_focus_receipt,bad,"key")
        # Activation itself may transition an unfocused window into focus;
        # only actual subsequent key dispatch requires ownership at both ends.
        transition={"before":dict(actual,ownedKeyboardFocus=False),"after":actual}
        self.assertEqual(windows_focus_receipt(transition,"activate"),transition)

    def test_background_requires_independent_global_loss_and_zero_subtree_focus(self):
        from run_interaction import background_has_no_focus
        a,_=fixture()
        for cell in a["cells"]:
            cell["focused"]=False
        a["controls"]=[{"name":name,"focused":False} for name in ("Reset","Undo","Redo","Flip board","High contrast","200% text")]
        a["root_keyboard_focus"]=False
        a["global_uia_focus"]={"available":True,"present":True,"owned":False}
        self.assertTrue(background_has_no_focus(a))
        for flag in ("available","present"):
            a["global_uia_focus"][flag]=False
            self.assertFalse(background_has_no_focus(a))
            a["global_uia_focus"][flag]=True
        a["global_uia_focus"]["owned"]=True
        self.assertFalse(background_has_no_focus(a))
        a["global_uia_focus"]["owned"]=False
        a["controls"][0]["focused"]=True
        self.assertFalse(background_has_no_focus(a))
        a["controls"][0]["focused"]=False
        a["cells"][0]["focused"]=True
        self.assertFalse(background_has_no_focus(a))
        a["cells"][0]["focused"]=False
        a["root_keyboard_focus"]=True
        self.assertFalse(background_has_no_focus(a))

    def test_owned_focus_requires_independent_matching_uia_descendant(self):
        from run_interaction import owns_board_focus
        a,_=fixture()
        for cell in a["cells"]:
            cell["focused"]=False
        cell=a["cells"][0]
        cell["focused"]=True
        square=cell["name"].split()[0]
        a["controls"]=[{"name":"Reset","focused":False}]
        a["root_keyboard_focus"]=False
        a["global_uia_focus"]={"available":True,"present":True,"owned":True,"focused":True,
                               "role":"ControlType.DataItem","name":cell["name"]}
        self.assertTrue(owns_board_focus(a,square))
        a["global_uia_focus"]["owned"]=False
        self.assertFalse(owns_board_focus(a,square))
        a["global_uia_focus"]["owned"]=True
        a["global_uia_focus"]["name"]="Different item"
        self.assertFalse(owns_board_focus(a,square))

    def test_bad_golden_fails_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"golden"
            p.write_text("start "+"00"*96+"\n")
            self.assertRaises(ValueError,golden,p)


if __name__=="__main__":
    unittest.main()