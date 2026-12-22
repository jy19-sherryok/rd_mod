"""Geometry and project format checks for the uncompressed eastern extension."""

import copy
import json
import unittest

from eastern import CITIES, WIDTH, WORLD, coastlines, envelope, world
from project import check, cut, legacy_template, lookup, merge, sh, shape, islands_template as template


class EasternTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(json.dumps(template()))
        cls.zones = lookup(cls.doc, "zones")
        cls.polys = {k: shape(z["geometry"]) for k, z in cls.zones.items()}
        cls.old = legacy_template()

    def test_dimensions(self):
        self.assertEqual(len(check(self.doc)["zones"]), 53)
        self.assertEqual(sum(z["terrain"] == "land" for z in self.zones.values()), 38)
        self.assertAlmostEqual(WIDTH / WORLD, 11.82 / 8.3)
        self.assertAlmostEqual(world(sh.Point(124.35, 28.55)).x, WORLD)
        self.assertAlmostEqual(self.polys["z20"].bounds[2], WIDTH)
        self.assertGreater(self.polys["z52"].bounds[0], WORLD)
        for key in ("z01", "z19", "z27", "z15"):
            self.assertTrue(self.polys[key].equals(shape(lookup(self.old, "zones")[key]["geometry"])))
        with self.assertRaises(ValueError):
            check(dict(self.doc, worldWidth=WORLD))
        with self.assertRaises(ValueError):
            check(dict(self.doc, islandWater=sh.geometry.mapping(sh.box(-10, -10, 10, 10))))

    def test_wide_project_resized_once(self):
        doc = copy.deepcopy(self.doc)
        doc["world"] //= 4
        doc["worldWidth"] /= 4
        def shrink(data):
            return [shrink(x) for x in data] if isinstance(data, list) else data / 4

        for z in doc["zones"]:
            z["geometry"]["coordinates"] = shrink(z["geometry"]["coordinates"])
            z["center"] = shrink(z["center"])
        for row in doc["sites"] + doc["links"]:
            row["xy"] = shrink(row["xy"])
        water = doc["islandWater"]
        water["coordinates"] = shrink(water["coordinates"])
        self.assertEqual(json.loads(json.dumps(check(check(doc)))), self.doc)

    def test_taiwan_cities(self):
        old = lookup(self.old, "zones")
        for county, city, name in (("z04", "z05", "新竹"), ("z10", "z26", "嘉义")):
            self.assertNotIn(city, self.zones)
            self.assertEqual(self.zones[county]["name"], name)
            union = shape(old[county]["geometry"]) | shape(old[city]["geometry"])
            self.assertTrue(self.polys[county].equals(union))
        for key in ("z17", "z25"):
            self.assertTrue(self.polys[key].equals(shape(old[key]["geometry"])))
        roads = [set((r["a"], r["b"])) for r in self.doc["links"]]
        self.assertEqual(roads.count({"z04", "z06"}), 1)
        self.assertIn({"z17", "z25"}, roads)
        self.assertEqual(len(roads), 51)

    def test_municipalities(self):
        cities = set(CITIES.values())
        self.assertEqual(
            {self.zones[k]["name"] for k in cities},
            set("福州 厦门 莆田 三明 泉州 漳州 南平 龙岩 宁德".split()),
        )
        province = shape(lookup(self.old, "zones")["z02"]["geometry"])
        combined = sh.union_all([self.polys[k] for k in cities])
        xiamen = world(coastlines()[0]["z44"])
        self.assertLess(combined.symmetric_difference(province | xiamen).area, 1)
        self.assertTrue(self.polys["z44"].covers(xiamen))
        self.assertTrue(self.polys["z21"].disjoint(combined))
        self.assertEqual(lookup(self.doc, "sites")["s1"]["zone"], "z43")
        self.assertEqual(self.doc["groups"], self.old["groups"])
        self.assertEqual(self.doc["sites"][0]["xy"], self.old["sites"][0]["xy"])
        pairs = [frozenset([r["a"], r["b"]]) for r in self.doc["links"]]
        self.assertEqual(len(set(pairs)), len(pairs))
        self.assertEqual(sum(pair <= cities for pair in pairs), 15)
        self.assertEqual(sum(bool(pair & cities) for pair in pairs), 22)

    def test_islands(self):
        water = shape(self.doc["islandWater"])
        physical, rings = coastlines()
        for k in ("z21", "z22", "z53", "z23", "z51", "z52", "z54", "z55"):
            with self.subTest(key=k):
                region = self.polys[k]
                self.assertEqual(region.geom_type, "Polygon")
                real = world(physical[k])
                self.assertEqual(len(sh.get_parts(real)), 2 if k == "z51" else 1)
                self.assertTrue(real.contains(sh.Point(self.zones[k]["center"])))
                self.assertLess((region - water).symmetric_difference(real).area, 1)
        self.assertTrue(self.polys["z51"].contains(world(sh.Point(124, 24.4))))
        self.assertTrue(water.contains(world(sh.Point(124, 24.4))))
        self.assertTrue(self.polys["z22"].disjoint(self.polys["z53"]))
        self.assertTrue(self.polys["z41"].contains(world(sh.Point(121.9, 20.59))))
        self.assertTrue(self.polys["z51"].disjoint(self.polys["z52"]))
        for ring in rings:
            x, y = ring[0]
            self.assertFalse(122.3 < x < 127.87 and 24 < y < 27)

    def test_taitung_islands(self):
        coasts, _ = coastlines()
        old = shape(lookup(self.old, "zones")["z14"]["geometry"])
        self.assertTrue(self.polys["z14"].equals(max(sh.get_parts(old), key=lambda p: p.area)))
        for key, name, sea in [("z54", "绿岛", "z42"), ("z55", "兰屿", "z41")]:
            zone = self.polys[key]
            self.assertEqual(self.zones[key]["name"], name)
            self.assertTrue(zone.equals(world(envelope(coasts[key]))))
            self.assertTrue(zone.disjoint(self.polys["z14"]))
            self.assertTrue(self.polys[sea].boundary.covers(zone.boundary))
            self.assertFalse(any(key in (r["a"], r["b"]) for r in self.doc["links"]))

    def test_wide_edit(self):
        d = copy.deepcopy(self.doc)
        x, y = self.zones["z52"]["center"]
        new = cut(d, "z52", [[x, y], [x, y + 1000]])
        check(d)
        merge(d, "z52", new)
        check(d)
        self.assertEqual(d["islandWater"], self.doc["islandWater"])
        self.assertLess((shape(lookup(d, "zones")["z52"]["geometry"]) ^ self.polys["z52"]).area, 1)


if __name__ == "__main__":
    unittest.main()
