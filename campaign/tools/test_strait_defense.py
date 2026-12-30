"""Migration invariants which do not need a game installation or saved project."""

from copy import deepcopy
import unittest

from fleet_supply import equip_land
from strait_defense import ASSAULT, names, rename


class Labels(unittest.TestCase):
    def setUp(self):
        self.table = names()
        self.assertEqual(len(self.table), 531)
        groups = [dict(id=key, name=r["previous"] or r["display"], carrier=r["carrier"],
                       category="swim" if ASSAULT in r["display"] else "ground", side="red")
                  for key, r in self.table.items()]
        offers = [dict(id="shop-" + g["id"], group=g["id"], name=g["name"]) for g in groups]
        self.plan = dict(groups=groups, shop=offers)

    def test_approved_names_and_repeat(self):
        rename(self.plan)
        after = deepcopy(self.plan)
        rename(self.plan)
        self.assertEqual(self.plan, after)
        self.assertEqual(sum(ASSAULT in g["name"] for g in after["groups"]), 11)
        for g, offer in zip(after["groups"], after["shop"], strict=True):
            self.assertEqual(g["name"], self.table[g["id"]]["display"])
            self.assertEqual(g["name"], offer["name"])
            if g["carrier"]:
                self.assertIn(g["carrier"], self.table)

    def test_refuse_mismatches_before_any_rename(self):
        for key, i, change in (("groups", -1, dict(carrier="d0-US-LHA6")),
                               ("groups", 0, dict(category="swim")),
                               ("shop", -1, dict(name="手动定名"))):
            conflict = deepcopy(self.plan)
            conflict[key][i].update(change)
            before = deepcopy(conflict)
            with self.assertRaises(ValueError):
                rename(conflict)
            self.assertEqual(before, conflict)


class Supply(unittest.TestCase):
    @staticmethod
    def read(uid):
        if uid in (1, 2):
            return (dict(SupplyCapacity=1000 if uid == 1 else 0),)
        if uid == 3:
            return (dict(Default=dict(ref=1)),)
        return (dict(UnitMovingType=6 if uid == 4 else 9,
                     Modules=[] if uid == 5 else [("Supply", dict(ref=2 if uid == 6 else 3))]),)

    def test_actual_ship_supply_and_shared_templates(self):
        def group(k, category, *cards):
            return dict(id=k, side="blue" if k < 3 else "red", category=category,
                        units=[dict(unitId=u, count=1) for u in cards])

        rows = [group(0, "ground", 5, 4), group(1, "swim", 156029, 5),
                group(2, "amphibious", 4), group(3, "swim", 6),
                group(4, "fleet", 5), group(5, "ground", 4), group(6, "air", 5)]
        rows[5]["units"][0]["transportId"] = 5
        plan = dict(groups=rows, formationTemplates=deepcopy(rows))
        before = deepcopy(rows)
        changes = equip_land(plan, self)
        for key, groups in plan.items():
            self.assertEqual(changes[key], [0, 3, 5])
            for i, g in enumerate(groups):
                if i not in changes[key]:
                    self.assertEqual(g, before[i])
                    continue
                self.assertEqual(g["units"][:-1], before[i]["units"])
                boat = g["units"][-1]
                self.assertEqual((boat["unitId"], boat["count"]), (20270 if i == 0 else 20272, 1))
        self.assertFalse(any(equip_land(plan, self).values()))


if __name__ == "__main__":
    unittest.main()
