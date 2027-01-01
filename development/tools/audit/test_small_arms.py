"""Local RD0566 audit regression. Requires the verified package and retail archives."""
from collections import Counter
from statistics import median
import unittest

from small_arms import scan, timing


class SmallArms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = scan("RD0566")
        cls.rows = cls.audit["rows"]
        cls.modern = [r for r in cls.rows if r["source"] == "现代"]
        cls.primary = [r for r in cls.modern if r["kind"] == "主枪"]

    def test_coverage(self):
        self.assertEqual(Counter(r["source"] for r in self.rows if r["kind"] == "主枪"),
                         {"原版": 372, "现代": 70, "副卡": 23})
        self.assertEqual(Counter(r["side"] for r in self.primary), {"中国": 22, "美国": 29, "台军": 19})
        self.assertEqual(len(self.audit["direct"]), 174)
        self.assertEqual({r["unit"] for r in self.primary if r["helo"]}, {141344})
        self.assertEqual(Counter(r["squad_helo"] for r in self.primary),
                         {0: 30, 455: 1, 525: 30, 875: 5, 2800: 4})
        mobile = {r["unit"] for r in self.modern if r["move"] and r["helo"] and r["damage"] and r["salvos"]}
        self.assertEqual(len(mobile), 17)
        self.assertEqual(len(self.audit["vehicles"]), 127)
        self.assertTrue(all(v["helo"] > 0 for v in self.audit["vehicles"]))

    def test_regular_fire_and_aim(self):
        elite = [r for r in self.primary if r["training"] == "精英"]
        stock = [r for r in self.rows if r["source"] == "原版" and r["kind"] == "主枪" and r["training"] == "精英"]
        self.assertEqual(Counter(r["aim"] for r in elite), {1: 8})
        self.assertEqual(Counter(r["aim"] for r in stock), {.2: 55, .6: 1})
        self.assertEqual((median(r["hits"] for r in elite), median(r["hits"] for r in stock)), (22.04, 21.33))
        self.assertEqual({r["unit"]: (r["events"], r["hit"], r["hits"]) for r in elite + stock
                          if r["unit"] in {135898, 18882, 20111, 19698}},
                         {135898: (53.33, 47, 25.07), 18882: (53.33, 45, 24),
                          20111: (35.56, 60, 21.33), 19698: (53.33, 60, 32)})

    def test_primary_modes_and_shared_stock(self):
        self.assertEqual(Counter(r["mode"] for r in self.primary),
                         {"双档同范围": 21, "单档缺近距": 48, "分档边界不齐": 1})
        engineer, = [r for r in self.primary if r["unit"] == 138524]
        self.assertEqual((engineer["slot"], engineer["weapon"]), (2, "QBZ-191"))
        modes = [r for r in self.modern if r["unit"] == 135898 and r["slot"] == 1]
        self.assertEqual({r["ammo"] for r in modes}, {141622, 141625})
        self.assertEqual({(r["stock"], r["rounds"]) for r in modes}, {(0, 1600)})
        self.assertEqual({r["parent"] for r in self.rows if r["unit"] == 173048}, {135898})
        self.assertEqual({r["hit"] for r in self.rows if r["unit"] == 18882 and r["slot"] == 1},
                         {45, 80})

    def test_belt_display_and_coverage(self):
        modern = [r for r in self.modern if r["kind"] == "轻中机枪"]
        retail = [r for r in self.rows if r["source"] == "原版" and r["kind"] == "轻中机枪"]
        self.assertEqual(Counter(r["shots"] for r in modern), {8: 6, 10: 14, 12: 10})
        self.assertEqual(Counter((r["helo"], r["suppression_radius"]) for r in modern), {(525, 7): 30})
        self.assertEqual(Counter((r["helo"], r["suppression_radius"]) for r in retail), {(595, 35): 194})
        self.assertEqual({r["ammo"] for r in modern if not r["fpv"]}, {141450, 141542, 141618, 141632})
        self.assertEqual({(r["rpm"], r["events"]) for r in modern if r["shots"] == 12},
                         {(93.75, 56.25), (187.5, 56.25)})
        for weapon in ("MG3", "l.MG3", "Minimi", "Stoner 63"):
            self.assertEqual({(r["shots"], r["rpm"], r["events"]) for r in retail if r["weapon"] == weapon},
                             {(20, 594.06, 59.41)})
        self.assertEqual(timing(1, 3, 4, 1, .4)["period"], 4)
        self.assertIsNone(timing(0, 0, 0, 0, 0)["events"])


if __name__ == "__main__":
    unittest.main()
