"""Offline checks against the locally built preview. Never writes to the game."""

import json
import math
import struct
import unittest
import zlib

import numpy as np
from PIL import Image

import business as ub
from regions import sh, WORLD
from opening import strategic_plan
from eastern import WIDTH, world
from scenario_io import Scenario, read_areas
from terrain import pixel, GRID


class CampaignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.zones, cls.paths, cls.sites = strategic_plan()

    def test_world_extent(self):
        self.assertEqual(WORLD, 1966080)
        self.assertLess(abs(WIDTH - GRID), 1)
        terrain = ub.Edat(ub.DIST / ub.MAP)
        arc = ub.Edat(ub.DIST / ub.TIER / "NDF_Win.dat")

        def read(name, oid):
            key = next(k for k in arc.entries if k.endswith(name + ".ndfbin"))
            return ub.editor(arc.get(key)).template.read(oid)[0]

        for i, level in enumerate(("highdef", "lowdef")):
            tms = terrain.get("output\\" + level + ".tms")
            info = read("mapterrain", 60 + i)
            self.assertEqual(info["NbCaseX"] * info["CaseSize"], GRID)
            self.assertEqual(struct.unpack_from("<2f", tms, 28), (info["CaseSize"],) * 2)
            self.assertEqual(struct.unpack_from("<2f", tms, 584), (GRID, GRID))
        self.assertEqual(read("mapconstante", 34)["MapSizeX"], GRID)
        self.assertEqual(read("mapconstante", 35)["VisibleAreaMax"], [GRID, WORLD, 0])
        self.assertEqual(read("hqloader", 14)["Position"], [GRID / 2, WORLD / 2, 0])
        self.assertEqual(
            struct.unpack_from("<2f", terrain.get(r"output\occlusioninfo_terrainonly.kdt"), 84),
            (GRID, GRID),
        )

    def test_build_manifest(self):
        state = json.loads((ub.WORK / "build.json").read_text())
        self.assertEqual(len(state), 11)
        for path, expected in state.items():
            self.assertEqual(ub.sha(ub.DIST / path), expected)

    def test_geography(self):
        with Image.open(ub.WORK / "regions.png") as im:
            for lon, lat, label in [
                (120.66, 28, 2),
                (116.68, 23.36, 2),
                (121, 24, 1),
                (123.82, 24.32, 1),
                (121.98, 20.45, 1),
                (119, 23.5, 0),
                (121.84, 20.76, 1),
                (121.9, 20.59, 0),
                (121.86, 20.31, 1),
                (125.33, 24.77, 1),
                (127.75, 26.29, 1),
                (124, 24.4, 0),
            ]:
                self.assertEqual(im.getpixel(pixel(lon, lat, im.height)), label)

    def test_counters(self):
        arc = ub.Edat(ub.DIST / ub.TIER / "NDF_Win.dat")
        key = next(k for k in arc.entries if k.endswith("ndfscriptingforalternative1.ndfbin"))
        db = ub.editor(arc.get(key)).template
        self.assertEqual(db.read(2)[0]["StartingAllegiance"], 1)
        start = db.read(92)[0]["StartingBattleGroupDescriptorList"]
        zones = []
        for side, groups in start:
            self.assertEqual(len(groups), 1)
            instance = db.read(groups[0]["ref"])[0]
            params = db.read(instance["InitialisationParameters"]["ref"])[0]
            zones.append((side, params["DepartureZone"]))
        self.assertEqual(zones, [(0, "Iyo"), (1, "Osaka")])

    def test_areas(self):
        arc = ub.Edat(ub.DIST / ub.TIER / "DataMap.dat")
        sc = Scenario(arc.get(next(k for k in arc.entries if k.endswith("leveldesign.scenario"))))
        zones = self.zones
        layout = json.loads((ub.WORK / "layout.json").read_text())
        self.assertEqual(list(zones), layout["sectors"])
        self.assertEqual(
            list(zones)[27:39],
            [f"Strait {row}{c}" for row in "ABC" for c in range(1, 5)],
        )
        self.assertLess(
            sh.box(0, 0, WIDTH, WORLD).symmetric_difference(sh.union_all(list(zones.values()))).area,
            1,
        )
        items = [sc.ndf.read(obj["ref"])[0] for obj in sc.ndf.read(0)[0]["GameDesignItemList"]]
        addons = [sc.ndf.read(obj["AddOn"]["ref"])[0] for obj in items]
        self.assertEqual(len(items), 53 + 54 + 4)
        areas = read_areas(sc.parts[0])[3]
        self.assertEqual([a["id"] for a in areas], list(range(54)))
        self.assertEqual(len({a["name"] for a in areas}), 54)
        for key in ("GUID", "SectorName", "Name", "MapGUID"):
            self.assertEqual(len({a[key] for a in addons[:53]}), 53)
        self.assertEqual(sum(a.get("IsMer", False) for a in addons[:53]), 15)
        for i, (title, poly) in enumerate(zones.items()):
            area = areas[i + 1]
            self.assertTrue(poly.contains(sh.Point(items[i]["Position"][:2])))
            self.assertTrue(np.allclose(items[i]["Position"], area["attachment"]))
            self.assertTrue(area["border_triangles"][1])
            self.assertLess(np.max(area["triangles"]), len(area["vertices"]))
            self.assertEqual(addons[i].get("IsMer", False), self.rows[title]["terrain"] == "sea")
            self.assertEqual(addons[i].get("PactOwningZone", False), self.rows[title]["side"] == "red")
            self.assertEqual(addons[i].get("OtanOwningZone", False), self.rows[title]["side"] == "blue")
        self.assertEqual(addons[1]["SectorName"], "Osaka")
        self.assertEqual(addons[14]["SectorName"], "Iyo")
        for i, (a, b, xy, angle) in enumerate(layout["paths"], 53):
            self.assertTrue(addons[i]["Deplacement_Terrestre"])
            self.assertTrue(np.allclose(items[i]["Position"][:2], xy))
            v = 12000 * np.array([-math.sin(angle), math.cos(angle)])
            for title in [a, b]:
                self.assertTrue(any(zones[title].contains(sh.Point(xy + s * v)) for s in [-1, 1]))
        for i, (kind, title, xy) in enumerate(layout["sites"], 107):
            self.assertTrue(zones[title].contains(sh.Point(xy)))
            self.assertIn(
                "PORT" if kind == "Port" else "AERO",
                addons[i]["Private_UnitDescriptor"],
            )
            self.assertEqual(addons[i].get("IsPacte", False), self.rows[title]["side"] == "red")

    def test_picking_mesh(self):
        arc = ub.Edat(ub.DIST / ub.TIER / "DataMap.dat")
        k = arc.get(next(k for k in arc.entries if "campagnedynamiquezone" in k))
        self.assertEqual(ub.u32(k, 32), len(k))
        self.assertEqual(k[ub.u32(k, 16) :][:4], b"TOC0")
        storage = k[246 : 246 + ub.u32(k, 242)]
        lo, hi = [np.frombuffer(k, "<f4", 3, i) for i in (64, 84)]
        vertices = []
        for i in range(ub.u32(k, 230)):
            p = ub.u32(storage, ub.u32(k, 176) + 4 * i)
            raw = zlib.decompressobj().decompress(storage[p + 8 : p + 4 + ub.u32(storage, p)])
            count, scale = struct.unpack_from("<II", raw)
            self.assertEqual(len(raw), 8 + 12 * count)
            delta = np.frombuffer(raw, "<u2", count * 3, 8).reshape(-1, 3)
            vertices.extend(lo + (np.cumsum(delta, axis=0) % (scale + 1)) / scale * (hi - lo))
        triangles = np.array(vertices).reshape(-1, 3, 3)
        self.assertTrue(
            (
                np.abs(
                    np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])[:, 2]
                )
                > 1
            ).all()
        )
        ids = np.rint(triangles[:, :, 2] / 1000).astype(int)
        self.assertTrue((ids == ids[:, :1]).all())
        self.assertEqual(set(ids[:, 0]), set(range(54)))
        self.assertEqual(len(np.unique(triangles, axis=0)), ub.u32(k, 104))
        for i, poly in enumerate(self.zones.values(), 1):
            shapes = sh.polygons(triangles[ids[:, 0] == i, :, :2])
            real = sh.union_all(shapes)
            self.assertTrue(real.covers(sh.point_on_surface(poly)))
            row = list(self.rows.values())[i - 1]
            self.assertTrue(real.covers(sh.Point(row["center"])))
            for x, y, name in [
                (121.84, 20.76, "Batan North"),
                (121.9, 20.59, "South"),
                (121.86, 20.31, "Batan South"),
                (124, 24.4, "Iriomote-Ishigaki"),
                (125.33, 24.77, "Miyako"),
            ]:
                self.assertEqual(real.covers(world(sh.Point(x, y))), list(self.zones)[i - 1] == name)

    def test_localisation(self):
        arc = ub.Edat(ub.DIST / ub.TIER / "ZZ_Win.dat")
        files = [
            k for k in arc.entries if k.endswith("leveldesignlocalisation.dic") and "deprecated" not in k
        ]
        self.assertGreater(len(files), 1)
        for k in files:
            values = {v.decode("utf-16-le") for v in ub.dictionary(arc.get(k)).values()}
            labels = (
                {"巴丹北岛", "巴丹南岛", "三明", "宫古岛", "西表·石垣"}
                if "\\tc\\" in k
                else {"Batan North", "Batan South", "Sanming", "Miyako", "Iriomote-Ishigaki"}
            )
            self.assertTrue(labels <= values, k)

    def test_launch_rules(self):
        arc = ub.Edat(ub.DIST / ub.TIER / "ZZ_Win.dat")
        scripts = [arc.get(k) for k in arc.entries if k.endswith("effetmap.xyz")]
        self.assertEqual(len(scripts), 2)
        for data in scripts:
            raw = zlib.decompress(data[28:])
            self.assertEqual(len(raw), int.from_bytes(data[8:12], "big"))
            code = raw[22 : 22 + ub.u32(raw, 18)]
            self.assertIn(struct.pack("<BH", 105, 416), code)  # DescriptorLoadingDone
            self.assertEqual(code.count(struct.pack("<BH", 105, 278)), 2)
            for arg in range(586, 590):
                self.assertIn(
                    bytes([100]) + arg.to_bytes(2, "little") + bytes([101, 168, 0]),
                    code,
                )


if __name__ == "__main__":
    unittest.main()
