"""Regression checks against the pre-revision zubr-motion archive."""
import json
import unittest

from fpv.build_data import Edat, MEMBER
from weapon_targets import naval_cycle, naval_salvos, zubr_guns
from weapon_targets.aps import APSEditor
from weapon_targets.build_data import STAGE


class NavalCycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = STAGE / "zubr-motion"
        raw = Edat(folder / "NDF_Win.dat").get(MEMBER)
        cls.old = APSEditor(raw).db
        cls.meta = json.loads((folder / "weapon_targets.json").read_bytes())
        cls.result = naval_cycle.build(raw, cls.meta)
        cls.db = APSEditor(cls.result).db
        cls.record = cls.meta["naval_cycle"]

    def test_weapons(self):
        self.assertEqual((len(self.record["ammo"]), len(self.record["units"]),
                          self.record["variants"]), (134, 73, 8375))
        for uid, kind, wm, t, m, a, _ in naval_salvos.installed_racks(self.old):
            if a in self.record["ammo"]:
                self.assertTrue(kind == "ship" or uid == zubr_guns.SEA)
                self.assertEqual(self.db.read(a)["TempsEntreDeuxSalves"],
                                 self.old.read(a)["TempsEntreDeuxTirs"])
            else:
                self.assertEqual(self.old.o[a], self.db.o[a])
            for i in (wm, t, m):
                self.assertEqual(self.old.o[i], self.db.o[i])
        self.assertEqual(len(self.record["shared"]), 9)
        self.assertNotIn(self.meta["fleet"]["ammo"], self.record["ammo"])

    def test_dust(self):
        zubr_guns.verify(self.db)
        naval_cycle.verify_dust(self.db, zubr_guns.SEA)
        for i in (58997, 59084, 59046, 94149, 102863):
            self.assertEqual(self.old.o[i], self.db.o[i])
        self.assertEqual(naval_cycle.build(self.result, self.meta), self.result)


if __name__ == "__main__":
    unittest.main()
