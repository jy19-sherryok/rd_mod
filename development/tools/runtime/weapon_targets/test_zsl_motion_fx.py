"""Offline tests of the ZSL-10 effects against pre-fix data and the packed rigs."""
import unittest

from fpv.build_data import Edat, MEMBER
from weapon_targets import zsl_motion_fx as fx
from weapon_targets.aps import APSEditor
from weapon_targets.build_data import STAGE


class ZslMotionFx(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = Edat(STAGE / "portrait-final/NDF_Win.dat").get(MEMBER)
        cls.before = APSEditor(raw).db
        cls.packed = fx.build(raw)
        cls.db = APSEditor(cls.packed).db

    def test_all_lods_and_both_variants(self):
        self.assertEqual(fx.targets(self.db), {"ZSL-10": 146538, "ZSL-10 CMD": 146394})
        rigs = Edat(STAGE / "c625/130278/131544/ZZ_1.dat").get(fx.SKELETONS)
        fx.verify_sockets(self.db, rigs)

    def test_surface_specific_events(self):
        db = self.db
        self.assertFalse(db.read(58997).get("OnWater", False))
        self.assertTrue(db.read(59084)["OnWater"])
        for tid in (146394, 146538):
            self.assertEqual(fx.events(self.before, tid), fx.ORIGINAL)
            events = fx.events(db, tid)
            self.assertEqual(len(set(events.values())), 3)
            for key, event in events.items():
                action = db.read(db.read(event)["ActionDescriptor"]["ref"])
                if key == fx.MOVE:
                    wheels = [db.read(r["ref"]) for r in action["Actions"]]
                    self.assertEqual([w["EffetToLaunch"]["ref"] for w in wheels], [102849, 102849])
                    self.assertEqual([w["SousMobile"] for w in wheels],
                                     ["FX_Fumee_Chenille_G", "FX_Fumee_Chenille_D"])
                else:
                    self.assertEqual(action["SousMobile"], "Chassis")
                    self.assertEqual(action["EffetToLaunch"]["ref"], 94193 if key == fx.SPLASH else 94194)
                    self.assertEqual(action["LocalVariables"], [{"ref": 94191}, {"ref": 94192}])

    def test_isolation_and_rebuild(self):
        changed = {i for i, old in enumerate(self.before.o) if self.db.o[i] != old}
        self.assertEqual(changed, {146394, 146538})
        self.assertEqual(len(self.db.o), len(self.before.o) + 8)
        self.assertEqual(fx.build(self.packed), self.packed)


if __name__ == "__main__":
    unittest.main()
