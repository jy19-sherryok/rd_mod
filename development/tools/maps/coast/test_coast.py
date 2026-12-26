"""Read-only checks on native height fields, paths and coastal deployments."""

import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "taipei"))
from bake import WORK
from scenario_io import Ndf
import cv2
import numpy as np
from PIL import Image
import shapely as geo

AREAS = "tamsui keelung tainan kaohsiung okinawa".split()
ROOT = WORK / "build"
EXTENT = np.array([24300, 17600])
PAD = np.array([250, 180])


def load(p):
    return json.loads(p.read_bytes())


@unittest.skipUnless(
    all((ROOT / k / "deployment.json").exists() for k in AREAS),
    "requires local map sources",
)
class Coast(unittest.TestCase):
    def test_opening_clearance(self):
        for area in AREAS:
            with self.subTest(area=area):
                p = ROOT / area
                scene = Ndf((p / area.title() / "Items.sav").read_bytes())
                blocks = [
                    geo.Polygon(b["points"]) for b in load(p / "map.json")["blocks"]
                ]
                roads = []
                for link in scene.read(0)[0]["Items"]:
                    item = scene.read(link["ref"])[0]
                    if "Positions" not in item:
                        continue
                    xy = (
                        np.asarray(item["Positions"])[:, :2]
                        / [2621440 / 24300, 1966080 / 17600]
                        - PAD
                    )
                    if item.get("SurfaceSceneryDescriptor") in (
                        "Multifiller_Forest",
                        "Filler_Asphalt_Grey",
                    ):
                        blocks.append(geo.Polygon(xy))
                    if item.get("SegmentSceneryDescriptors", [""])[0].startswith(
                        ("Bezier_Road_", "Multiline_BridgeAsphaltRoad")
                    ):
                        roads.append(geo.LineString(xy))
                pads = np.array(load(p / "deployment.json")["pads"]).reshape(6, 2, 2)
                for obstacles, limits in [(blocks, [130, 25]), (roads, [70, 10])]:
                    tree = geo.STRtree(obstacles)
                    for i, limit in enumerate(limits):
                        pts = geo.points(pads[:, i])
                        distances = geo.distance(
                            pts, tree.geometries[tree.nearest(pts)]
                        )
                        self.assertGreater(distances.min() * 35200 / 24300, limit)

    def test_world(self):
        for area in AREAS:
            with self.subTest(area=area):
                folder = ROOT / area
                native = folder / area.title()
                src = load(native / "source.json")
                self.assertEqual(src["cases"], [4, 3])
                self.assertEqual(len(src["bridges"]), int(area == "tamsui"))
                z = np.asarray(Image.open(native / "HeightMap.png"))
                self.assertEqual(z.shape, (3072, 4096))
                # Sample native height at the centres of the playable design cells.
                x, y = (np.arange(2380), np.arange(1724))
                wx, wy = [
                    ((v * 10 + 5 + p) * count / w).astype(int)
                    for v, p, w, count in zip([x, y], PAD, EXTENT, z.shape[::-1])
                ]
                sea = np.uint8(z[np.ix_(wy, wx)] < 35 * 65535 / 686)
                clear = cv2.distanceTransform(sea, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
                _, idx = cv2.connectedComponents(np.uint8(clear >= 100), connectivity=4)
                self.assertTrue(idx[0, 0])
                fraction = (idx == idx[0, 0]).mean()
                self.assertLess(abs(fraction - 0.30), 0.012)
                self.assertGreater(sea[:300, :500].mean(), 0.96)
                self.assertLess(sea[-300:, -500:].mean(), 0.08)
                print(
                    area,
                    "open water",
                    round(100 * fraction, 2),
                    "water",
                    round(100 * sea.mean(), 2),
                )
                self.check_plan(load(folder / "deployment.json"), sea, clear)

    def check_plan(self, plan, wet, clear):
        boxes = [geo.box(*b) for _, b, _ in plan["homes"] + plan["zones"]]
        self.assertEqual([p[2] for p in plan["zones"]], [1, 2, 1])
        for i, b in enumerate(boxes):
            self.assertTrue(geo.box(20, 0, 23780, 17240).contains(b))
            self.assertTrue(all(b.disjoint(other) for other in boxes[:i]))
            self.assertFalse(wet[int(b.centroid.y / 10), int(b.centroid.x / 10)])
        for i in range(2):
            pads = np.array(plan["pads"][i]).reshape(6, 2)
            for x, y in [*pads, plan["anchors"][i]]:
                self.assertTrue(boxes[i].contains(geo.Point(x, y)))
                self.assertFalse(wet[int(y / 10), int(x / 10)])
            delta = (pads[:, None] - pads) * [35200, 26400] / EXTENT
            self.assertGreater(
                np.linalg.norm(delta, axis=2)[np.triu_indices(6, 1)].min(), 120
            )
            x, y, angle = plan["sea"][i]
            self.assertTrue(boxes[i].contains(geo.Point(x, y)))
            back = np.array([np.cos(angle), np.sin(angle)]) * EXTENT / [35200, 26400]
            sample = np.array([x, y]) - np.linspace(0, 3520, 705)[:, None] * back
            self.assertTrue((sample >= 0).all() and (sample < EXTENT - 2 * PAD).all())
            u, v = (sample / 10).astype(int).T
            self.assertGreater(clear[v, u].min(), 45)


if __name__ == "__main__":
    unittest.main()
