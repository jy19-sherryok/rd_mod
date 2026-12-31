"""Read-only integration checks. RD_SMALL_CRAFT_NDF can select a staged NDF_Win.dat."""

import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fpv.build_data import Edat, MEMBER
from fpv.deploy import ACTIVE
from awacs.build_data import body
from weapon_targets.aps import APSEditor
from weapon_targets.classification import ANTISHIP_TOKEN
from weapon_targets.naval_salvos import installed_racks
from weapon_targets import small_craft


class SmallCraft(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(os.environ.get("RD_SMALL_CRAFT_NDF", ACTIVE / "131544/NDF_Win.dat"))
        original = Edat(path).get(MEMBER)
        cls.packed, cls.report = small_craft.repair(original)
        small_craft.verify(original, cls.packed, cls.report)
        cls.db = APSEditor(cls.packed).db

    def test_eligible_craft_and_controls(self):
        db = self.db
        def damage(uid):
            return db.read(body(db, dict(db.read(uid)["Modules"])["Damage"]))

        craft = {row["unit"] for row in self.report["units"]}
        self.assertEqual(craft, {141146, 151681, 152735, 152779, 162882, 162936,
                                170345, 170517, 170521, 170561, 170591})
        for uid in craft | {20290, 20269, 152706}:  # Yuqing, LCM-8, river command boat
            self.assertNotIn(small_craft.FIELD, damage(uid), uid)
        # Retail supply boat, combatants, and both forms of large landing ships.
        for uid in (20270, 139313, 159868, 159912, 162747, 162777,
                    170459, 170479, 156029, 170656):
            self.assertTrue(damage(uid)[small_craft.FIELD], uid)

    def test_ranges_including_ew_variants(self):
        # Check *all* ASMs, including unmounted EW copies that may replace a
        # round during play. This is a channel test, not a damage or hit test.
        db = self.db
        mounted = {a for *_, a, _slot in installed_racks(db)}
        asm = set()
        for i in range(len(db.o)):
            if db.cls(i) != "TAmmunition":
                continue
            ammo = db.decode(i)
            if ammo.get("TypeArme") != ANTISHIP_TOKEN:
                continue
            asm.add(i)
            self.assertGreater(ammo["PorteeMaximaleBateaux"], 0, i)
            self.assertEqual(ammo.get("PorteeMaximale", 0), 0, i)
        self.assertTrue({89764, 91415, 92734, 142723, 142726} <= asm)
        sea_only = {i for i in mounted if db.read(i).get("PorteeMaximaleBateaux", 0) > 0
                    and not db.read(i).get("PorteeMaximale", 0)}
        self.assertEqual(asm & mounted, sea_only)
        self.assertTrue(sea_only and asm - mounted)
        for i in (89675, 89734, 141776):  # gun, 14.5 mm, CM-502KG
            self.assertGreater(db.read(i)["PorteeMaximale"], 0)

    def test_damage_rules_remain_independent(self):
        db = self.db
        matrix, = (dict(db.read(i)["Values"]) for i in range(len(db.o))
                   if db.cls(i) == "TGameplayArmeArmureContainer")
        for row in self.report["units"]:
            common = db.read(db.read(row["damage"])["CommonDamageDescriptor"]["ref"])
            armor = db.read(common["BlindageProperties"]["ref"])
            side = db.read(armor["ArmorDescriptorSides"]["ref"])["BaseBlindage"]
            # An ordinary gun and ATGM have a positive side armor multiplier.
            # An ASM retains damage if contact occurs, but cannot lock this hull.
            for ammo in (89675, 141776, 89764):
                self.assertGreater(matrix[db.read(ammo)["Arme"]][side], 0)
            # The MG has range, but the native armor table still stops it.
            self.assertEqual(matrix[db.read(89734)["Arme"]][side], 0)

    def test_repeat_is_noop(self):
        again, report = small_craft.repair(self.packed)
        self.assertIs(again, self.packed)
        self.assertEqual(report["changed"], [])

    def test_zubr_only_changes_the_spawned_hull(self):
        from weapon_targets import zubr_motion as z

        db = self.db
        hull, ticket = z.craft(db)
        if db.read(hull)["UnitMovingType"] == 9:
            # Historical pre-migration snapshots are also valid test inputs.
            spec = dict(land_kmh=70, road_kmh=110, water_kmh=112.5)
            db = APSEditor(z.build(self.packed, {"components": []}, spec)).db
        movement = z.controller(db, hull, z.MOVE)
        self.assertEqual(movement["VehicleSubType"], 3)
        self.assertAlmostEqual(movement["Maxspeed"] / 52, 70)
        self.assertAlmostEqual(70 * (1 + movement["SpeedBonusOnRoad"]), 110, places=4)
        self.assertEqual(z.controller(db, hull, "Transporter")["Categories"], ["barge"])
        self.assertEqual(db.read(ticket)["ProductionPrice"], [305] * 5)
        for uid in [hull, ticket, 170345, z.YUQING]:
            company = z.controller(db, uid, "CompanyUnit")["CompanyDescriptor"]["ref"]
            motion = z.controller(db, uid, z.MOVE)
            self.assertEqual(db.read(uid)["Factory"], 12)
            for row in (db.read(uid), db.read(company), motion):
                self.assertEqual(row["UnitMovingType"], 8 if uid == hull else 9)
            if uid != hull:
                self.assertEqual(motion["Maxspeed"], 19500)
                self.assertNotEqual(z.modules(db, uid)[z.MOVE], z.modules(db, hull)[z.MOVE])


if __name__ == "__main__":
    unittest.main()
