"""Synthetic validator controls only: these are not native observations."""
import copy
import unittest
from check_board import pure_move

def fixture():
    cells = [{"name": f"{file}{rank} empty", "role": "ControlType.DataItem", "bounds": [10+i*40, 20+j*40, 40, 40]}
             for i, file in enumerate("ABCDEFGH") for j, rank in enumerate(range(1,9))]
    a = {"status": "observed", "platform": "windows-uia", "pid": 123, "window_id": "owned",
         "window_bounds":[0,0,400,400], "cells": cells}
    b = copy.deepcopy(a)
    b["window_bounds"][:2] = [100,80]
    for cell in b["cells"]:
        cell["bounds"][0] += 100
        cell["bounds"][1] += 80
    return a,b

class NativeGate(unittest.TestCase):
    def test_exact_translation(self):
        self.assertEqual(pure_move(*fixture())["squares"],64)

    def test_stale_bounds(self):
        a,b=fixture()
        b["cells"] = a["cells"]
        self.assertRaisesRegex(ValueError, "did not follow", pure_move,a,b)

    def test_missing_and_duplicate(self):
        a,b=fixture()
        b["cells"].pop()
        self.assertRaises(ValueError,pure_move,a,b)
        a,b=fixture()
        b["cells"].append(b["cells"][0])
        self.assertRaises(ValueError,pure_move,a,b)

    def test_wrong_owner_and_resize(self):
        a,b=fixture()
        b["pid"]=124
        self.assertRaises(ValueError,pure_move,a,b)
        a,b=fixture()
        b["window_bounds"][2]+=30
        self.assertRaises(ValueError,pure_move,a,b)

    def test_blocked_permission_not_pass(self):
        a,b=fixture()
        b["status"]="blocked"
        self.assertRaises(ValueError,pure_move,a,b)

    def test_semantic_change_not_pass(self):
        a,b=fixture()
        b["cells"][0]["name"]="A1 white rook"
        self.assertRaises(ValueError,pure_move,a,b)

if __name__=="__main__":
    unittest.main()
