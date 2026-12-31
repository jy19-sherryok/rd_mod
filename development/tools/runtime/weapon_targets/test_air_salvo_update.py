"""Read the zubr-motion snapshot, rebuild only the air update and check its scope."""
import json
import math
import unittest
from collections import Counter

from awacs.build_data import body
from fpv.build_data import Edat, MEMBER
from weapon_targets import air_salvo_update as update
from weapon_targets.aps import APSEditor
from weapon_targets.build_data import STAGE


class AirSalvo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = STAGE / "zubr-motion"
        cls.meta = json.loads((base / "weapon_targets.json").read_bytes())
        packed = Edat(base / "NDF_Win.dat").get(MEMBER)
        cls.old = APSEditor(packed).db
        cls.result = update.build(packed, cls.meta)
        cls.db = APSEditor(cls.result).db
        cls.info = cls.meta["air_salvo_update"]

    def manager(self, uid):
        return self.db.read(body(self.db, dict(self.db.read(uid)["Modules"])["WeaponManager"]))

    def test_winchester(self):
        rows = self.info["atgm"]
        self.assertEqual(len(rows), 36)
        self.assertEqual(sum(r["changed"] for r in rows), 28)
        for row in rows:
            manager = self.db.read(row["manager"])
            self.assertTrue(manager["HasMainSalvo"])
            slots = [i for i, on in enumerate(manager["SalvoIsMainSalvo"]) if on]
            self.assertEqual(slots, row["slots"])
            self.assertEqual(manager["Salves"], self.old.read(row["manager"])["Salves"])
            self.assertTrue(all(manager["Salves"][i] > 0 for i in slots))
        # The four-round LINK strike in the game log consumes slot 3.
        # Both the cannon and IR-AAMs can still be present at Winchester.
        for uid in (136157, 136955, 137216, 137825, 150017, 150986, 158985, 159185):
            self.assertEqual(self.manager(uid)["SalvoIsMainSalvo"], [False, False, False, True])

    def test_air_racks(self):
        kinds = {a["id"]: a["kind"] for a in self.meta["ammo_tags"]["ammo"]}
        rows = self.info["racks"]
        self.assertEqual(len({u for r in rows for u in r["units"]}), 129)
        self.assertEqual(Counter(kinds[a] for r in rows for a in r["ammo"] for _ in r["units"]),
                         {"IR_AA": 114, "RADAR_AAM": 44})
        for r in rows:
            tr = self.db.read(r["turret"])
            self.assertEqual(self.db.cls(r["turret"]), update.FIXED)
            self.assertAlmostEqual(math.degrees(tr["AngleRotationMax"]), 120, places=4)
            self.assertEqual(tr["MountedWeaponDescriptorList"],
                             self.old.read(r["source"])["MountedWeaponDescriptorList"])
        self.assertEqual(self.db.o[127427], self.old.o[127427])
        self.assertEqual(len(self.db.o), len(self.old.o) + 3)

    def test_full_salvo(self):
        fs = self.meta["full_salvo"]
        self.assertEqual(len(self.info["full_salvo"]), 11)
        for p in fs["planes"]:
            tr = self.db.read(p["turret"])
            modern = p["unit"] != 20809
            self.assertEqual(p["unit"] in self.info["full_salvo"], modern)
            self.assertAlmostEqual(math.degrees(tr["AngleRotationMax"]), 120 if modern else 80, places=4)
            self.assertIn({"ref": p["turret"]}, self.manager(p["unit"])["TurretDescriptorList"])
            for ref, aid in zip(tr["MountedWeaponDescriptorList"], (p["ammo"], fs["command"]), strict=True):
                mount = self.db.read(ref["ref"])
                self.assertEqual(mount["SalvoStockIndex"], p["stock"])
                self.assertEqual(mount["Ammunition"]["ref"], aid)
                self.assertEqual(self.db.o[aid], self.old.o[aid])

    def test_no_double_edit(self):
        self.assertEqual(update.build(self.result, self.meta), self.result)


if __name__ == "__main__":
    unittest.main()
