"""Read-only checks on the two exported maps. No game or Toolkit launch."""

from collections import Counter
from itertools import combinations
from math import dist
import unittest
from unittest.mock import patch

import numpy as np
import shapely as geo

import release as r
import visual


@unittest.skipUnless((r.BUNDLE / "mod.json").exists(), "local combined maps required")
class Exports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.maps = r.load(r.STAGE / "maps.json")

    def test_kinmen_bridge_ground_only(self):
        key = r.kinmen_floor_key(self.maps)
        raw = r.Edat(r.imported() / "NDF_Win.dat").get(key)
        cooked = r.Edat(r.BUNDLE / r.d.REVISION / "NDF_Win.dat").get(key)
        self.assertEqual(r.bridge_floor(raw), cooked)
        self.assertEqual(r.bridge_floor(cooked), cooked)
        old, new = r.table(raw), r.table(cooked)
        self.assertEqual(len(new.objects), len(old.objects) + 1)
        changed = [i for i, obj in enumerate(old.objects) if new.objects[i] != obj]
        self.assertEqual(len(changed), 1)
        multi = changed[0]
        self.assertEqual(new.cls(multi), "TMultiLayeredWorldFloor")
        before, after = old.read(multi)[0], new.read(multi)[0]
        union = after["LayerGround"]["ref"]
        self.assertEqual(union, len(old.objects))
        self.assertEqual(new.cls(union), "TWorldFloorUnion")
        self.assertEqual({**after, "LayerGround": before["LayerGround"]}, before)
        self.assertEqual(
            new.read(union)[0]["WorldFloors"],
            [before["LayerGround"], before["LayerObject"]],
        )
        for section in ("TOPO", "IMPR", "EXPR"):
            a, size = old.sections[section]
            b, length = new.sections[section]
            self.assertEqual(old.data[a : a + size], new.data[b : b + length])

        # Reject a ground union containing water even if all mesh loaders exist.
        broken = bytearray(new.data)
        start, end = new.read(union)[1]["WorldFloors"]
        a, b = new.read(multi)[1]["LayerWater"]
        self.assertEqual(end - start, 8 + 2 * (b - a))
        broken[end - (b - a) : end] = new.data[a:b]
        with self.assertRaisesRegex(ValueError, "ground union"):
            r.bridge_floor(r.d.compressed_table(broken))

    def test_world_directory_and_navigation(self):
        for area, row in self.maps.items():
            with self.subTest(area=area):
                name = row["stem"] + ".dat"
                source = r.Edat(r.DIST / r.WORLD / name)
                actual = r.Edat(r.BUNDLE / r.WORLD / name)
                r.check_world(source, actual)
                # A flattened directory can round-trip every entry and still turn
                # the terrain solid blue. Guard the directory itself as well.
                with patch.object(actual, "index_size", actual.index_size - 1):
                    with self.assertRaisesRegex(AssertionError, "directory"):
                        r.check_world(source, actual)

                def paths(ed):
                    return {
                        c.index: c.payload
                        for c in r.chunks(ed.get(r.NAV))
                        if c.tag == b"PATH"
                    }

                before, after = paths(source), paths(actual)
                self.assertEqual(before.keys(), after.keys())
                self.assertEqual([k for k in before if before[k] != after[k]], [0])
                for key in (
                    r"output\heightfieldhighdef.tgv_pc",
                    r"surfaces\zones.mesh",
                ):
                    self.assertEqual(source.get(key), actual.get(key))

    def test_buildings(self):
        for area, row in self.maps.items():
            with self.subTest(area=area):
                name = row["stem"] + ".dat"
                raw = r.Edat(r.DIST / r.WORLD / name).get(r.SCENERY)
                cooked = r.Edat(r.BUNDLE / r.WORLD / name).get(r.SCENERY)
                names = visual.symbols(cooked)
                placements = {}
                for addresses, words in visual.records(cooked):
                    for at, word in zip(addresses, words):
                        if word & 8191 == 752 and names[word >> 13] in visual.BUILDINGS:
                            self.assertEqual(
                                raw[at + 4 : at + 52], cooked[at + 4 : at + 52]
                            )
                            placements[at] = names[word >> 13]
                out = r.BUILD / area
                with patch.object(visual, "SOURCE", out / r.PROJECTS[area][2]):
                    self.assertEqual(
                        list(placements.values()),
                        visual.city_buildings(raw, placements),
                    )
                counts = Counter(placements.values())
                self.assertEqual(counts, r.load(out / "residences.json"))
                self.assertGreater(
                    counts["bureau_01"] + counts["bureau_02"], len(placements) / 2
                )

    def test_deployment_clearance(self):
        scenes = r.Edat(r.BUNDLE / r.d.REVISION / "DataMap.dat")
        for area, row in self.maps.items():
            with self.subTest(area=area):
                out = r.BUILD / area
                scene = scenes.get(row["scene"])
                world = r.Edat(r.BUNDLE / r.WORLD / (row["stem"] + ".dat"))
                self.assertEqual(scene, r.place_opening(area, scene, world))
                objects = r.Ndf((out / r.PROJECTS[area][2] / "Items.sav").read_bytes())
                buildings = [
                    geo.Polygon(b["points"]) for b in r.load(out / "map.json")["blocks"]
                ]
                roads = []
                for link in objects.read(0)[0]["Items"]:
                    item = objects.read(link["ref"])[0]
                    if "Positions" not in item:
                        continue
                    xy = np.asarray(item["Positions"])[:, :2] / (1310720 / 17600) - [
                        1300,
                        180,
                    ]
                    if item.get("SurfaceSceneryDescriptor") in (
                        "Multifiller_Forest",
                        "Filler_Asphalt_Grey",
                    ):
                        buildings.append(geo.Polygon(xy))
                    if item.get("SegmentSceneryDescriptors", [""])[0].startswith(
                        ("Bezier_Road_", "Multiline_BridgeAsphaltRoad")
                    ):
                        roads.append(geo.LineString(xy))
                trees = [geo.STRtree(buildings), geo.STRtree(roads)]
                wet = np.fromfile(out / "water.u8", "u1").reshape(1724, 2380)
                for team in r.PADS[area]:
                    for a, b in combinations(team, 2):
                        self.assertGreater(dist(a[:2], b[:2]), 180)
                    for x, y, u, v in team:
                        for pair, clearance in [
                            ((x, y), (130, 70)),
                            ((u, v), (25, 10)),
                        ]:
                            pt = geo.Point(pair)
                            for tree, limit in zip(trees, clearance):
                                self.assertGreater(
                                    pt.distance(tree.geometries[tree.nearest(pt)]),
                                    limit,
                                )
                            i, j = (int(n / 10) for n in pair)
                            self.assertFalse(wet[j - 7 : j + 8, i - 7 : i + 8].any())


if __name__ == "__main__":
    unittest.main()
