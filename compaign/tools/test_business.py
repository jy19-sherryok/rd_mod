"""Offline checks against the locally built preview. Never writes to the game."""

import json
import math
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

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
        key = next(
            k for k in arc.entries if k.endswith("ndfscriptingforalternative1.ndfbin")
        )
        db = ub.editor(arc.get(key)).template
        self.assertEqual(db.read(2)[0]["StartingAllegiance"], 1)
        start = db.read(92)[0]["StartingBattleGroupDescriptorList"]
        zones = []
        for side, groups in start:
            for link in groups:
                instance = db.read(link["ref"])[0]
                params = db.read(instance["InitialisationParameters"]["ref"])[0]
                zones.append((side, params["DepartureZone"]))
        self.assertEqual(
            zones, [(0, "Iyo"), (0, "Karatsu"), (1, "Osaka"), (1, "Thaechon")]
        )

    def test_story_decks(self):
        import taipei as t

        arc = ub.Edat(ub.DIST / ub.TIER / "NDF_Win.dat")
        base = ub.Edat(ub.BASE / "131544/NDF_Win.dat")
        data = arc.get(t.GFX)
        db = ub.editor(data).template
        original = ub.editor(base.get(t.GFX)).template
        self.assertEqual(db.objects[: len(original.objects)], original.objects)
        exports = t.symbols(data, "EXPR")
        campaign = arc.get(
            next(k for k in arc.entries if k.endswith("\\ndfscripting.ndfbin"))
        )
        imports = t.symbols(campaign, "IMPR")
        groups = ub.editor(campaign).template

        def read(i):
            return db.read(i)[0]

        catalog = {r["ref"] for r in read(18632)["PlayableUnits"]}
        serialized = {
            r["ref"] for k in ["PactUnitIds", "OtanUnitIds"] for _, r in read(122358)[k]
        }
        ids = {i: exports[f"Descriptor_Unit_UB_ROC_{i}"] for i in t.DONORS}
        for src, i in ids.items():
            u = read(i)
            self.assertNotIn(i, catalog | serialized)
            self.assertFalse(any(u["ShowInMenu"]))
            self.assertEqual(u["MotherCountry"], "ROC")
            self.assertEqual(u["MaxPacks"], 0)
            self.assertEqual(u["NameInMenuToken"], t.token(src).hex())
            self.assertEqual(
                read(u["TextureMotherCountryForInterface"]["ref"])["FileName"],
                t.FLAGS["Normal"],
            )
            self.assertNotEqual(u["DescriptorId"], read(src)["DescriptorId"])
            modules = dict(u["Modules"])
            typ = read(modules["TypeUnit"]["ref"])
            contexts = [typ["Default"]]
            for entry in typ["Selection"]:
                item = read(entry["ref"])
                if "Descriptor" in item:
                    contexts.append(item["Descriptor"])
            self.assertEqual(len(contexts), 2)
            for link in contexts:
                self.assertEqual(read(link["ref"])["MotherCountry"], "SA")
        for group, roster in zip(t.GROUPS, (t.TW, t.CN)):
            self.assertEqual(imports[group[5]], group[3])
            self.assertEqual(groups.read(group[1])[0]["MotherCountry"], group[6])
            limits = read(exports[group[5]])["UnitLimitations"]
            self.assertEqual(len(limits), len(roster))
            for item, (inf, veh, lvl, count) in zip(limits, roster):
                row = read(item["ref"])
                self.assertEqual(row["Descriptor"]["ref"], ids.get(inf, inf))
                self.assertEqual(row["Transporter"]["ref"], ids.get(veh, veh))
                self.assertEqual(
                    row["NbUnitByLevel"], [count if j == lvl else 0 for j in range(5)]
                )
                if inf in ids:
                    m = dict(read(ids[inf])["Modules"])
                    self.assertEqual(
                        read(m["Transportable"]["ref"])[
                            "TransportListAvailableForSpawn"
                        ],
                        [row["Transporter"]],
                    )

    def test_story_flags(self):
        import taipei as t

        arc = ub.Edat(ub.DIST / ub.TIER / "NDF_Win.dat")
        menu = ub.editor(arc.get(ub.MENU)).template
        scenario = menu.read(318)[0]["StrategicMapList"][-1]["ref"]
        self.assertEqual(
            menu.read(scenario)[0]["MainCountryByAllegiance"],
            [[0, "4dc6010000000000"], [1, "93d4000000000000"]],
        )
        ui = ub.editor(arc.get(t.UI)).template
        for kind, path in t.FLAGS.items():
            links = dict(ui.read(92)[0]["MapCountryFlag_" + kind])
            self.assertNotEqual(links["SA"], links["ROC"])
            self.assertEqual(ui.read(links["ROC"]["ref"])[0]["FileName"], path)
        flags = dict(ui.read(92)[0]["MapCountryFlag_Normal"])
        for i in (90, 327, 391):
            commands = dict(ui.read(i)[0]["Commands"])
            symbol = ui.read(commands["ROC"]["ref"])[0]
            self.assertEqual(symbol["Texture"], flags["ROC"])

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "ui.ppk")
            path.write_bytes(ub.Edat(ub.DIST / ub.TIER / "ZZ_4.dat").get(t.PACK))
            pack = ub.Edat(path)
            for suffix, w, h in [
                (r"\normal\roc_flag.tgv", 80, 48),
                (r"\long\roc.tgv", 121, 36),
            ]:
                (key,) = (k for k in pack.entries if k.endswith(suffix))
                raw = pack.get(key)
                self.assertEqual(struct.unpack_from("<II", raw, 8), (w, h))
                pix = zlib.decompressobj().decompress(raw[72:])
                self.assertEqual(len(pix), w * h * 4)
                self.assertEqual(pix[-4:], bytes([0, 0, 254, 255]))
                self.assertEqual(pix[:4], bytes([149, 0, 0, 255]))

    def test_areas(self):
        arc = ub.Edat(ub.DIST / ub.TIER / "DataMap.dat")
        sc = Scenario(
            arc.get(next(k for k in arc.entries if k.endswith("leveldesign.scenario")))
        )
        zones = self.zones
        layout = json.loads((ub.WORK / "layout.json").read_text())
        self.assertEqual(list(zones), layout["sectors"])
        self.assertEqual(
            list(zones)[27:39],
            [f"Strait {row}{c}" for row in "ABC" for c in range(1, 5)],
        )
        self.assertLess(
            sh.box(0, 0, WIDTH, WORLD)
            .symmetric_difference(sh.union_all(list(zones.values())))
            .area,
            1,
        )
        items = [
            sc.ndf.read(obj["ref"])[0]
            for obj in sc.ndf.read(0)[0]["GameDesignItemList"]
        ]
        addons = [sc.ndf.read(obj["AddOn"]["ref"])[0] for obj in items]
        self.assertEqual(len(items), 53 + 54 + 3 + 4)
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
            self.assertEqual(
                addons[i].get("IsMer", False), self.rows[title]["terrain"] == "sea"
            )
            self.assertEqual(
                addons[i].get("PactOwningZone", False),
                self.rows[title]["side"] == "red",
            )
            self.assertEqual(
                addons[i].get("OtanOwningZone", False),
                self.rows[title]["side"] == "blue",
            )
        self.assertEqual(addons[1]["SectorName"], "Osaka")
        self.assertEqual(addons[14]["SectorName"], "Iyo")
        self.assertEqual(
            addons[list(zones).index("Taipei City")]["SectorName"], "Karatsu"
        )
        self.assertEqual(addons[list(zones).index("Fuzhou")]["SectorName"], "Thaechon")
        for i, (a, b, xy, angle) in enumerate(layout["paths"] + layout["air"], 53):
            self.assertEqual(addons[i].get("Deplacement_Terrestre", False), i < 107)
            self.assertTrue(addons[i]["Deplacement_Aerien"])
            self.assertFalse(addons[i].get("Deplacement_Naval", False))
            self.assertTrue(np.allclose(items[i]["Position"][:2], xy))
            v = 12000 * np.array([-math.sin(angle), math.cos(angle)])
            for title in [a, b]:
                self.assertTrue(
                    any(zones[title].contains(sh.Point(xy + s * v)) for s in [-1, 1])
                )
        for i, (kind, title, xy) in enumerate(layout["sites"], 110):
            self.assertTrue(zones[title].contains(sh.Point(xy)))
            self.assertIn(
                "PORT" if kind == "Port" else "AERO",
                addons[i]["Private_UnitDescriptor"],
            )
            self.assertEqual(
                addons[i].get("IsPacte", False), self.rows[title]["side"] == "red"
            )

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
