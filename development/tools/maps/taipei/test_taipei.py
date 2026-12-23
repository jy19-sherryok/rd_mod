"""Offline regression checks. This test never starts a game or changes the work map."""

import copy
import json
from pathlib import Path
import tempfile
import unittest
import sys

from editor import OUT, divide, validate, write_edits
import shapely as geo


class EditTests(unittest.TestCase):
    def setUp(self):
        self.level = dict(
            id="fixture",
            crs="local",
            axes="metres",
            origin=[0, 0],
            grid=[3, 3],
            width=500,
            height=500,
            roads=[],
            blocks=[{"id": "b1"}],
        )
        self.square = [[50, 50], [300, 50], [300, 300], [50, 300]]
        self.doc = dict(
            schema="rd.map-edits/1",
            baseId="fixture",
            frame={
                k: self.level[k]
                for k in ("crs", "origin", "axes", "grid", "width", "height")
            },
            strokes=[
                dict(mode="smooth", radius=130, amount=50, target=40, points=[[1, 2]])
            ],
            roads=dict(
                remove=[],
                upsert=[
                    dict(id="user-1", kind="custom", width=25, points=[[3, 4], [4, 7]])
                ],
            ),
            blocks=dict(remove=[], upsert=[dict(id="b1", points=self.square)]),
        )

    def test_cut_twice_json(self):
        first = divide(
            self.level,
            dict(cells=[self.square], line=[[125, 150], [125, 190]], index=0),
        )["cells"]
        second = divide(
            self.level, dict(cells=first, line=[[100, 170], [400, 170]], index=1)
        )["cells"]
        self.assertEqual(first[0], second[0])
        self.assertEqual(len(second), 3)
        self.doc["blocks"]["upsert"][0]["cells"] = second
        with tempfile.TemporaryDirectory() as tmp:
            result = write_edits(self.level, self.doc, Path(tmp))
            file = Path(tmp) / Path(result["path"]).name
            self.assertEqual(json.loads(file.read_text(encoding="utf8")), self.doc)

    def test_invalid(self):
        for line in [[[0, 0], [0, 300]], [[100, 120], [100, 120]]]:
            with self.assertRaises(ValueError):
                divide(self.level, dict(cells=[self.square], index=0, line=line))
        for key, value in [("baseId", "wrong"), ("strokes", [{}]), ("frame", {})]:
            with self.assertRaises((ValueError, KeyError)):
                validate(self.level, {**self.doc, key: value})
        for points in [
            [[50, 50], [250, 250], [50, 250], [250, 50]],
            [[50, 50], [50, 60], [501, 1]],
        ]:
            bad = copy.deepcopy(self.doc)
            bad["blocks"]["upsert"][0]["points"] = points
            with self.assertRaises(ValueError):
                validate(self.level, bad)
        self.doc["blocks"]["upsert"][0]["cells"] = [self.square, self.square]
        with self.assertRaises(ValueError):
            validate(self.level, self.doc)


@unittest.skipUnless((OUT / "map.json").exists(), "local draft required")
class SourceTests(unittest.TestCase):
    def test_source(self):
        from PIL import Image
        import numpy as np

        sys.path[:0] = [
            str(Path(__file__).resolve().parents[1]),
            str(Path(__file__).resolve().parents[2] / "controller"),
        ]
        from scenario_io import Ndf

        lv = json.loads((OUT / "map.json").read_text(encoding="utf8"))
        native = OUT / "Taipei"
        report = json.loads((native / "source.json").read_text())
        a = np.asarray(Image.open(native / "HeightMap.png"))
        self.assertEqual(a.dtype, np.uint16)
        self.assertEqual(a.shape[::-1], tuple(report["heightmap"]))
        self.assertEqual(a.min(), 0)
        terrain = np.fromfile(OUT / "terrain.f32", dtype="<f4").reshape(
            lv["grid"][::-1]
        )
        self.assertTrue(np.isfinite(terrain).all())
        self.assertTrue(500 < terrain.max() < 1000)
        self.assertEqual(len(lv["roads"]), report["inventory"]["Road"])
        self.assertEqual(len(lv["blocks"]), report["districts"])
        self.assertEqual(
            2 * len(lv["blocks"]),
            sum(n for k, n in report["inventory"].items() if k.startswith("Dio_")),
        )
        self.assertEqual(report["inventory"]["tag_Mid_District"], len(lv["blocks"]))
        self.assertEqual(len(lv["blocks"]), len({b["id"] for b in lv["blocks"]}))
        bounds = geo.box(0, 0, lv["width"], lv["height"])
        shapes = [geo.Polygon(b["points"]) for b in lv["blocks"]]
        self.assertTrue(geo.is_valid(shapes).all() and geo.covers(bounds, shapes).all())
        self.assertAlmostEqual(
            geo.union_all(shapes).area, geo.area(shapes).sum(), places=3
        )
        tree = geo.STRtree(shapes)
        for road in lv["roads"]:
            line = geo.LineString(road["points"])
            self.assertTrue(line.is_valid and bounds.covers(line))
            self.assertEqual(
                len(tree.query(line, predicate="dwithin", distance=road["width"] / 2)),
                0,
            )
        ndf = Ndf((native / "Items.sav").read_bytes())
        ids = ndf.read(0)[0]["Items"]
        self.assertEqual(len(ids), report["placed_objects"])
        for i, b in enumerate(lv["blocks"]):
            p = ndf.read(ids[i * 4]["ref"])[0]
            self.assertEqual(p["SurfaceSceneryDescriptor"], "Selection_Zone")
            coords = np.array(p["Positions"])[:, :2] / report["worldUnitsPerMeter"] - [
                0,
                report["insetYMetres"],
            ]
            np.testing.assert_allclose(coords, b["points"], rtol=0, atol=0.01)


if __name__ == "__main__":
    unittest.main()
