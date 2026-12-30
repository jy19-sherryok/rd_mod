"""Offline checks. Read the integrated table and exercise edits only in memory."""
from collections import defaultdict
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fpv.build_data import Edat, MEMBER
from fpv.deploy import ACTIVE
from weapon_targets import gun_balance as guns, naval_salvos as ns, weapon_icons
from weapon_targets.aps import APSEditor


class GunBalance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = Edat(ACTIVE / "131544/NDF_Win.dat").get(MEMBER)
        cls.before = APSEditor(raw).db
        cls.packed = guns.repair(raw)
        cls.db = APSEditor(cls.packed).db
        cls.racks = list(ns.installed_racks(cls.db))
        cls.meta = json.loads((ACTIVE / "weapon_targets.json").read_bytes())

    def test_all_new_mounts(self):
        # Grenade launchers share the auto-cannon tag. GSh-23L (91500) is
        # inherited from the IL-102 and is a dedicated rear HA defence mount.
        labels = weapon_icons.names(ACTIVE / "130278/131544")
        gl = {"QLU-11", "QLZ-04", "QLZ-87B", "M32 MGL", "Mk 19", "Mk 19 40mm"}
        tags = {r["id"]: r["tags"] for r in self.meta["ammo_tags"]["ammo"]}
        mounts = defaultdict(set)
        for u, _, w, t, m, a, s in self.racks:
            if u < 126019 or "GUN_AUTOCANNON" not in tags[a]:
                continue
            if a == 91500 or labels.get(self.db.read(a)["Name"]) in gl:
                continue
            # The CM-34 has separate AP and HE magazines on the same turret.
            mounts[u, t].add(a)
        self.assertGreater(len(mounts), 200)
        for key, rounds in mounts.items():
            self.assertTrue(any(self.db.read(a).get(ns.LOW) for a in rounds), (key, rounds))

    def test_feeds_and_ranges(self):
        targets = {he for _, _, he in guns.FEEDS.values()}
        self.assertEqual((len(guns.FEEDS), len(targets)), (11, 10))
        limits = {r["ammo"]: r["range"] for r in self.meta["interceptors"]}
        self.assertFalse(targets.intersection(a for a, _ in self.meta["ew_balance"]["ammo"]))
        for u, (s, ap, he) in guns.FEEDS.items():
            old, new = self.before.read(he), self.db.read(he)
            ref = 91277 if self.db.read(u)["UnitMovingType"] == 6 else 89125
            self.assertEqual(new, {**old, ns.LOW: self.db.read(ref)[ns.LOW]})
            self.assertEqual(new[ns.LOW], ns.game(1575))
            self.assertEqual(new[ns.PROJECTILE], limits[he])
            self.assertEqual(self.db.read(ap), self.before.read(ap))
            self.assertFalse(self.db.read(ap).get(ns.LOW))
            self.assertEqual(len({(w, t, slot) for i, _, w, t, _, a, slot in self.racks
                                  if i == u and a in (he, ap)}), 1)

    def test_salvo_isolation(self):
        expected = set(self.meta["modern_guns"]["ships"]) | {162556, 162579, 162747, 162777}
        self.assertEqual(set(guns.BATTERIES), expected)
        allowed = {he for _, _, he in guns.FEEDS.values()}
        cells = set()
        for u, _, w, t, m, a, s in self.racks:
            old, new = self.before.read(w)["Salves"], self.db.read(w)["Salves"]
            if u not in expected:
                self.assertEqual(old, new, u)
                continue
            allowed.add(w)
            slots = (0, 4) if u in (162556, 162579) else (0,)
            if s in slots:
                cells.add((u, s))
                self.assertEqual(new[s], guns.BATTERIES[u][1] * 5)
                self.assertIn(new[s], (old[s], old[s] * 5))
            self.assertEqual(new, [new[j] if j in slots else v for j, v in enumerate(old)])
        self.assertEqual((len(cells), len(allowed)), (27, 35))
        changed = {i for i, obj in enumerate(self.before.o) if obj != self.db.o[i]}
        self.assertTrue(changed <= allowed)
        self.assertEqual(self.racks, list(ns.installed_racks(self.before)))

    def test_idempotence(self):
        guns.verify(self.db)
        self.assertEqual(guns.repair(self.packed), self.packed)

    def test_unknown_stock_rejected(self):
        e = APSEditor(self.packed)
        w = next(w for u, _, w, *_ in self.racks if u == 139426)
        stock = list(e.db.read(w)["Salves"])
        stock[0] += 1
        e.patch(w, Salves=stock)
        with self.assertRaises(AssertionError):
            guns.verify(e.finish()[1])


if __name__ == "__main__":
    unittest.main()
