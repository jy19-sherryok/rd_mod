"""Offline checks on the three generated island drafts, including binary readback."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import kinmen as k
from editor import frame_keys, validate, write_edits
import networkx as nx
import numpy as np
from PIL import Image
import shapely as geo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scenario_io import Ndf  # noqa: E402


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


class Islands(unittest.TestCase):
    def setUp(self):
        self.frames = [k.Frame(name) for name in ("kinmen", "penghu", "penghu-core")]

    def test_extent(self):
        for f, minimum, n, scale in zip(
            self.frames, [1000, 2500, 200], [0, 90, 0], [1.8, 3.6, 1.7]
        ):
            with self.subTest(map=f.area):
                m = read(f.out / "map.json")
                self.assertEqual(m["north"], n)
                matrix = np.reshape(m["toUTM"], (2, 3))[:, :2]
                np.testing.assert_allclose(matrix.T @ matrix, np.eye(2) * scale**2)
                self.assertEqual(m["realMetresPerMapMetre"], scale)
                water = np.fromfile(f.out / "water.u8", "u1").reshape(
                    k.base.NY, k.base.NX
                )
                sea = m["offshore"]
                self.assertEqual(sea["clearance"], 1000)
                self.assertGreaterEqual(min(sea["marginMetres"]), minimum)
                self.assertGreater(sea["areaKm2"], 230)
                self.assertEqual(
                    sea,
                    json.loads(
                        json.dumps(
                            k.offshore(
                                water.astype(bool),
                                [geo.LineString(b) for b in m["bridges"]],
                            )
                        )
                    ),
                )
                # Retain the main islands, including both extremes of the full Penghu view.
                places = {
                    "kinmen": ["Lieyu", "Jincheng", "Jinhu"],
                    "penghu": ["Qimei", "Wang'an", "Jibei", "Magong", "Xiyu", "Baisha"],
                    "penghu-core": ["Magong", "Xiyu", "Baisha"],
                }
                labels = {
                    name: (int(x / 10), int(y / 10)) for name, x, y in m["labels"]
                }
                for place in places[f.area]:
                    x, y = labels[place]
                    self.assertIn(0, water[y - 20 : y + 21, x - 20 : x + 21], place)
                height = np.asarray(Image.open(f.native / "HeightMap.png"))
                self.assertEqual(height.dtype, np.uint16)
                self.assertEqual(height.shape, (2048, 3072))
                marks = read(f.native / "water.json")
                self.assertTrue(marks)
                for x, y in marks:
                    self.assertEqual(height[y // 640, x // 640], 0)

    def test_paths(self):
        for f in self.frames:
            with self.subTest(map=f.area):
                m = read(f.out / "map.json")
                report = read(f.native / "source.json")
                items = Ndf((f.native / "Items.sav").read_bytes())
                rows = items.read(0)[0]["Items"]
                self.assertEqual(len(rows), report["placed_objects"])
                lines = {}
                for row in rows:
                    if items.cls(row["ref"]) == "TSaveDescriptorItemPath":
                        obj = items.read(row["ref"])[0]
                        kind = obj.get("SegmentSceneryDescriptors", [None])[0]
                        lines.setdefault(kind, []).append(
                            geo.LineString([p[:2] for p in obj["Positions"]])
                        )
                roads = lines["Road"]
                decks = lines["Multiline_BridgeAsphaltRoad"]
                paved = [
                    r
                    for name, paths in lines.items()
                    if name and name.startswith("Bezier_Road_")
                    for r in paths
                ]
                self.assertCountEqual(roads, paved)
                self.assertEqual(len(roads), len(m["roads"]))
                self.assertEqual(len(decks), 1 if f.region == "kinmen" else 3)
                self.assertTrue(geo.is_simple(roads + decks).all())
                network = geo.STRtree(roads + decks)
                for relation in ("crosses", "overlaps"):
                    self.assertFalse(
                        network.query(roads + decks, predicate=relation).size
                    )
                graph = nx.Graph()
                for r in roads:
                    graph.add_edge(r.coords[0], r.coords[-1])
                for d in decks:
                    a, b = d.coords[0], d.coords[-1]
                    self.assertEqual((graph.degree(a), graph.degree(b)), (1, 1))
                    self.assertFalse(nx.has_path(graph, a, b))
                    graph.add_edge(a, b)
                main = max(nx.connected_components(graph), key=len)
                self.assertTrue(all(d.coords[0] in main for d in decks))
                water = np.fromfile(f.out / "water.u8", "u1").reshape(
                    k.base.NY, k.base.NX
                )
                streets = [geo.LineString(r["points"]) for r in m["roads"]]
                x, y = np.int32(geo.get_coordinates(geo.segmentize(streets, 4)) / 10).T
                self.assertFalse(water[y, x].any())
                houses = [geo.Polygon(b["points"]) for b in m["blocks"]]
                self.assertFalse(
                    geo.STRtree(houses).query(streets, predicate="intersects").size
                )
                self.assertAlmostEqual(
                    geo.union_all(houses).area, geo.area(houses).sum(), places=3
                )
                self.assertEqual(
                    sum(len(b["cells"]) for b in m["blocks"]), report["districts"]
                )

    def test_edits(self):
        levels = [read(f.out / "map.json") for f in self.frames]
        for i, m in enumerate(levels):
            with self.subTest(map=m["name"]), TemporaryDirectory() as temp:
                doc = dict(
                    schema="rd.map-edits/1",
                    baseId=m["id"],
                    frame={key: m[key] for key in frame_keys(m)},
                    strokes=[],
                    roads=dict(remove=[], upsert=m["roads"]),
                    blocks=dict(remove=[], upsert=m["blocks"]),
                )
                name = Path(write_edits(m, doc, Path(temp))["path"]).name
                self.assertEqual(read(Path(temp) / name), doc)
                with self.assertRaises(ValueError):
                    validate(levels[i - 1], doc)
                doc["frame"]["north"] += 90
                with self.assertRaises(ValueError):
                    validate(m, doc)


if __name__ == "__main__":
    unittest.main()
