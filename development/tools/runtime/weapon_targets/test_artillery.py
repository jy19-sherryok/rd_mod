"""Exercise the integrated roster and projectiles without changing the install."""
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from weapon_targets import artillery as art, artillery_guidance, cruise_ranges
from weapon_targets.artillery_overlay import audit
from weapon_targets.balance_overlay import Edat, MEMBER, META, NDF, guid


class Artillery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = json.loads(META.read_bytes())
        raw = Edat(NDF).get(MEMBER)
        cls.original = art.APSEditor(raw).db
        cls.packed, cls.db = art.apply(raw, cls.meta)
        cls.rows = cls.meta["artillery"]
        cls.by_card = defaultdict(list)
        for r in cls.rows:
            cls.by_card[r["card"]].append(audit(cls.db, cls.meta, r))

    def test_retail_equivalents(self):
        self.assertEqual(len(self.rows), 69)
        self.assertEqual(len(self.by_card), 55)
        self.assertEqual(len(set().union(*(r["owners"] for r in self.rows))), 57)
        for sid, donor in ((1222, 83619), (1521, 85348), (1525, 85348)):
            firing = self.by_card[sid][0]
            a = self.original.read(donor)
            for k, field in (("max_m", "PorteeMaximale"), ("min_m", "PorteeMinimale"),
                             ("radius_m", art.RADIUS[0]), ("suppression_m", art.RADIUS[1])):
                self.assertEqual(art.game(firing[k]), a[field])
            self.assertEqual(firing["suppression"], a["SuppressDamages"])
        self.assertEqual(self.by_card[1521][0]["damage"], "AP 6")
        self.assertEqual(self.by_card[1222][0]["damage"], "HE 7")
        for sid in (1519, 1523, 1762, 1206, 1686, 1687, 1688):
            a = self.by_card[sid][0]
            self.assertEqual(art.game(a["max_m"]), self.db.read(85333)["PorteeMaximale"])
            self.assertTrue(a["damage"].startswith("HE "))
            self.assertEqual(a["salvo"], 1)

    def test_unmodified_retail_database(self):
        path = art.ROOT / "development/baseline/131544/RedDragon_131544.sqlite"
        sql = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        try:
            def read(i):
                row, = sql.execute("SELECT properties FROM raw_objects WHERE object_id=?", (i,)).fetchone()
                return json.loads(row)

            for anchor in art.RECIPE["anchors"].values():
                aid = anchor["ammo"]
                wm, = sql.execute("SELECT manager_id FROM loadout WHERE unit_id=? AND ammo_id=?",
                                  (anchor["unit"], aid)).fetchone()
                original = read(aid)
                self.assertEqual(original["NbTirParSalves"] * read(wm)["Salves"][0], anchor["rounds"])
                for k in (*art.RANGE, *art.SPREAD, *art.RADIUS, "TempsDeVisee", "PhysicalDamages",
                          "Arme", "SuppressDamages", "FX_vitesse_de_depart", "NbTirParSalves"):
                    self.assertEqual(original[k], self.db.read(aid)[k])
        finally:
            sql.close()

    def test_round_counts_and_pairings(self):
        for r in self.rows:
            a = audit(self.db, self.meta, r)
            self.assertEqual(a["rounds"], a["shots"])
            self.assertEqual(a["rounds"] % a["salvo"], 0)
            self.assertGreater(a["aim_s"], 0.2)
        self.assertEqual(self.by_card[1753][0]["max_m"], 23975)
        for sid, expected in {1214: (8, 8), 1217: (8, 8), 1220: (30, 6), 1230: (80, 40), 1758: (60, 20),
                              1759: (27, 9), 1760: (12, 6), 1757: (2, 1), 1044: (40, 4),
                              1518: (12, 12), 1519: (2, 1), 1520: (4, 1), 1521: (12, 12),
                              1522: (6, 6), 1523: (1, 1), 1524: (2, 1), 1525: (6, 6)}.items():
            a = self.by_card[sid][0]
            self.assertEqual((a["rounds"], a["salvo"]), expected)
        for i, j in ((1044, 1045), (1169, 1170), (1215, 1216), (1687, 1688),
                     (1522, 1761), (1523, 1762)):
            self.assertEqual(self.by_card[i], self.by_card[j])
        for sid in (1044, 1045):
            he, flash = self.by_card[sid]
            self.assertEqual(flash["damage"], "ILLUM")
            self.assertEqual(he["damage"], "HE 6")
            self.assertEqual(he["rounds"], flash["rounds"])
        for sid in (1208, 1210, 1219, 1221, 1223, 1225, 1227, 1232, 1515, 1517, 1754, 1756):
            he, smoke = self.by_card[sid]
            self.assertEqual(smoke["damage"], "SMK")
            self.assertEqual(he["rounds"] + smoke["rounds"], self.by_card[sid - 1][0]["rounds"])
            self.assertEqual(smoke["aim_s"] * 2, he["aim_s"])
            for k in ("speed_raw", "min_m", "max_m"):
                self.assertEqual(he[k], smoke[k])

    def test_untouched_racks_and_rules(self):
        allowed = {r["ammo"] for r in self.rows}
        slots = defaultdict(set)
        for unit, _, manager, _, mount, aid, slot in art.installed_racks(self.db):
            if aid not in allowed:
                self.assertEqual(self.db.o[aid], self.original.o[aid])
                continue
            slots[manager].add(slot)
            self.assertEqual(self.db.read(mount).get("SalvoStockIndex_ForInterface", 0), slot)
            if self.db.read(aid).get("MissileDescriptor"):
                allowed.add(self.db.read(aid)["HitRollRule"]["ref"])
            if slot == 1:
                allowed.add(mount)
        for w, selected in slots.items():
            old, new = self.original.read(w), self.db.read(w)
            expected = list(old["Salves"])
            for s in selected:
                expected[s] = new["Salves"][s]
            self.assertEqual(old | {"Salves": expected}, new)
        self.assertTrue({i for i, o in enumerate(self.original.o) if o != self.db.o[i]} <= allowed | slots.keys())
        for i in (34433, 85333, 85348, 83619, 83620, 134511, 134808, 106862, 133462):
            self.assertEqual(self.db.o[i], self.original.o[i])

    def test_guidance(self):
        for sid in (1519, 1523, 1762):
            a = self.by_card[sid][0]
            self.assertEqual((a["speed_raw"], a["precision"]), (82500, "85%"))
        self.assertEqual(self.by_card[1206][0]["precision"], "35–35 m")
        self.assertEqual(self.by_card[1522][0]["precision"], "35–70 m")
        for row in self.meta["chi46"]["ground"]:
            a = self.db.read(row["ammo"])
            for field, k in zip(art.RANGE, ("minimum", "maximum")):
                self.assertEqual(a[field + "Bateaux"], a[field])
                self.assertEqual(a[field], art.game(row[k]))
            self.assertEqual(row["speed"], a["FX_vitesse_de_depart"])
            self.assertEqual(row["error_m"], 35)
        self.assertEqual(cruise_ranges.repair(self.packed), self.packed)
        def key(i):
            return guid(self.db, i)

        original = "Profile{" + key(155279) + ",initial_speed,search_radius,limits,true,search_cosine,true}"
        aircraft = original.replace(key(155279), key(133466))
        updated = artillery_guidance.link_header(aircraft + original, self.meta, key)
        self.assertEqual(updated, aircraft + original.replace("true", "false"))
        with self.assertRaises(ValueError):
            artillery_guidance.link_header(aircraft, self.meta, key)

    def test_repeat_and_reject_drift(self):
        meta = deepcopy(self.meta)
        self.assertEqual(art.apply(self.packed, meta)[0], self.packed)
        self.assertEqual(meta, self.meta)
        next(c for c in meta["china"]["cards"] if c["serializer_id"] == 1044)["stocks"][0] += 1
        with self.assertRaises(AssertionError):
            art.apply(self.packed, meta)


if __name__ == "__main__":
    unittest.main()
