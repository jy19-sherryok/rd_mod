"""Manual landing rights are separate from purchases and original home tags."""
import json
import unittest
from collections import Counter
from pathlib import Path

from carrier_assignment import permission


class CarrierAssignmentTests(unittest.TestCase):
    def test_variants(self):
        def role(*units, nation="CHI", home="home", kind="air", suffix=""):
            group = dict(nation=nation, carrier=home,
                         units=[dict(unit=u, count=1) for u in units])
            return permission(group, suffix, kind)

        self.assertEqual(role("EW18% J-15D ASHM", "J-15T LGB", "J-15 CAP"), "Fifteen")
        self.assertEqual(role("J-35 ASHM", "J-35 LGB"), "Catapult")
        self.assertEqual(role("AEW20% KJ-600"), "Catapult")
        self.assertEqual(role("GJ-11 ATGM", "GJ-2 AT LINK"), "Drone")
        self.assertEqual(role("J-50 CAP"), "Fifty")
        self.assertEqual(role("J-35A CAP"), "None")
        self.assertEqual(role("J-35 CAP", home=None), "None")
        self.assertEqual(role("J-35 CAP", nation="US"), "None")
        self.assertEqual(role("J-15 CAP", suffix="_Air"), "None")
        self.assertEqual(role("J-15 CAP", "GJ-2 AT"), "None")
        self.assertEqual(role("Z-18F", kind="helicopter"), "None")

    def test_local_wings(self):
        path = Path(__file__).resolve().parents[1] / "projects/unfinished-business.json"
        if not path.exists():
            self.skipTest("No local campaign project")
        groups = json.loads(path.read_bytes())["groups"]
        active = Counter()
        for g in groups:
            k = permission(g, "", g["category"])
            if k != "None":
                active[k] += 1
                self.assertEqual(g["nation"], "CHI")
                self.assertTrue(g.get("strategicHull") or g.get("carrier"))
        self.assertEqual(active, Counter(Fifteen=8, Catapult=5, Drone=4, Fifty=1,
                                         Liaoning=1, Shandong=1, Fujian=1, Type004=1,
                                         Type075=1, Type076=1))


if __name__ == "__main__":
    unittest.main()
