"""Local regression against the 565 data and installed, independently packed rigs."""
from collections import Counter
import json
import unittest

from fpv.build_data import Edat, MEMBER
from fpv.deploy import ACTIVE
from weapon_targets import amphibious_fx as fx, apron, zubr_rig
from weapon_targets.aps import APSEditor
from weapon_targets.build_data import CONFIG, STAGE


class AmphibiousFX(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = json.loads(CONFIG.read_bytes())["road_speed"]
        raw = Edat(STAGE.parent / "sea-entry-565/NDF_Win.dat").get(MEMBER)
        cls.old = APSEditor(raw).db
        cls.data = fx.gameplay(raw, cls.spec)
        cls.db = APSEditor(cls.data).db
        cls.rows, cls.owners = fx.vehicles(cls.db, cls.spec)

    def test_isolation(self):
        self.assertEqual(fx.gameplay(self.data, self.spec), self.data)
        self.assertEqual(fx.zsl_motion_fx.build(self.data), self.data)
        old, new = self.old, self.db
        diff = {i for i, (a, b) in enumerate(zip(old.o, new.o, strict=True)) if a != b}
        self.assertEqual(len(diff), 39)
        active = {r.uid for r in self.rows if r.kind != "internal"}
        self.assertEqual((len(active), len(self.rows)), (467, 471))
        self.assertEqual(set.union(*(self.owners[t] for t in diff)) - active, {170521})
        for t in diff:
            before, after = old.read(t), new.read(t)
            self.assertEqual(before.keys(), after.keys())
            self.assertFalse({k for k in before if before[k] != after[k]} - {"Operators", "Actions"})
            self.assertEqual([o for o in after["Operators"] if o != {"ref": 59084}],
                             [o for o in before["Operators"] if o != {"ref": 59084}])
            def others(obj):
                return [(k, v) for k, v in obj["Actions"] if k not in ([fx.MOVE], [fx.WAKE], [fx.SPLASH])]
            self.assertEqual(others(before), others(after))

    def test_trigger_selection(self):
        wheels = set()
        counts = Counter()
        for r in self.rows:
            if r.kind == "internal":
                self.assertEqual(self.old.o[r.tid], self.db.o[r.tid])
                continue
            old = fx.actions(self.old.read(r.tid))
            events = fx.actions(self.db.read(r.tid))
            self.assertEqual(set(events), {fx.MOVE, fx.WAKE, fx.SPLASH})
            fx.required(self.db, r)
            if old[fx.MOVE] != events[fx.MOVE]:
                self.assertEqual((old[fx.MOVE], events[fx.MOVE]), (59046, 59010))
                wheels.add(r.name)
            counts["water"] += fx.WAKE not in old
            counts["operator"] += {"ref": 59084} not in self.old.read(r.tid)["Operators"]
            if r.name in fx.zsl_motion_fx.MODELS:
                self.assertEqual(fx.ports(self.old, old[fx.WAKE]), ("chassis",))
                self.assertEqual(fx.ports(self.db, events[fx.WAKE]), ("fx_eau",))
        self.assertEqual(wheels, {"M1129 MCV", "M1130 CV", "ACV-P", "ACV-30", "ACV-C", "CM-32 CV"})
        self.assertEqual(counts, {"water": 28, "operator": 31})

    def test_placement(self):
        box = (-188, -99, 0, 180, 99, 228)
        for side, sign in (("g", -1), ("d", 1)):
            x, y, z = fx.locate("fx_fumee_chenille_" + side + "1", box, {})[2][3::4]
            self.assertTrue(-188 < x < 0 and 0 < y*sign < 99 and z == 0)
        markers = {"roue_g_01": (-100, -60, 25), "roue_g_02": (-75, -60, 25)}
        self.assertEqual(fx.locate("fx_fumee_roue_g1", box, markers)[2][3::4], (-100, -60, 0))
        self.assertTrue(0 < fx.locate("fx_eau", box, {})[2][11] < 228)

    def test_packed_banks(self):
        self.assertEqual(fx.verify(self.data, self.spec, ACTIVE), self.rows)
        archive = Edat(ACTIVE / fx.BANK)
        spk = archive.get(fx.SKELETONS)
        zubr_rig.skeletons(spk, verify=True)
        files, block = apron.skeleton_index(spk)
        boxes = apron.mesh_bounds(archive.get(fx.SKELETONS.replace("skeleton", "mesh")))
        for r in self.rows:
            if r.name not in ("M5 RIPSAW", "SHARP CLAW", "ZSL-10 CMD", "ZSL-10"):
                continue
            lo, left, _, hi, right, top = boxes[r.paths[0]]
            for path in r.paths:
                marks = fx.positions(block(files[path]))
                for key in fx.required(self.db, r):
                    x, y, z = marks[key]
                    self.assertTrue(lo < x < hi and left < y < right and -.01 <= z < top)
                    self.assertEqual(x > 0, key == "fx_eau")


if __name__ == "__main__":
    unittest.main()
