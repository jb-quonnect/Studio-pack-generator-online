"""Liste « Ma Lunii » : sélection, clavier, glisser-déposer, annulation, application groupée.

Exécute static/lunii_manager.js sous Node avec un faux DOM et un faux appareil
(tests/lunii_list_runner.mjs). Ignoré si Node n'est pas installé.
"""

import json
import os
import shutil
import subprocess
import unittest

from tests.helpers import ROOT

NODE = shutil.which("node")


def uuid_hex(n: int) -> str:
    return f"{n:02x}" * 16


@unittest.skipUnless(NODE, "Node.js absent")
class LuniiListJsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        proc = subprocess.run(
            [NODE, os.path.join(ROOT, "tests", "lunii_list_runner.mjs"),
             os.path.join(ROOT, "static", "lunii_manager.js")],
            capture_output=True, text=True, encoding="utf-8", timeout=60)
        assert proc.returncode == 0, proc.stderr
        cls.out = json.loads(proc.stdout.strip().splitlines()[-1])

    def test_handlers_are_bound(self):
        for ev in ("keydown", "click", "dragstart", "dragover", "drop"):
            self.assertIn(ev, self.out["bound"])

    def test_alt_arrow_moves_selection(self):
        self.assertEqual(self.out["altUp"], ["P1", "P3", "P2", "P4", "P5"])

    def test_shift_extends_delete_removes_ctrl_z_restores(self):
        self.assertEqual(self.out["rangeSel"], 3)
        self.assertEqual(self.out["removedAfterDelete"], 3)
        self.assertEqual(self.out["removedAfterUndo"], 0)

    def test_drop_moves_and_counts_as_one_change(self):
        self.assertEqual(self.out["afterDrop"], ["P5", "P1", "P3", "P2", "P4"])
        self.assertGreaterEqual(self.out["dirty"], 1)

    def test_apply_writes_pi_once_and_removes_only_the_removed_pack(self):
        self.assertEqual(self.out["removedDirs"], ["02020202"])
        expected = "".join(uuid_hex(n) for n in (5, 1, 3, 4))
        self.assertEqual(self.out["piHex"], expected)
        self.assertEqual(self.out["packsAfter"], ["P5", "P1", "P3", "P4"])


if __name__ == "__main__":
    unittest.main()
