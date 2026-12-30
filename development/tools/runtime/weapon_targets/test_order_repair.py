"""Run against a retail-based integrated deck, before or after this overlay."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fpv.build_data import Edat, MEMBER
from fpv.deploy import ACTIVE
from weapon_targets import order_repair as orders
from weapon_targets.aps import APSEditor


class Orders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        original = Edat(ACTIVE / "131544/NDF_Win.dat").get(MEMBER)
        cls.before = APSEditor(original).db
        cls.data = orders.repair(original)
        cls.db = APSEditor(cls.data).db
        cls.rows = {row["unit"]: row for row in orders.audit(cls.db)}

    def test_coverage(self):
        self.assertEqual(len(self.rows), 675)
        for row in self.rows.values():
            self.assertFalse(row["missing"], row["unit"])
        for i in orders.CV + orders.ENGINEERS + orders.SHIPS:
            self.assertTrue(orders.armed(self.db, i))
            self.assertTrue(set(orders.FIRE) <= set(self.rows[i]["enabled"]))
        for i in orders.SUPPLY:
            self.assertIn("CanSupplyUnit", self.rows[i]["enabled"])
        for key, count in (("CanAirplanePatrol", 207), ("CanEnterDistrict", 98),
                           ("CanReverse", 249), ("CanLand", 73)):
            self.assertEqual(sum(key in r["required"] for r in self.rows.values()), count)

    def test_retail_and_other_orders(self):
        self.assertEqual(self.before.o[:orders.FIRST], self.db.o[:orders.FIRST])
        for row in orders.audit(self.before):
            self.assertEqual(sorted(row["enabled"] + row["missing"]), self.rows[row["unit"]]["enabled"])
        self.assertEqual(self.data, orders.repair(self.data))

    def test_scouts(self):
        for i in orders.SCOUTS:
            move = self.db.read(orders.module(self.db, i, "MouvementHandler"))
            self.assertEqual(move["Maxspeed"], 10400)
            phys = self.db.read(move["PhysicsConfiguration"]["ref"])
            self.assertEqual(phys["AgilityRadiusInMeter"], 350)
            self.assertAlmostEqual(phys["EnginePowerInTons"]/phys["MassInTons"], 7/12)
            self.assertAlmostEqual(phys["WingSizeInM2"]/phys["MassInTons"] * (200/750)**2, 20/12, 6)
            self.assertEqual(self.before.o[i], self.db.o[i])


if __name__ == "__main__":
    unittest.main()
