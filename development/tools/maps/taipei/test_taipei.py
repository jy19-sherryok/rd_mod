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
    def test_openings(self):
        from PIL import Image
        import numpy as np
        from core_scenario import WEST, EAST, ENTRIES, HOMES, ZONES, xy

        raster = np.array(Image.open(OUT / "Taipei" / "HeightMap.png")) * (
            686.0 / 65535
        )

        def heights(x1, y1, x2, y2):
            lft, top = (np.array(xy(x1, y1)) / 640).astype(int)
            right, bottom = (np.array(xy(x2, y2)) / 640).astype(int)
            return raster[top:bottom, lft:right]

        for i, (x, y) in enumerate([WEST, EAST]):
            self.assertTrue(
                geo.box(*HOMES[i][1]).contains(
                    geo.box(x - 235, y - 90, x + 235, y + 155)
                )
            )
            base = heights(x - 235, y - 90, x + 235, y + 155)
            self.assertGreater(base.min(), 35.5)
            self.assertLess(np.ptp(base), 10)
            start = ENTRIES[i][2]
            self.assertEqual(start[1], y)
            route = heights(min(start[0], x), y - 35, max(start[0], x), y + 35)
            self.assertGreater(route.min(), 35.5)
            self.assertLess(np.ptp(route), 20)
        self.assertEqual([k for k, _, p in ZONES if p > 0], ["Songshan"])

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
        markers = json.loads((native / "water.json").read_text())
        self.assertEqual(len(markers), report["inventory"]["WaterBody_Mark"])
        for x, y in markers:
            sx, sy = x // 640, y // 640
            self.assertEqual(a[sy - 2 : sy + 3, sx - 2 : sx + 3].max(), 0)
        terrain = np.fromfile(OUT / "terrain.f32", dtype="<f4").reshape(
            lv["grid"][::-1]
        )
        self.assertTrue(np.isfinite(terrain).all())
        self.assertTrue(500 < terrain.max() < 1000)
        from shapely.geometry import Polygon

        self.assertGreater(len(lv["bridges"]), 0)
        self.assertEqual(
            len(lv["bridges"]), report["inventory"]["Multiline_BridgeAsphaltRoad"]
        )
        self.assertEqual(len(lv["blocks"]), report["blocks"])
        cells = [Polygon(c) for b in lv["blocks"] for c in b["cells"]]
        self.assertEqual(len(cells), report["districts"])
        self.assertEqual(len(cells), report["inventory"]["tag_Mid_District"])
        for b in lv["blocks"]:
            pieces = [Polygon(c) for c in b["cells"]]
            self.assertTrue(all(c.is_valid for c in pieces))
            self.assertLess(
                Polygon(b["points"]).symmetric_difference(geo.union_all(pieces)).area,
                0.01,
            )
            self.assertAlmostEqual(
                sum(c.area for c in pieces), Polygon(b["points"]).area, places=4
            )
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
        zones = [
            ndf.read(row["ref"])[0]
            for row in ids
            if ndf.cls(row["ref"]) == "TSaveDescriptorItemPath"
        ]

        def lines(desc):
            return [
                geo.LineString([p[:2] for p in z["Positions"]])
                for z in zones
                if z.get("SegmentSceneryDescriptors", [None])[0] == desc
            ]

        native_roads = geo.STRtree(lines("Road"))
        for deck in lines("Multiline_BridgeAsphaltRoad"):
            for ramp in [deck, geo.reverse(deck)]:
                a, b = np.asarray(ramp.coords)
                d = (a - b) / ramp.length
                normal = np.array([-d[1], d[0]])
                self.assertTrue(
                    len(
                        native_roads.query(
                            geo.Point(a), predicate="dwithin", distance=1
                        )
                    )
                    > 0
                )
                for sign in [-1, 1]:
                    edge = a + sign * 1075 * normal
                    rail = geo.LineString([edge, edge + 2300 * d])
                    self.assertEqual(
                        len(
                            native_roads.query(rail, predicate="dwithin", distance=900)
                        ),
                        0,
                    )
        native_cells = [
            p for p in zones if p.get("SurfaceSceneryDescriptor") == "Selection_Zone"
        ]
        self.assertEqual(len(cells), len(native_cells))
        for c, p in zip(cells, native_cells):
            coords = np.array(p["Positions"])[:, :2] / report["worldUnitsPerMeter"] - [
                report["insetXMetres"],
                report["insetYMetres"],
            ]
            self.assertLess(c.hausdorff_distance(Polygon(coords)), 0.01)


@unittest.skipUnless((OUT / "combined/mod.json").exists(), "local cooked map required")
class CookedTests(unittest.TestCase):
    def test_visual_layers(self):
        from bake import IMPORT
        from scenario_io import Edat, Ndf
        from formats import unpack_ndf
        from PIL import Image
        import numpy as np
        import struct
        import zlib

        base = OUT / "combined"
        manifest = json.loads((base / "mod.json").read_text())
        world = next(
            k for k in manifest["packs"] if k.startswith("Maps/WarGame/PC/map_")
        )
        source = Edat(IMPORT.parents[1] / "mods/taipei_core/.dist" / world)
        actual = Edat(base / world)
        for k in [
            r"output\mapinfo.win",
            r"output\heightfieldhighdef.tgv_pc",
            r"surfaces\zones.mesh",
        ]:
            self.assertEqual(source.get(k), actual.get(k))
        key = r"output\staticstickers_v02.spkpc"
        raw = actual.get(key)
        head = struct.unpack_from("<55I", raw)
        self.assertEqual(
            struct.unpack_from("<6H", raw, head[28]), (0, 0, 447, 1, 448, 29)
        )
        material = Ndf(unpack_ndf(raw[head[19] : head[19] + head[20]])[0])
        slots = dict(material.read(1)[0]["Textures"])
        self.assertTrue(slots["OARTexture0"][0].endswith("/Route_Bitume_Urbaine.png"))
        self.assertTrue(slots["SeparateAlpha"][0].endswith("/Alpha_Route02.png"))
        del raw
        scenery = actual.get(r"output\save.boobspc")
        self.assertIn(b"foret_luxuriante_procedural\x00", scenery)
        self.assertIn(b"foret_bambous_procedural\x00", scenery)

        def decode(texture, level):
            count = struct.unpack_from("<H", texture, 24)[0]
            w, h = struct.unpack_from("<II", texture, 8)
            shift = count - 1 - level
            self.assertEqual(texture[28:37], b"DXT1_SRGB")
            a = struct.unpack_from("<I", texture, 56 + 4 * level)[0]
            b = struct.unpack_from("<I", texture, 56 + 4 * (count + level))[0]
            pixels = zlib.decompressobj().decompress(texture[a + 8 : a + b])
            return np.asarray(
                Image.frombytes("RGBA", (w >> shift, h >> shift), pixels, "bcn", 1)
            )[:, :, :3]

        saturations = []
        for mode in ("lowdef", "highdef"):
            table = actual.get("output\\" + mode + ".tmst_pc")
            chunk = actual.get("output\\" + mode + ".tmst_chunk_pc")
            nx, ny = struct.unpack_from("<II", table, 20)
            size, offset = struct.unpack_from("<II", table, 32)
            self.assertEqual(size, len(chunk))
            pages = []
            for i in range(1, nx * ny + 1):
                a, b = struct.unpack_from("<II", table, offset + i * 8)
                pages.append(decode(chunk[a + 16 : a + b], 6))
            rgb = np.stack(pages).astype("f4")
            saturation = (np.ptp(rgb, axis=-1) / np.maximum(rgb.max(axis=-1), 1)).mean()
            self.assertGreater(saturation, 0.35)
            saturations.append(saturation)
        self.assertLess(abs(saturations[0] - saturations[1]), 0.03)
        textures = Edat(base / "131547/ZZ_2.dat")
        mini = decode(
            textures.get(
                next(k for k in textures.entries if k.endswith(r"\minimap.tgv"))
            ),
            0,
        )
        self.assertLess(np.ptp(mini[[0, -1]].astype(float), axis=1).max(), 10)


if __name__ == "__main__":
    unittest.main()
