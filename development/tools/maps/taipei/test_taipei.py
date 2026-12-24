"""Offline regression checks. This test never starts a game or changes the work map."""

import copy
import json
from pathlib import Path
import tempfile
import unittest
import sys

from editor import OUT, divide, validate, write_edits
import shapely as geo


class RepackTests(unittest.TestCase):
    def test_repack_only_removes_known_duplicate(self):
        from deploy import check_order, isolate_repack

        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            mods, dist = work / "mods", work / "dist"
            raw = mods / "taipei_core"
            raw.mkdir(parents=True)
            dist.mkdir()
            order = mods / "load_order.txt"
            baseline = b"ztz85iia_model_probe\r\nunfinished_business\r\n"
            order.write_bytes(baseline)
            self.assertIsNone(isolate_repack(mods, dist, work))
            duplicate = baseline + b"taipei_core\r\n"
            order.write_bytes(duplicate)
            with self.assertRaises(RuntimeError):
                check_order(mods)
            manifest = b'{"name":"taipei_core","delivery":"append"}'
            (raw / "mod.json").write_bytes(manifest)
            (dist / "mod.json").write_bytes(b"{}")
            with self.assertRaises(RuntimeError):
                isolate_repack(mods, dist, work)
            self.assertEqual(order.read_bytes(), duplicate)
            (dist / "mod.json").write_bytes(manifest)
            order.write_bytes(duplicate + b"another_mod\r\n")
            with self.assertRaises(RuntimeError):
                isolate_repack(mods, dist, work)
            self.assertEqual(order.read_bytes(), duplicate + b"another_mod\r\n")
            order.write_bytes(duplicate)
            archived = isolate_repack(mods, dist, work)
            self.assertEqual((archived / order.name).read_bytes(), duplicate)
            self.assertEqual((archived / raw.name / "mod.json").read_bytes(), manifest)
            self.assertEqual(order.read_bytes(), baseline)
            self.assertFalse(raw.exists())
            check_order(mods)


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
    def test_profiles(self):
        from PIL import Image
        import cv2
        import numpy as np

        meta = json.loads((OUT / "Taipei/source.json").read_text())
        terrain = np.array(Image.open(OUT / "Taipei/HeightMap.png")).astype("f4")
        terrain *= 686 / 65535
        ends = np.array(meta["bridges"])
        axis = ends[:, 1] - ends[:, 0]
        axis /= np.linalg.norm(axis, axis=1)[:, None]
        cross = np.column_stack([-axis[:, 1], axis[:, 0]])

        def height(t, s):
            xy = ends + axis[:, None, :] * [[-t], [t]] + cross[:, None, :] * s
            uv = (xy + [meta["insetXMetres"], meta["insetYMetres"]]) * meta[
                "worldUnitsPerMeter"
            ] / 640 - 0.5
            return cv2.remap(terrain, uv.astype("f4"), None, cv2.INTER_LINEAR)

        self.assertEqual(len(ends), 44)
        self.assertLess(np.ptp(height(0, 0), axis=1).max(), 0.1)
        samples = np.stack(
            [height(t, s) for t in (-4, 0, 10, 25, 40, 50) for s in (-12, 0, 12)]
        )
        self.assertGreater(samples.min(), 35)
        self.assertLess(np.ptp(samples, axis=(0, 2)).max(), 0.9)
        slope = np.hypot(*np.gradient(terrain)) / (
            640 / meta["worldUnitsPerMeter"] * 0.51
        )
        self.assertLess(np.percentile(slope[750:1180, 1300:1900], 95), 0.025)
        self.assertLess(np.percentile(slope[abs(terrain - 35) < 2], 95), 0.32)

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

        routes = lines("Road")
        pavement = [
            line
            for width in ("360cm", "720cm")
            for line in lines("Bezier_Road_Asphalt_Gravel_Mixed_" + width)
        ]
        self.assertEqual(sorted(r.wkb for r in routes), sorted(r.wkb for r in pavement))
        self.assertEqual(len({r.normalize().wkb for r in routes}), len(routes))
        self.assertTrue(geo.is_simple(routes).all())
        self.assertFalse(geo.is_ring(routes).any())
        native_roads = geo.STRtree(routes)
        for predicate in ("crosses", "overlaps"):
            self.assertEqual(native_roads.query(routes, predicate=predicate).size, 0)
        self.assertEqual(
            native_roads.query(
                [
                    geo.Polygon(
                        np.array(world.exterior.coords) * report["worldUnitsPerMeter"]
                        + np.array([report["insetXMetres"], report["insetYMetres"]])
                        * report["worldUnitsPerMeter"]
                    )
                    for world in shapes
                ],
                predicate="intersects",
            ).size,
            0,
        )
        ends = geo.points([route.coords[k] for route in routes for k in (0, -1)])

        def nearby(metres):
            indexes = native_roads.query(
                ends,
                predicate="dwithin",
                distance=metres * report["worldUnitsPerMeter"],
            )[0]
            return np.bincount(indexes)

        self.assertFalse(((nearby(0.01) == 1) & (nearby(18) > 1)).any())
        for deck in lines("Multiline_BridgeAsphaltRoad"):
            for ramp in [deck, geo.reverse(deck)]:
                a, b = np.asarray(ramp.coords)
                d = (a - b) / ramp.length
                normal = np.array([-d[1], d[0]])
                entry = native_roads.query(
                    geo.Point(a), predicate="dwithin", distance=1
                )
                self.assertEqual(len(entry), 1)
                arm = routes[entry[0]]
                exit_point = max(arm.boundary.geoms, key=geo.Point(a).distance)
                # A bridge can belong to the main component yet have one
                # approach ending in an empty field.
                self.assertGreater(
                    len(
                        native_roads.query(exit_point, predicate="dwithin", distance=1)
                    ),
                    1,
                    exit_point.wkt,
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
        from visual import BUILDINGS, batches, city_buildings, symbols, records
        from PIL import Image
        import numpy as np
        import struct
        import zlib

        base = OUT / "combined"
        manifest = json.loads((base / "mod.json").read_text())
        world = next(
            k for k in manifest["packs"] if k.startswith("Maps/WarGame/PC/map_")
        )
        combined = OUT / "island-release/merged"
        if (combined / world).is_file():
            base = combined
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
        head, spans = batches(source.get(key))
        original = source.get(key)
        original_header = head
        head, actual_spans = batches(raw)
        self.assertEqual(actual_spans, spans)
        self.assertEqual(head[21], 3)
        self.assertEqual(original[original_header[10] :], raw[head[10] :])
        for group, (first, count) in enumerate(spans):
            for i in range(first, first + count):
                self.assertEqual(
                    struct.unpack_from("<HH", raw, head[31] + 12 * i),
                    (group, [2, 1, 0][group]),
                )
        material = Ndf(unpack_ndf(raw[head[19] : head[19] + head[20]])[0])
        shaders = material.read(0)[0]["Value"]
        self.assertEqual(len(shaders), 3)
        surface = material.read(shaders[2]["ref"])[0]
        soil = dict(surface["Textures"])
        self.assertTrue(soil["DetailSelector"][0].endswith("/TaipeiCore_Soil.png"))
        self.assertTrue(soil["OARTexture0"][0].endswith("/TaipeiCore_Land.png"))
        for i, name in enumerate(("Herbe_Details_2", "TerreSable_Details4"), 1):
            self.assertTrue(soil[f"DiffuseDetail{i}"][0].endswith(f"/{name}.png"))
            self.assertTrue(soil[f"NormalMapDetail{i}"][0].endswith(f"/{name}_NM.png"))
        del original
        slots = dict(material.read(1)[0]["Textures"])
        self.assertTrue(slots["OARTexture0"][0].endswith("/TaipeiCore_Road.png"))
        self.assertTrue(slots["NormalMap"][0].endswith("/Route_Bitume_Urbaine_NM.png"))
        self.assertTrue(slots["SeparateAlpha"][0].endswith("/Alpha_Route02.png"))
        del raw
        scenery = actual.get(r"output\save.boobspc")
        self.assertIn(b"foret_luxuriante_procedural\x00", scenery)
        self.assertIn(b"foret_bambous_procedural\x00", scenery)
        self.assertIn(b"foret_teck_procedural\x00", scenery)
        names = symbols(scenery)
        from collections import Counter

        houses = Counter()
        placements = {}
        original = source.get(r"output\save.boobspc")
        for offsets, words in records(scenery):
            for at, word in zip(offsets, words):
                if word & 8191 == 752 and names[word >> 13] in BUILDINGS:
                    houses[names[word >> 13]] += 1
                    placements[at] = names[word >> 13]
                    self.assertEqual(
                        original[at + 4 : at + 52], scenery[at + 4 : at + 52]
                    )
        self.assertEqual(sum(houses.values()), 3851)
        self.assertGreater(houses["bureau_01"] + houses["bureau_02"], 3851 / 2)
        self.assertEqual(
            list(placements.values()), city_buildings(original, placements)
        )
        self.assertEqual(houses, json.loads((OUT / "residences.json").read_text()))
        compressed = actual.get(r"output\heightfieldhighdef.tgv_pc")
        h = np.frombuffer(zlib.decompress(compressed[68:]), "<u2").reshape(2048, 3072)
        source_z = np.asarray(Image.open(OUT / "Taipei/HeightMap.png")).astype(float)
        # Engine height field uses 3.2768 game units per step and a 1000 unit bias.
        expected = (source_z * (686 * 215 / 65535) + 1000) / 3.2768
        self.assertLess(np.max(np.abs(h - expected)), 1.1)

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
        selector = textures.get(
            r"pc\texture\assets\2d\decors\asie\stickers\taipeicore_soil.tgv"
        )
        self.assertEqual(selector[28:37], b"DXT5_SRGB")
        self.assertEqual(struct.unpack_from("<4IH", selector, 8), (4096,) * 4 + (11,))
        land = textures.get(
            r"pc\texture\assets\2d\decors\asie\stickers\taipeicore_land.tgv"
        )
        self.assertEqual(land[28:37], b"DXT5_SRGB")
        self.assertEqual(struct.unpack_from("<4IH", land, 8), (2048,) * 4 + (10,))
        offset = struct.unpack_from("<I", land, 56 + 9 * 4)[0]
        overlay = Image.frombytes(
            "RGBA", (2048, 2048), zlib.decompress(land[offset + 8 :]), "bcn", 3
        )
        alpha = np.asarray(overlay)[:1365, :, 3]
        self.assertTrue(65 < alpha.mean() < 120 and alpha.max() < 150)
        original_alpha = np.asarray(Image.open(OUT / "land.png"))[:, :, 3]
        self.assertLess(np.abs(alpha.astype("i2") - original_alpha).mean(), 1)
        road = textures.get(
            r"pc\texture\assets\2d\decors\asie\stickers\taipeicore_road.tgv"
        )
        self.assertEqual(road[28:37], b"DXT5_SRGB")
        self.assertEqual(struct.unpack_from("<H", road, 24)[0], 9)
        off = struct.unpack_from("<I", road, 56 + 8 * 4)[0]
        rgb = np.array(
            Image.frombytes(
                "RGBA", (1024, 1024), zlib.decompress(road[off + 8 :]), "bcn", 3
            )
        )
        self.assertTrue(37 < rgb[:, :, :3].mean() < 64)
        centre = rgb[511:513, :, :3].mean(axis=(0, 2))
        self.assertTrue(0.22 < (centre > 78).mean() < 0.41)
        self.assertLess(centre[:16].mean(), 63)
        self.assertEqual(rgb[:, :, 3].min(), 255)
        mini = decode(
            textures.get(
                next(
                    k
                    for k in textures.entries
                    if k.endswith(r"\minimap.tgv") and Path(world).stem in k
                )
            ),
            0,
        )
        self.assertLess(np.ptp(mini[[0, -1]].astype(float), axis=1).max(), 10)


if __name__ == "__main__":
    unittest.main()
