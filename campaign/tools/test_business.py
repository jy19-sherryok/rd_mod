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
from terrain import pixel, GRID, PLAY_WIDTH, OFFSET


class CampaignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from project import template

        project = ub.WORK / "built-project.json"
        cls.plan = json.loads(project.read_bytes()) if project.exists() else template()
        cls.rows, cls.zones, cls.paths, cls.sites = strategic_plan(cls.plan)

    def test_day0_turn_loop(self):
        if not self.plan.get("day0"):
            self.skipTest("Day 0 only")
        from korea_events import descriptors
        archive = ub.Edat(ub.DIST / ub.TIER / "ZZ_Win.dat")
        keys = [k for k in archive.entries if ub.NEW.lower() in k and k.endswith("effetmap.xyz")]
        self.assertEqual(len(keys), 2)
        for key in keys:
            graph = descriptors(archive.get(key))
            self.assertTrue(graph["IR_226"]["NiveauIA"].endswith(".Scripted"))
            root = graph[graph["ER_537"]["EffetMap"]]
            parallel = graph[root["SubActions"][-1]]
            self.assertEqual(parallel["type"], "DescriptorSimultaneous")
            self.assertIn("IR_445", parallel["SubActions"])
            loop = graph["IR_445"]
            self.assertEqual(loop["NbExecutions"], -1)
            self.assertEqual(loop["SubActions"], ["IR_92", "IR_91"])
            for action in loop["SubActions"]:
                self.assertEqual(graph[action]["type"], "DescriptorWaitPlayerEndTurn")
                self.assertTrue(graph[action]["Allegiance"].endswith(".CurrentPlayer"))

    def test_world_extent(self):
        self.assertEqual(WORLD, 7864320)
        self.assertEqual(PLAY_WIDTH, 2799888 * 4)
        self.assertGreater(GRID - PLAY_WIDTH, 1500000)
        self.assertLess(abs(WIDTH - PLAY_WIDTH) / 4, 1)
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
        self.assertGreater(read("mapia", 9)["MaxZForCameraHeight"], 3010000)
        self.assertGreater(read("mapia", 12)["TransitionHeight"], 3010000)
        self.assertGreater(read("mapfin", 26)["TransitionHeight"], 3010000)
        self.assertEqual(read("mapconstante", 35)["CaseSize"], 40000)
        self.assertEqual(read("mapconstante", 29)["Min"], [-160000, -160000, 6450])
        for name, start in (("mapconstante", 2), ("mapterrain", 47), ("mapwaterconstante", 3),
                            ("skyloader", 2), ("hqloader", 2)):
            self.assertEqual(read(name, start + 4)["Value"], 6000000)
        self.assertEqual(read("mapconstante", 35)["VisibleAreaMax"], [GRID, GRID, 0])
        self.assertEqual(read("hqloader", 14)["Position"], [OFFSET + PLAY_WIDTH / 2, OFFSET + WORLD / 2, 0])
        self.assertEqual(
            struct.unpack_from("<2f", terrain.get(r"output\occlusioninfo_terrainonly.kdt"), 84),
            (GRID, GRID),
        )

    def test_campaign_rendering(self):
        arc = ub.Edat(ub.DIST / ub.TIER / "NDF_Win.dat")

        def member(name):
            return ub.editor(arc.get(next(k for k in arc.entries if k.endswith("\\" + name + ".ndfbin"))))

        arrows = member("mapia")
        mgr = arrows.template.read(26)[0]
        self.assertEqual(mgr["ArrowSize"], [32000, 12000])
        material = mgr["MeshMaterial"]["ref"]
        self.assertIn(material, arrows.topos)
        shader = arrows.template.read(material)[0]
        self.assertEqual(shader["MaterialType"], "DynamicCampaign_Arrow_Reinforcement")
        self.assertIn("arrow_45_A.png", dict(shader["Textures"])["ArrowMap"][0])
        self.assertEqual(dict(shader["AutoSubstitutions"])["GENVS_GetAlphaTransition"],
                         "GENVS_GetAlphaTransition_NoFade")
        control = member("mapfin").template
        self.assertEqual(control.read(24)[0]["TransitionHeight"], 480000)
        self.assertEqual(control.read(14)[0]["SwitchRangeMin"], 1548000)
        self.assertEqual(control.read(14)[0]["SwitchRangeMax"], 2494000)
        terrain = member("mapterrain").template
        self.assertFalse(terrain.read(16)[0]["Actif"])
        self.assertTrue(terrain.read(20)[0]["Enabled"])
        self.assertEqual(terrain.read(20)[0]["CaseSize"] * 24, GRID)
        self.assertIn("$/M3D/Scene/" + ub.UB_CONTEXT, member(r"scenarioalternative1\clustermap").strings)

    def test_postprocess_isolated_from_showroom(self):
        import taipei

        source = ub.Edat(ub.BASE / "131544/NDF_Win.dat").get(ub.SCENE)
        built = ub.Edat(ub.DIST / ub.TIER / "NDF_Win.dat").get(ub.SCENE)
        self.assertEqual(ub.campaign_postprocess(source), built)
        baseline, scene = ub.editor(source), ub.editor(built)
        exports = taipei.symbols(built, "EXPR", namespace=("M3D", "Scene"))

        def read(i):
            return scene.template.read(i)[0]

        for i, obj in enumerate(baseline.objects):
            if i != 779:
                self.assertEqual(scene.objects[i], obj, i)
        showroom = read(exports["RenderTreeContext_InGame_ShowRoom"])["Flags"]
        self.assertEqual([read(f["ref"])["Name"] for f in showroom], ["InGame", "ShowRoom"])
        self.assertEqual(read(998)["Flags"], [{"ref": 44}])
        flags = read(exports[ub.UB_CONTEXT])["Flags"]
        self.assertEqual(flags[0], {"ref": 44})
        chooser = read(779)
        self.assertEqual(chooser["SceneDefault"], {"ref": 632})
        for key in ("ContextFlag", "SceneSwitch"):
            self.assertEqual(chooser[key][:-1], baseline.template.read(779)[0][key])
        self.assertNotIn(flags[1], showroom)
        index = chooser["ContextFlag"].index(flags[1])
        custom = read(chooser["SceneSwitch"][index]["ref"])
        self.assertEqual(custom["_ShortDatabaseName"], "Scene_PostProcess_UB")
        self.assertNotEqual(custom["FrameIndex"], read(632)["FrameIndex"])
        self.assertEqual(dict(read(643)["AdditionalTextures"])["ScreenSpeedAndDistortion"], {"ref": 698})
        copies = {}

        def compare(original, actual):
            if isinstance(original, dict) and "ref" in original:
                src, dst = original["ref"], actual["ref"]
                if src < 632 or src in baseline.topos:
                    self.assertEqual(src, dst)
                    return
                self.assertGreaterEqual(dst, len(baseline.objects))
                self.assertNotIn(dst, scene.topos)
                self.assertEqual(scene.template.cls(dst), scene.template.cls(src))
                if src in copies:
                    self.assertEqual(dst, copies[src])
                    return
                copies[src] = dst
                expected = read(src)
                if src == 643:
                    textures = dict(expected["AdditionalTextures"])
                    textures["ScreenSpeedAndDistortion"] = read(698)["Param2"]
                    expected["AdditionalTextures"] = [[k, v] for k, v in textures.items()]
                compare(expected, read(dst))
            elif isinstance(original, dict):
                self.assertEqual(original.keys(), actual.keys())
                for key in original:
                    compare(original[key], actual[key])
            elif isinstance(original, list):
                for x, y in zip(original, actual, strict=True):
                    compare(x, y)
            else:
                self.assertEqual(original, actual)

        native = read(632)
        native["_ShortDatabaseName"] = custom["_ShortDatabaseName"]
        compare(native, custom)
        self.assertEqual(len(copies), len(set(copies.values())))

    def test_grid_at_frame(self):
        data = ub.Edat(ub.DIST / ub.MAP).get(r"output\staticlevelbuildverylow.spkpc")
        parts, _, count = struct.unpack_from("<3I", data, 124)
        it, _, _, ibase, _, vt, _, _, vbase = struct.unpack_from("<9I", data, 136)
        grids = {0: [], 8: []}
        for i in range(count):
            _, material, indices, vertices, _, _ = struct.unpack_from("<6H", data, parts + i * 12)
            offset, size = struct.unpack_from("<II", data, it + indices * 16)
            if not any(data[ibase + offset:ibase + offset + size]):
                continue
            if material in (2, 3):
                side = "redBlocked" if material == 3 else "blueBlocked"
                region = sh.union_all([self.zones[k] for k, r in self.rows.items()
                                       if r["access"] in (side, "closed")])
                indices = np.frombuffer(data, "<u2", size//2, ibase + offset)
                offset, size, n = struct.unpack_from("<3I", data, vt + vertices * 16)
                points = np.ndarray((n, 6), "<f4", data, vbase + offset)
                tris = points[indices.reshape(-1, 3), :2] - OFFSET
                tris = tris[sh.area(sh.polygons(tris)) > 0]
                self.assertTrue(sh.covers(region, sh.polygons(tris)).all())
                self.assertGreater(sh.area(sh.polygons(tris)).sum(), region.area * .05)
                continue
            self.assertIn(material, grids, "donor decals still visible")
            offset, _, n = struct.unpack_from("<3I", data, vt + vertices * 16)
            grids[material].append(np.ndarray((n, 6), "<f4", data, vbase + offset))

        for material, spacing in [(0, 172000), (8, 655360)]:
            self.assertEqual(len(grids[material]), 9)
            points = np.concatenate(grids[material])
            xy, uv = points[:, :2], points[:, 4:6]
            np.testing.assert_array_equal(xy.min(axis=0), [OFFSET, OFFSET])
            np.testing.assert_array_equal(xy.max(axis=0), [OFFSET + PLAY_WIDTH, OFFSET + WORLD])
            # A common affine map across all tiles also checks the clipped edge cells.
            axes = np.column_stack((xy, np.ones(len(xy))))
            fit = np.linalg.lstsq(axes, uv, rcond=None)[0]
            np.testing.assert_allclose(axes @ fit, uv, atol=0.0001, rtol=0)
            rotation = fit[:2] * spacing
            np.testing.assert_allclose(rotation.T @ rotation, np.eye(2), atol=0.0002)

    def test_campaign_camera(self):
        base = ub.Edat(ub.BASE / "131544/NDF_Win.dat")
        arc = ub.Edat(ub.DIST / ub.TIER / "NDF_Win.dat")
        before, after = [ub.editor(a.get(ub.CAMERA)).template for a in (base, arc)]
        import taipei

        self.assertEqual(after.objects[:len(before.objects)], before.objects)
        key = next(k for k in arc.entries if k.endswith("mapconstante.ndfbin"))
        imports = taipei.symbols(arc.get(key), "IMPR", namespace=("Camera",))
        exports = taipei.symbols(arc.get(ub.CAMERA), "EXPR", namespace=("Camera",))
        self.assertEqual(imports, {"CameraMoverUB4": 5})
        profile = after.read(exports["CameraMoverUB4"])[0]
        self.assertEqual(profile["MaxDistanceToWorldBorder"], 9001)
        curve = after.read(profile["Interpolateur"]["ref"])[0]
        levels = curve["IngameCameraMoverAltitudeInfos"]
        self.assertEqual(len(levels), 3)
        for i, level in enumerate(levels, 50):
            expected = before.read(i)[0]
            if i != 50:
                expected["AltitudeInMeter"] *= 4
                pitch = -56 if i == 51 else -59
                for key in ("SiteMin", "SiteMax", "AdvisedSiteMin", "AdvisedSiteMax"):
                    expected[key] = pitch
                expected["SitePickZoomOut"] = pitch + 4
                # Even a vertical 45-degree field of view must clear the far plane.
                z = expected["AltitudeInMeter"] * expected["Meter"]
                half = expected["Fov"] / 2
                depth = z * math.cos(half) / math.sin(math.radians(-pitch) - half)
                self.assertLess(depth, 5000000)
            for key in ("VitesseMax", "FacteurZoomIn", "DistanceMaxZoomIn", "DistanceMaxZoomOut"):
                if key != "DistanceMaxZoomOut" or i != 52:
                    expected[key] *= 8 if key == "VitesseMax" else 4
            self.assertEqual(after.read(level["ref"])[0], expected)

    def test_build_manifest(self):
        state = json.loads((ub.WORK / "build.json").read_text())
        self.assertEqual(set(state), set(json.loads((ub.DIST / "mod.json").read_bytes())["packs"]) | {"mod.json", ub.PLUGIN})
        self.assertIn(ub.PLUGIN, state)
        for path, expected in state.items():
            self.assertEqual(ub.sha(ub.DIST / path), expected)

    def test_unit_overlay_matches_main_mod(self):
        ub.check_unit_overlay(ub.DIST, ub.BASE / "131544/NDF_Win.dat", ub.UNITS)

    def test_geography(self):
        with Image.open(ub.WORK / "regions.png") as im:
            for lon, lat, label in [
                (120.66, 28, 2),
                (116.68, 23.36, 2),
                (121, 24, 1),
                (121.48, 22.66, 1),
                (121.54, 22.04, 1),
                (123.82, 24.32, 1),
                (121.98, 20.45, 1),
                (119, 23.5, 0),
                (120.069, 23.49, 0),  # removed Chiayi sandbar
                (121.84, 20.76, 1),
                (121.9, 20.59, 0),
                (121.86, 20.31, 1),
                (125.33, 24.77, 1),
                (127.75, 26.29, 1),
                (124, 24.4, 0),
            ]:
                self.assertEqual(im.getpixel(pixel(lon, lat, im.height)), label)

    def test_formation_catalog(self):
        from campaign_catalog import _read

        root = ub.DIST / ub.TIER
        catalog = _read(root / "NDF_Win.dat", root / "ZZ_Win.dat", ())
        cards = {u["id"]: u for u in catalog["units"]}
        presets = {p["id"]: p for p in catalog["presets"]}
        self.assertEqual(len(presets), 214)
        self.assertEqual(len(catalog["models"]), 7)
        self.assertTrue(any(c["country"] == "TW" and c["name"] == "M998 CV" for c in cards.values()))
        self.assertEqual(cards[18735]["country"], "SA")
        self.assertEqual(cards[18908]["country"], "NOR")
        # Include the FOB (TUniteDescriptor, unlike the mobile cards) and ROC LCU.
        for i in (156175, 156372, 170591):
            self.assertEqual(cards[i]["country"], "TW")
        self.assertEqual(cards[18881]["name"], "LÙ ZHÀNDUÌ '90")
        self.assertIn(20160, cards[18881]["transports"])
        self.assertTrue(any(c["name"] == "TYPE 071" and any(
            cards[t]["name"] == "2x Z-9 HJ-8 [DECK]" for t in c["transports"]) for c in cards.values()))
        self.assertEqual(presets[3740]["stats"]["visionRange"], 2)
        self.assertEqual(presets[3740]["stats"]["defaultVisibilityLevel"], 1)
        self.assertEqual(presets[171]["stats"]["minUnitPoints"], 2500)
        self.assertIsNone(presets[1999]["stats"]["canSurviveWithoutUC"])
        self.assertTrue({95, 132, 150, 152}.issubset(catalog["inherited"]))
        for preset in presets.values():
            self.assertNotIn("SKW_", preset["name"])
            for uid, tid, levels in preset["roster"]:
                self.assertEqual(len(levels), 5)
                self.assertIsNotNone(cards[uid]["price"])
                if tid:
                    self.assertIn(tid, cards[uid]["transports"] + cards[uid].get("campaignTransports", []))
                    self.assertIsNotNone(cards[tid]["price"])

    def test_private_vision_module(self):
        import taipei as tp
        from project import template
        from formation_build import apply_groups

        base = ub.Edat(next(iter(ub.SOURCES)))
        scripts = (r"\ndfscripting.ndfbin", r"\ndfscriptingforalternative1.ndfbin")
        files = {ub.rename(k): ub.branch(base.get(k)) for k in base.entries
                 if ub.OLD.lower() in k and k.endswith(scripts)}
        files[tp.GFX] = base.get(tp.GFX)
        key = next(k for k in files if k.endswith(scripts[0]))
        original = ub.editor(files[key]).template
        plan = template()
        group = next(g for g in plan["groups"] if g["id"] == "g152")
        group.update(visionRange=2, defaultVisibilityLevel=2)
        plan["groups"] = [group]
        apply_groups(files, plan, {"z02": "Osaka"})
        compiled = ub.editor(files[key]).template
        changed = [i for i, obj in enumerate(original.objects) if compiled.objects[i] != obj]
        self.assertEqual(changed, [4390])
        new = dict(compiled.read(4390)[0]["Modules"])["BattleGroupVision"]["ref"]
        self.assertGreaterEqual(new, len(original.objects))
        self.assertEqual(compiled.read(new)[0], {
            "ControllerName": "BattleGroupVisionController", "VisionRange": 2, "DefaultVisibilityLevel": 2,
        })

    def assert_swim_base(self, group, script, mesh_imports, model):
        import swim_trial
        import taipei as tp

        def read(link):
            return script.read(link["ref"])[0]

        base = read(read(model["Depiction"])["DepictionTemplate"])
        self.assertEqual(script.cls(base["Selector"]["ref"]), "TDepictionStrategicPawnSelector")
        choices = {read(d)["SelectorId"]: mesh_imports[read(d)["MeshDescriptor"]["import"]]
                   for d in base["DepictionAlternatives"]}
        self.assertEqual(choices["Otan"], "Pion_DynCamp_HQ_Otan")
        self.assertEqual(choices["Pact"], "Pion_DynCamp_HQ_Pact")
        _, *covers = base["SubDepictions"]
        self.assertEqual(len(covers), int(group["side"] == "red"), group["id"])
        for c in covers:
            views = read(read(c)["Depiction"])["DepictionAlternatives"]
            self.assertEqual({mesh_imports[read(v)["MeshDescriptor"]["import"]] for v in views},
                             {tp.mesh_alias(swim_trial.HEX)})

    def test_counters(self):
        from campaign_catalog import inherited_rosters
        from formation_build import STATS, starts
        from korea_guide import imports, entry
        import taipei as tp

        arc = ub.Edat(ub.DIST / ub.TIER / "NDF_Win.dat")
        key = next(
            k for k in arc.entries if k.endswith("ndfscriptingforalternative1.ndfbin")
        )
        db = ub.editor(arc.get(key)).template
        self.assertEqual(db.read(2)[0]["StartingAllegiance"], 1)
        start = db.read(92)[0]["StartingBattleGroupDescriptorList"]
        data = ub.Edat(ub.DIST / ub.TIER / "DataMap.dat")
        scene = Scenario(entry(data, r"campdyn_ub\leveldesign.scenario")).ndf
        items = scene.read(0)[0]["GameDesignItemList"]
        sectors = {r["id"]: scene.read(scene.read(o["ref"])[0]["AddOn"]["ref"])[0]["SectorName"]
                   for r, o in zip(self.plan["zones"], items)}
        raw = arc.get(tp.GFX)
        graph = ub.editor(raw).template
        mesh_exports = tp.symbols(raw, "EXPR")
        rosters = inherited_rosters(arc, graph, mesh_exports)
        script = ub.editor(entry(arc, "campdyn_ub\\ndfscripting.ndfbin")).template
        mesh_imports = imports(script)
        descriptors = {script.read(i)[0].get("_ShortDatabaseName"): i
                       for i in range(len(script.objects)) if script.cls(i) == "TModularUnitDescriptor"}
        import swim_trial
        private_ids = {imports(db)[db.read(r["ref"])[0]["Descriptor"]["import"]]: r["ref"]
                       for _, refs in start for r in refs}
        if self.plan.get("day0"):
            import day0_build
            expected = {private_ids[day0_build.entry(g)]:g for g in self.plan["groups"] if g["arrival"]=="start"}
            day0_build.verify({tp.GFX:raw, key:arc.get(key),
                               r"\ndfscripting.ndfbin":entry(arc,r"campdyn_ub\ndfscripting.ndfbin")},self.plan,sectors)
            for group in self.plan["groups"]:
                if group["category"] == "swim" and group.get("appearance"):
                    pawn = script.read(descriptors[day0_build.symbol(group)])[0]
                    self.assertEqual(pawn["DescriptorId"], day0_build.pawn_guid(group).hex())
                    model = dict(pawn["Modules"])["ApparenceModel"]
                    self.assert_swim_base(group, script, mesh_imports, script.read(model["ref"])[0])
        else:
            expected = {i if i is not None else private_ids[swim_trial.key_for(g)]: g
                        for i, g in starts(self.plan)}
        self.assertCountEqual([g["ref"] for _, groups in start for g in groups], list(expected))
        for side, groups in start:
            for link in groups:
                group = expected[link["ref"]]
                self.assertEqual(group["side"], ("blue", "red")[side])
                instance = db.read(link["ref"])[0]
                params = db.read(instance["InitialisationParameters"]["ref"])[0]
                self.assertEqual(params["DepartureZone"], sectors[group["zone"]])
                pawn = descriptors[imports(db)[instance["Descriptor"]["import"]]]
                modules = dict(script.read(pawn)[0]["Modules"])
                if group["category"] == "swim" or group["transport"]["mode"] == "dual":
                    key = day0_build.symbol(group) if self.plan.get("day0") else swim_trial.key_for(group)
                    self.assertEqual(pawn, descriptors[key])
                    order = list(dict(script.read(1972)[0]["Modules"]))
                    transform = "DynamicCampaignTransformableModule"
                    if group["transport"]["mode"] == "none":
                        order.remove(transform)
                    else:
                        other = script.read(modules[transform]["ref"])[0]["TransformationResult"]["ref"]
                        inverse = dict(script.read(other)[0]["Modules"])
                        self.assertEqual(list(inverse), order)
                        self.assertEqual(script.read(inverse[transform]["ref"])[0]["TransformationResult"]["ref"], pawn)
                    for name, kind in (("sea",1),("air",2)):
                        if group["transport"]["mode"] in (name, "dual"):
                            passenger = descriptors[key + "_" + name]
                            ride = dict(script.read(passenger)[0]["Modules"])
                            self.assertEqual(list(ride), order)
                            spec = script.read(ride[transform]["ref"])[0]
                            self.assertEqual(spec["TransformationType"], kind)
                            self.assertEqual(spec["TransformationResult"]["ref"], pawn)
                            self.assertEqual(script.read(ride["BattleGroupMouvementHandler"]["ref"])[0]["MovementType"], [kind+1])
                            self.assertEqual(script.read(ride["BattleGroupUnitList"]["ref"])[0]["Deck"],
                                             script.read(modules["BattleGroupUnitList"]["ref"])[0]["Deck"])
                        else:
                            self.assertNotIn(key + "_" + name, descriptors)
                    self.assertEqual(list(modules), order)
                    movement = script.read(modules["BattleGroupMouvementHandler"]["ref"])[0]
                    self.assertEqual(movement["MovementType"], {"swim":[1,2], "helicopter":[3]}.get(group["category"], [1]))
                if group.get("appearance"):
                    model = group["appearance"]
                    mesh = model["id"]
                    if model["kind"] == "unit":
                        mesh = dict(graph.read(mesh)[0]["Modules"])["ApparenceModel"]["ref"]
                        for field in ("Depiction", "DepictionTemplate", "DepictionAlternatives", "MeshDescriptor"):
                            data = graph.read(mesh)[0][field]
                            mesh = (data[0] if isinstance(data, list) else data)["ref"]
                    obj = modules["ApparenceModel"]["ref"]
                    for field in ("Depiction", "DepictionTemplate", "SubDepictions", "Depiction"):
                        data = script.read(obj)[0][field]
                        obj = (data[0] if isinstance(data, list) else data)["ref"]
                    for entry_ref in script.read(obj)[0]["DepictionAlternatives"]:
                        ref = script.read(entry_ref["ref"])[0]["MeshDescriptor"]["import"]
                        target = mesh_exports[mesh_imports[ref]]
                        self.assertEqual(graph.read(target)[0]["FileName"], graph.read(mesh)[0]["FileName"])
                for key, stats in STATS.items():
                    obj = script.read(modules[key]["ref"])[0]
                    for name, (prop, _) in stats.items():
                        if group.get(name) is not None:
                            self.assertEqual(obj.get(prop, 0), group[name], name)
                if group["units"]:
                    rows = {}
                    for u in group["units"]:
                        pair = (u["unitId"], u.get("transportId"))
                        rows.setdefault(pair, [0] * 5)[u["level"]] += u["count"]
                    self.assertEqual(rosters[link["ref"]], [(k, t, v) for (k, t), v in rows.items()])

    def test_private_transport_starts(self):
        from command_roster import read_designs
        from formation_build import apply_groups
        from korea_guide import imports
        from project import template
        from swim_trial import key_for
        import taipei as tp

        base = ub.Edat(next(iter(ub.SOURCES)))
        suffixes = (r"\ndfscripting.ndfbin", r"\ndfscriptingforalternative1.ndfbin")
        files = {ub.rename(k): ub.branch(base.get(k)) for k in base.entries
                 if ub.OLD.lower() in k and k.endswith(suffixes)}
        files[tp.GFX] = tp.gameplay(base.get(tp.GFX))
        slots = {g["template"]: g for g in template()["groups"]}
        original = slots["152"]
        taiwan = dict(slots["95"], zone=original["zone"],
                      units=[dict(unitId=156224, count=1, level=2)])
        dual = dict(taiwan, id="dual_TW", transport=dict(taiwan["transport"], mode="dual"))
        convoys = [g for g in read_designs() if g["category"] == "swim"]
        self.assertEqual(len(convoys), 6)
        self.assertEqual({g["nation"] for g in convoys}, {"CHI", "US"})
        movement = {"swim": [1, 2], "amphibious": [1], "ground": [1], "helicopter": [3]}
        variants = [dict(original, id="dual_" + cat, category=cat, transport=dict(original["transport"], mode="dual"))
                    for cat in movement]
        for g in convoys:
            g.update(zone=original["zone"], arrival="start")
        # Exercise both local unit lists and an imported deck shared with the original slot.
        apply_groups(files, {"groups": [original, taiwan, dual, *convoys, *variants]}, {original["zone"]: "Osaka"})
        script, alt = [ub.editor(next(v for k, v in files.items() if k.endswith(s))).template for s in suffixes]
        descriptors = {script.read(i)[0]["_ShortDatabaseName"]: i for i in range(len(script.objects))
                       if script.cls(i) == "TModularUnitDescriptor" and "_ShortDatabaseName" in script.read(i)[0]}
        names = imports(alt)
        starts = [names[alt.read(r["ref"])[0]["Descriptor"]["import"]]
                  for _, refs in alt.read(92)[0]["StartingBattleGroupDescriptorList"] for r in refs]

        def modules(key):
            return {k: script.read(v["ref"])[0] for k, v in script.read(descriptors[key])[0]["Modules"]}

        ordinary = names[alt.read(95)[0]["Descriptor"]["import"]]
        for key in [ordinary, *(key_for(dual) + s for s in ("", "_air", "_sea"))]:
            pawn = modules(key)
            self.assertEqual(pawn["TypeUnit"]["MotherCountry"], "NOR")
            self.assertEqual(pawn["BattleGroup"]["MotherCountry"], "ROC")
            flag = pawn["BattleGroup"]["TextureEscutcheon"]["ref"]
            self.assertEqual(script.read(flag)[0]["FileName"], tp.FLAGS["Normal"])

        for g in convoys + variants:
            key = key_for(g)
            self.assertEqual(starts.count(key), 1)
            pawn = modules(key)
            if g["category"] == "swim":
                self.assert_swim_base(g, script, imports(script), pawn["ApparenceModel"])
            self.assertEqual(pawn["BattleGroupMouvementHandler"]["MovementType"], movement[g["category"]])
            transform = "DynamicCampaignTransformableModule"
            if g in convoys:
                self.assertNotIn(transform, pawn)
                continue
            for form in ("_air", "_sea"):
                ride = modules(key + form)
                self.assertEqual(ride["BattleGroupUnitList"]["Deck"], pawn["BattleGroupUnitList"]["Deck"])
                self.assertEqual(ride[transform]["TransformationResult"]["ref"], descriptors[key])

    def test_battle_maps(self):
        import tactical
        from project import check_battle

        selection = tactical.catalog(self.plan["zones"])
        ids = {row["id"] for row in selection["maps"]}
        self.assertTrue(all(m.get("conquest") or m["path"] == tactical.TANCHON for m in selection["maps"]))
        self.assertIn(tactical.TANCHON, {m["path"] for m in selection["maps"]})
        self.assertTrue(set(selection["defaults"].values()) <= ids)
        taipei = selection["defaults"]["z25"]
        legacy = next(k for k,m in tactical.maps().items() if m["path"]=="WG3_CampDyn_CN_1")
        self.assertNotIn(legacy, ids)
        self.assertEqual(tactical.catalog(self.plan["zones"], legacy)["current"]["id"], legacy)
        self.assertEqual(tactical.maps()[taipei]["root"], tactical.maps()[legacy]["root"])
        for uid in ids:
            self.assertTrue(tactical.preview(uid).startswith(b"\x89PNG"))
            check_battle({"battle": dict(map=uid, **tactical.layout(uid))})

    def test_hidden_units_without_test_decks(self):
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
        for name in ("Deck_UB_Taipei", "Deck_UB_AirAssault"):
            self.assertNotIn(name, imports)
            self.assertNotIn(name, exports)
        self.assertEqual(imports["Deck_CN_JAP_INF_40"], 276)
        self.assertEqual(imports["Deck_CN_URSS_HELI_12"], 182)

        def read(i):
            return db.read(i)[0]

        if "Descriptor_Unit_RD_SPECIAL_TW001_1" in t.symbols(base.get(t.GFX), "EXPR"):
            # Permanent US/TW cards supersede the hidden Taipei trial units.
            import briefings

            tw = {i for name, i in exports.items() if name.startswith("Descriptor_Unit_RD_SPECIAL_TW")
                  or name == "Descriptor_Unit_RD_SPECIAL_Support_ROC_LCU"}
            self.assertTrue({156175, 156372, 170591} <= tw)
            for i in tw:
                unit = read(i)
                self.assertEqual(unit["MotherCountry"], "NOR", i)
                self.assertEqual(t.editor_country(db, unit), "TW")
                self.assertEqual(t.editor_country(db, dict(unit, MotherCountry="SA")), "TW")
                selector = read(dict(unit["Modules"])["TypeUnit"]["ref"])
                contexts = [selector["Default"]]
                for link in selector["Selection"]:
                    choice = read(link["ref"])
                    if "Descriptor" in choice:
                        contexts.append(choice["Descriptor"])
                for link in contexts:
                    self.assertEqual(read(link["ref"])["MotherCountry"], "NOR", i)
            expected = t.pawn_exports(base.get(t.GFX), campaign)
            textures = set()
            if briefings.enabled(data):
                expected = briefings.register(expected)
                textures = {exports[key] for key in briefings.ART}
                self.assertEqual(len(textures), 26)
                for index in textures:
                    self.assertEqual(db.cls(index), "TUIResourceTexture")
                    self.assertTrue(db.read(index)[0]["FileName"].startswith(briefings.PREFIX))
            self.assertEqual(data, expected)
            tags = {k for k in imports if k.startswith(t.DECK_TAG)}
            self.assertEqual({exports[k] for k in tags} | textures, set(range(len(original.objects),len(db.objects))))
            self.assertEqual(len(tags),len({g["carrier"] for g in self.plan["groups"] if g.get("carrier")}))
            for tag in tags:
                self.assertEqual(db.cls(exports[tag]), "TTypeUnitTag")
                self.assertEqual(db.read(exports[tag])[0]["DebugTagName"], tag)
            self.assertEqual({k for k in exports if k.startswith(t.MESH_ALIAS)},
                             {k for k in imports if k.startswith(t.MESH_ALIAS)})
            for src in t.DONORS:
                self.assertNotIn(f"Descriptor_Unit_UB_ROC_{src}", exports)
            return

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
                self.assertEqual(read(link["ref"])["MotherCountry"], "NOR")
        for inf, veh in t.TRANSPORTS.items():
            m = dict(read(ids[inf])["Modules"])
            self.assertEqual(
                read(m["Transportable"]["ref"])["TransportListAvailableForSpawn"],
                [{"ref": ids[veh]}],
            )

    def test_independent_campaign(self):
        base = ub.Edat(ub.BASE / "131544/NDF_Win.dat").get(ub.MENU)
        menu = ub.menu(base)
        original = ub.editor(base).template
        built = ub.editor(menu)
        a = built.template
        scenario, = [r["ref"] for r in a.read(314)[0]["StrategicMapList"]]
        self.assertEqual(a.read(scenario)[0]["GUID"], ub.GUID.hex())
        self.assertEqual(a.objects[318], original.objects[318])
        self.assertEqual(ub.independent_campaign(menu), menu)
        # Recreate RD0563's two-entry pack, then migrate without any other changes.
        built.objects[313] = original.objects[313]
        built.objects[314] = original.objects[314]
        refs = [built.ref(i, a.cls(i)) for i in (323, scenario)]
        built.objects[318] = ub.edit(built, 318, {"StrategicMapList": built.encode((17, refs))})
        self.assertEqual(ub.independent_campaign(ub.emit(built)), menu)
        built.objects[314] = a.objects[314]
        with self.assertRaises(ValueError):
            ub.independent_campaign(ub.emit(built))

    def test_story_flags(self):
        import taipei as t

        arc = ub.Edat(ub.DIST / ub.TIER / "NDF_Win.dat")
        menu = ub.editor(arc.get(ub.MENU)).template
        packs = [p["ref"] for p in menu.read(313)[0]["StrategicMapPackList"]]
        self.assertEqual(packs, [315, 316, 317, 318, 314, 319])
        self.assertTrue(all(len(menu.read(p)[0]["StrategicMapList"]) == 1 for p in packs))
        scenario = menu.read(314)[0]["StrategicMapList"][0]["ref"]
        self.assertEqual(menu.read(scenario)[0]["GUID"], ub.GUID.hex())
        self.assertEqual(
            menu.read(scenario)[0]["MainCountryByAllegiance"],
            [[0, "4dc6010000000000"], [1, "93d4000000000000"]],
        )
        ui = ub.editor(arc.get(t.UI)).template
        self.assertGreater(ui.read(2437)[0]["HeightShowEverything"], 3010000)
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
            arc.get(next(k for k in arc.entries if k.endswith(r"campdyn_ub\leveldesign.scenario")))
        )
        zones = self.zones
        layout = json.loads((ub.WORK / "layout.json").read_text())
        self.assertEqual(list(zones), layout["sectors"])
        self.assertEqual({n for n in zones if n.startswith("STRAIT ")},
                         {"STRAIT " + k for k in ("1A", "1B", "1C", "2A", "2B", "2C", "2D")})
        self.assertFalse(any(link["ground"] for link in self.plan["links"] if "z56" in (link["a"], link["b"])))
        links = self.plan["links"]
        self.assertEqual(len(self.paths), len(links))
        self.assertEqual(len(self.sites), len(self.plan["sites"]))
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
        n = len(zones)
        self.assertEqual(n, len(self.plan["zones"]))
        self.assertEqual(len(items), n + len(self.paths) + len(self.sites))
        areas = read_areas(sc.parts[0])[3]
        self.assertEqual([a["id"] for a in areas], list(range(n + 1)))
        self.assertEqual(len({a["name"] for a in areas}), n + 1)
        for key in ("GUID", "SectorName", "Name"):
            self.assertEqual(len({a[key] for a in addons[:n]}), n)
        maps = [a["MapGUID"] for a in addons[:n] if "MapGUID" in a]
        self.assertEqual(len(maps), len(set(maps)))
        for a, row in zip(addons, self.plan["zones"]):
            self.assertEqual("MapGUID" in a, bool(row.get("battle")) or row["id"] != "zGuam")
            if row.get("battle"):
                from battle_export import guid
                self.assertEqual(a["MapGUID"], "{" + str(guid(row)) + "}")
            self.assertEqual(a.get("IsMer", False), row["terrain"] == "sea")
            self.assertEqual(a.get("NbPoliticPointsPerTour", 0), row["score"])
        from relief import surface, SEA

        image = ub.Edat(ub.DIST / ub.MAP).get(r"output\heightfieldhighdef.tgv_pc")
        raw = zlib.decompress(image[image.index(b"ZIPO") + 8:])
        sample = surface(np.frombuffer(raw, "<u2").reshape(3840, 3840))
        z = np.concatenate([np.asarray(a["vertices"])[:, 2] for a in areas[1:]])
        self.assertEqual(z.min(), SEA)
        self.assertGreater(z.max(), 16000)
        for i, (title, poly) in enumerate(zones.items()):
            area = areas[i + 1]
            vertices = np.asarray(area["vertices"])
            marked = any(
                link["ground"] and link["kind"] == "land" and link["cost"] == 200
                and self.rows[title]["id"] in (link["a"], link["b"])
                for link in self.plan["links"]
            )
            self.assertEqual(bool(np.any(vertices[:, 4] == 0.125)), marked, title)
            # Reprojection in double precision can round one L16 sample differently.
            np.testing.assert_allclose(vertices[:, 2], sample(vertices[:, :2]), atol=0.66)
            for start, count, _, _ in area["clipped"]:
                faces = vertices[area["triangles"][start:start+count], :2]
                self.assertLessEqual(np.ptp(faces, axis=1).max(), 230401)
            self.assertTrue(poly.contains(sh.Point(np.array(items[i]["Position"][:2]) - OFFSET)))
            start, length = area["border_vertices"]
            rim = sh.LineString(vertices[start:start+length, :2] - OFFSET)
            self.assertTrue(poly.contains(rim), title)
            expected = poly.buffer(-4000, quad_segs=2).boundary
            self.assertTrue(expected.buffer(4).covers(rim), title)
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
            for block, prop in (("redBlocked", "PactInterdiction"), ("blueBlocked", "OtanInterdiction")):
                self.assertEqual(addons[i].get(prop, False), self.rows[title]["access"] in (block, "closed"))
        self.assertEqual(len({o["GUID"] for o in addons}), len(items))
        self.assertEqual(addons[list(zones).index("Hawaii")]["SectorName"], "Nagasaki")
        for title, row in self.rows.items():
            if row["id"] in ("zGuam", "z0d0ea9c646"):
                expected = "Fukuoka" if row["id"] == "zGuam" else "Naval Sector Bravo"
                self.assertEqual(addons[list(zones).index(title)]["SectorName"], expected)
        self.assertEqual(addons[1]["SectorName"], "Osaka")
        self.assertEqual(addons[list(zones).index("Hualien")]["SectorName"], "Iyo")
        self.assertEqual(
            addons[list(zones).index("Taipei City")]["SectorName"], "Karatsu"
        )
        self.assertEqual(addons[list(zones).index("Fuzhou")]["SectorName"], "Thaechon")
        for i, (a, b, xy, angle) in enumerate(layout["paths"], n):
            self.assertEqual(addons[i]["LinkCost"], links[i - n]["cost"])
            kind = layout["kinds"][i - n]
            self.assertEqual(addons[i].get("HasTacticalZone", False), links[i - n]["ground"] or kind != "land")
            self.assertEqual(addons[i].get("Deplacement_Terrestre", False), links[i - n]["ground"])
            self.assertTrue(addons[i]["Deplacement_Aerien"])
            self.assertEqual(addons[i].get("Deplacement_Naval", False), kind == "sea")
            self.assertTrue(np.allclose(items[i]["Position"][:2], np.array(xy) + OFFSET))
            v = 12000 * np.array([-math.sin(angle), math.cos(angle)])
            scale_y = links[i - n].get("scaleY")
            if scale_y is not None:
                self.assertEqual(items[i]["Scale"], [1., scale_y, 1.])
                self.assertTrue(any(row["terrain"] == "sea" and zones[t].contains(sh.Point(xy))
                                    for t, row in self.rows.items()))
                self.assertGreater(zones[a].distance(zones[b]), 0)
                for offset in (3000, 3500, 4000):
                    for title, direction in [(a, -1), (b, 1)]:
                        self.assertTrue(zones[title].contains(
                            sh.Point(xy + direction * v * scale_y * offset / 12000)))
                continue
            for title in [a, b]:
                self.assertTrue(
                    any(zones[title].contains(sh.Point(xy + s * v)) for s in [-1, 1])
                )
        for i, (kind, title, xy) in enumerate(layout["sites"], n + len(self.paths)):
            self.assertTrue(zones[title].contains(sh.Point(xy)))
            np.testing.assert_allclose(items[i]["Position"][:2], np.array(xy) + OFFSET)
            bases = {"z56": "CN_AERO_NAGASAKI", "z0d0ea9c646": "CN_AERO_SPAWN_RUSSE",
                     "zGuam": "CN_AERO_KANOYA"}
            if kind != "navalRefit" and self.rows[title]["id"] in bases:
                expected = bases[self.rows[title]["id"]]
                if self.plan.get("day0"):
                    from day0_build import producer_sites, site_key
                    site = self.plan["sites"][i-n-len(self.paths)]
                    if site["id"] in {s["id"] for s,_ in producer_sites(self.plan)}:
                        expected = site_key(site)
                self.assertEqual(addons[i]["Private_UnitDescriptor"], "$/GFX/Everything/" + expected)
                self.assertTrue(addons[i]["IsOtan"])
            name = addons[i]["Private_UnitDescriptor"]
            if self.plan.get("day0") and name.startswith("$/GFX/Everything/UB_D0_Site_"):
                from day0_build import producer_sites, site_key, SITE
                site = self.plan["sites"][i-n-len(self.paths)]
                self.assertIn(site["id"], {s["id"] for s,_ in producer_sites(self.plan)})
                self.assertEqual(name, "$/GFX/Everything/" + site_key(site))
                self.assertEqual(SITE[site["kind"]], SITE[kind])
            else:
                self.assertIn({"port":"PORT", "navalRefit":"REFIT"}.get(kind, "AERO"),name)
            side = self.rows[title]["side"]
            self.assertEqual(addons[i].get("IsPacte", False), side == "red")
            self.assertEqual(addons[i].get("IsOtan", False), side == "blue")
            self.assertEqual(addons[i].get("SpawnAllegiance", 0), {"blue": 0, "red": 1, "neutral": 3}[side])

    def test_modified_crossings(self):
        from project import template
        from terrain import art_key

        plan = template()
        marks = art_key(plan)
        modified = []
        for kind, ground, cost in (("land", False, 75), ("sea", True, 120), ("coast", True, 125),
                                   ("sea", False, 80), ("coast", False, 90)):
            i = next(i for i, link in enumerate(plan["links"]) if link["kind"] == kind and link["cost"] == 100)
            plan["links"][i].update(ground=ground, cost=cost)
            modified.append((len(plan["zones"]) + i, kind, ground, cost))
        self.assertEqual(marks, art_key(plan))
        arc = ub.Edat(ub.PC / "48574/DataMap.dat")
        stock = ub.Edat(list(ub.SOURCES)[-1])
        scene = next(k for k in arc.entries if ub.OLD.lower() in k and k.endswith("leveldesign.scenario"))
        dev = next(k for k in stock.entries if ub.OLD.lower() in k and "\\dev\\" in k
                   and k.endswith("leveldesignlocalisation.dic"))
        donor = "campdyn_2nd_korean_war"
        image = ub.Edat(ub.DIST / ub.MAP).get(r"output\heightfieldhighdef.tgv_pc")
        field = np.frombuffer(zlib.decompress(image[image.index(b"ZIPO") + 8:]), "<u2")
        with tempfile.TemporaryDirectory() as tmp:
            raw, _ = ub.opening(
                arc.get(scene), Path(tmp), stock.get(dev), arc.get(scene.replace(ub.OLD.lower(), donor)),
                stock.get(dev.replace(ub.OLD.lower(), donor)), field.reshape(3840, 3840), plan,
            )
        db = Scenario(raw).ndf
        for i, kind, ground, cost in modified:
            item = db.read(0)[0]["GameDesignItemList"][i]["ref"]
            link = db.read(db.read(item)[0]["AddOn"]["ref"])[0]
            self.assertTrue(link["Deplacement_Aerien"])
            self.assertEqual(link.get("HasTacticalZone", False), ground or kind != "land")
            self.assertEqual(link.get("Deplacement_Terrestre", False), ground)
            self.assertEqual(link.get("Deplacement_Naval", False), kind == "sea")
            self.assertEqual(link["LinkCost"], cost)

    def test_offshore_airfields(self):
        arc = ub.Edat(ub.DIST / ub.TIER / "NDF_Win.dat")
        key = next(k for k in arc.entries if k.endswith("\\ndfscripting.ndfbin"))
        db = ub.editor(arc.get(key)).template

        def module(i, key):
            ref = dict(db.read(i)[0]["Modules"])[key]
            return db.read(ref["ref"])[0]

        for airfield, aircraft in ((475, 4147), (405, 4147), (719, 734)):
            self.assertEqual(module(airfield, "DynamicCampaignTransformerModule")["TransformerType"], 2)
            tags = module(airfield, "DynamicCampaignRefitModule")["RefitUnitType"]
            self.assertIn(module(aircraft, "TypeUnit")["TagSet"][0], tags)
            self.assertEqual(module(aircraft, "TypeUnit")["MotherCountry"], "US")
        self.assertEqual(module(719, "DynamicCampaignProducerModule")["ProductiblePawnList"],
                         [] if self.plan.get("day0") else [{"ref": 734}])
        transform = module(734, "DynamicCampaignTransformableModule")
        self.assertEqual(transform["TransformationType"], 2)
        infantry = transform["TransformationResult"]["ref"]
        self.assertEqual(module(infantry, "TypeUnit")["MotherCountry"], "US")
        self.assertEqual(module(734, "BattleGroupUnitList"), module(infantry, "BattleGroupUnitList"))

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
        self.assertEqual(set(ids[:, 0]), set(range(len(self.zones) + 1)))
        self.assertEqual(len(np.unique(triangles, axis=0)), ub.u32(k, 104))
        for i, poly in enumerate(self.zones.values(), 1):
            shapes = sh.polygons(triangles[ids[:, 0] == i, :, :2] - OFFSET)
            real = sh.union_all(shapes)
            self.assertTrue(real.covers(sh.point_on_surface(poly)))
            row = list(self.rows.values())[i - 1]
            self.assertTrue(real.covers(sh.Point(row["center"])))
            for x, y, name in [
                (121.84, 20.76, "Batan North"),
                (121.9, 20.59, "TAIWAN SOUTH 2"),
                (121.86, 20.31, "Batan South"),
                (124, 24.4, "Iriomote-Ishigaki"),
                (125.33, 24.77, "Miyako"),
                (121.48, 22.66, "Green Island"),
                (121.51, 22.66, "Green Island"),
                (121.55, 22.66, "TAIWAN EAST"),
                (121.54, 22.04, "Lanyu"),
                (121.54, 22.09, "Lanyu"),
                (121.54, 22.12, "TAIWAN EAST"),
            ]:
                self.assertEqual(real.covers(world(sh.Point(x, y))), list(self.zones)[i - 1] == name)

    def test_localisation(self):
        arc = ub.Edat(ub.DIST / ub.TIER / "ZZ_Win.dat")
        files = [
            k for k in arc.entries if k.endswith(r"campdyn_ub\leveldesignlocalisation.dic") and "deprecated" not in k
        ]
        self.assertGreater(len(files), 1)
        for k in files:
            values = {v.decode("utf-16-le") for v in ub.dictionary(arc.get(k)).values()}
            labels = (
                {"巴丹北岛", "巴丹南岛", "三明", "宫古岛", "西表·石垣", "绿岛", "兰屿", "关岛方向", "夏威夷", "新北东", "新北西", "淡水河口"}
                if "\\tc\\" in k or "\\sc\\" in k
                else {"Batan North", "Batan South", "Sanming", "Miyako", "Iriomote-Ishigaki",
                      "Green Island", "Lanyu", "Guam", "Hawaii"}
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
            from korea_events import descriptors
            rows=descriptors(data)
            phase=self.plan.get("straitStage")==2
            waits=[v["Allegiance"].split(".")[-1] for v in rows.values()
                   if v["type"]=="DescriptorWaitPlayerEndTurn"]
            self.assertCountEqual(waits,["CurrentPlayer"]*2 + (["Otan"]*2 if phase else []))
            rules=rows["IR_1"]
            for name in ("MaxTurn","NoUnit","PointLimit"):
                self.assertEqual(rules["EndGameEnabled_"+name],"False")
            self.assertEqual(rules["EndGameEnabled_VictoryEvent"],str(phase))


if __name__ == "__main__":
    unittest.main()
