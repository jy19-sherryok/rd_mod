"""Read-only validation of the local UB candidate."""

from collections import Counter
import hashlib
import json
import unittest
from unittest.mock import MagicMock, patch
import struct
import zlib
import mmap

import numpy as np
import business as ub
import tactical as t
import battle_export as ex
import battle_preview as preview
import project
import air_contact
import korea_events
import stage_events


class TacticalTests(unittest.TestCase):
    def test_batch_road_limits(self):
        from entry_roads import within_limits

        tail = np.array([0., 0.])
        tip = np.array([100., 0.])
        self.assertTrue(within_limits(tail, tip, np.array([50., 0.]), tip))
        self.assertFalse(within_limits(tail, tip, np.array([50.1, 0.]), tip))
        self.assertTrue(within_limits(tail, tip, np.array([0., 49.]), tip))
        self.assertFalse(within_limits(tail, tip, np.array([0., 49.]), np.array([80., 0.])))
        self.assertFalse(within_limits(tail, tip, tail, -tip))
        self.assertFalse(within_limits(tail, tail, tail, tail))

    def test_land_entry_alignment(self):
        import entry_roads as roads

        area = project.sh.box(1, -100, 300, 300)
        tail, tip = np.array([0., 24.]), np.array([100., 5.])
        for dx in (1, -1):
            net = np.array([[[-200.*dx,0.],[200.*dx,0.]]]), np.array([10.])
            start, end = roads.align(tail, tip, net, area, np.ones(2))
            np.testing.assert_allclose(start, [0., 0.])
            np.testing.assert_allclose(end, [100., 0.])
            self.assertIsNone(roads.align(tail+[0.,2.], tip, net, area, np.ones(2)))
            _, end = roads.align(tail, tip, net, project.sh.box(50,1,110,30), np.ones(2))
            np.testing.assert_allclose(end, tip)

        # Try a slightly misplaced tail on an actual road of each custom coast.
        checked = set()
        for m in t.maps().values():
            if m.get("english") not in roads.SOURCES:
                continue
            seg, widths = roads.network(m["root"], m["english"])
            scale = np.array(t.dimensions(m["root"]))/10000
            delta = seg[:,1]-seg[:,0]
            lengths = np.linalg.norm(delta, axis=1)
            for i in lengths.argsort()[::-1][:60]:
                mid = seg[i].mean(axis=0)
                offset = delta[i,::-1]*[-1,1]/lengths[i]*2.2*widths[i]
                pt = (mid + delta[i]*.35)/scale
                spawn = dict(area="a", kind="ground", tail=((mid+offset)/scale).tolist(), xy=pt.tolist())
                b = dict(map=m["id"], areas=[dict(id="a",polygon=project.sh.Point(pt).buffer(10).exterior.coords)],
                         spawns=[spawn,dict(spawn,kind="air"),dict(spawn,kind="sea")])
                land, air, sea = roads.exported(b)
                self.assertEqual([air, sea], b["spawns"][1:])
                np.testing.assert_allclose(spawn["tail"]*scale, mid+offset)
                if np.linalg.norm(land["tail"]*scale - mid) < .1:
                    checked.add(m["english"])
                    break
        self.assertEqual(checked, set(roads.SOURCES))

    def test_road_heading_uses_the_continuing_route(self):
        import entry_roads as roads

        # Two short, successive 45 degree bends hide a perpendicular approach.
        bent = [[[-20000, 0], [100, 0]], [[100, 0], [200, 100]], [[200, 100], [200, 30000]]]
        straight = [[[-20000, 15], [25000, 15]]]
        start = np.zeros(2)
        tip = np.array([15000., 0.])
        core = tip*2
        area = project.sh.box(1000, -1000, 18000, 1000)
        for reverse in [False, True]:
            seg = np.array(bent+straight, dtype=float)
            if reverse:
                seg = seg[:, ::-1]
            course = roads.RoadCourse(seg)
            self.assertGreater(course.angle(0, start, tip, core), 60)
            road = seg, np.full(len(seg),10.)
            tail, _ = roads.align(start, tip, road, area, np.ones(2), course, core)
            np.testing.assert_allclose(tail, [0,15])
            self.assertIsNone(roads.align(start, tip, road, area, np.ones(2), course, -core))

    def test_reinforcement_arrows(self):
        from copy import deepcopy

        z = deepcopy(next(z for z in self.p["zones"] if z["name"] == "广东"))
        battle = z["battle"]
        m = t.maps()[battle["map"]]
        size = t.dimensions(m["root"])
        self.assertNotEqual(*size)
        polygons = {a["id"]: project.sh.Polygon(a["polygon"]) for a in battle["areas"]}
        seen = set()
        for s in battle["spawns"]:
            if s["kind"] not in project.CORRIDORS:
                continue
            seen.add(s["kind"])
            s["tail"] = next([x, y] for x, y in [(111, 199), (9800, 9100)]
                             if not polygons[s["area"]].covers(project.sh.Point(x, y)))
        self.assertEqual(seen, project.CORRIDORS)
        sc = t.Scenario(ex.design(self.p, z, m)[0])
        rows, visual = preview.layout(self.p, z, sc)
        self.assertTrue(preview.render(m["id"], visual))
        for i, s in enumerate(ex.entry_roads.exported(battle)):
            if "tail" not in s:
                continue
            item = sc.ndf.read(i+1)[0]
            np.testing.assert_allclose(t.entry_tail(item, size), s["tail"], rtol=0, atol=.01)
            np.testing.assert_allclose(np.array(item["Position"][:2])*10000/size, s["xy"], rtol=0, atol=.01)
        entry = next(s for s in battle["spawns"] if "tail" in s)
        entry["tail"] = entry["xy"]
        with self.assertRaisesRegex(ValueError, "重合"):
            project.check_battle(z)

    def test_multiple_central_areas(self):
        from copy import deepcopy

        script = preview.shop_art.inspect(self.tier)[1]
        for path, expected in [
            ("WG3_CampDyn_2KW_1", {"a3": 0, "a4": 1}),
            ("WG3_CampDyn_BP_7", {"a4": 0, "a2": 1, "a0": 2}),
        ]:
            m = next(m for m in t.maps().values() if m["path"] == path)
            battle = dict(map=m["id"], **deepcopy(t.layout(m["id"])))
            self.assertEqual(project.alamo_priorities(battle), expected)
            starts = [s["area"] for s in battle["spawns"] if s["kind"] == "start"]
            z = next(z for z in self.p["zones"]
                     if len(project.battle_links(self.p, z["id"])) == len(starts))
            z = dict(z, battle=battle)
            areas = {a["id"]: a for a in battle["areas"]}
            for aid, edge in zip(starts, project.battle_links(self.p, z["id"]), strict=True):
                areas[aid]["link"] = edge
            sc = t.Scenario(ex.design(self.p, z, m)[0])
            rows, visual = preview.layout(self.p, z, sc)
            self.assertEqual({a["id"]: row["AlamoPriority"]
                              for a, row in zip(battle["areas"], rows, strict=True)
                              if row.get("RoadLink") == "Alamo"}, expected)
            screens = {1: (preview.PREFIX + ex.path(z) + ".png", rows, m["id"], visual)}
            db = ub.editor(preview.bind(script, screens)).template
            ((_, ref),) = db.read(preview.root(db))[0]["ScreenshotDefinitions"]
            saved = db.read(ref["ref"])[0]["ZoneList"]
            self.assertEqual([db.read(v["ref"])[0] for v in saved], rows)
            cores = [s for s in battle["spawns"] if s["kind"] == "alamo"]
            areas[cores[0]["area"]]["link"] = "badLink"
            with self.assertRaisesRegex(ValueError, "战略出口"):
                project.check_battle(z)
            areas[cores[0]["area"]]["link"] = ""
            cores[0]["alamoPriority"] = cores[1]["alamoPriority"]
            with self.assertRaisesRegex(ValueError, "优先值重复"):
                project.check_battle(z)

    def test_facility_clearance(self):
        from copy import deepcopy
        from itertools import combinations

        import day0_board as board

        plan = deepcopy(self.p)
        margins = board.inset_facilities(plan)
        self.assertEqual(plan["sites"], self.p["sites"])
        names = {z["id"]: z["name"] for z in plan["zones"]}
        points = []
        archive = ub.Edat(self.tier / "DataMap.dat")
        scene = t.Scenario(archive.get(r"map\scenario\campdyn_ub\leveldesign.scenario"))
        items = scene.ndf.read(0)[0]["GameDesignItemList"][-len(plan["sites"]):]
        for site, item in zip(plan["sites"], items, strict=True):
            if site["kind"] == "navalRefit":
                continue
            limit = 25500 if names[site["zone"]] == "厦门" else board.BASE
            self.assertGreaterEqual(margins[site["id"]], limit)
            xy = scene.ndf.read(item["ref"])[0]["Position"][:2]
            np.testing.assert_allclose(xy, ex.opening.engine_xy(site["xy"]), rtol=0, atol=1)
            points.append(project.sh.Point(xy))
        self.assertEqual(len(points), 44)
        self.assertTrue(all(a.distance(b) >= board.BASE for a, b in combinations(points, 2)))

    def test_coastal_navigation(self):
        import coastal_paths as cp

        total = Counter()
        # Only the campaign's custom coasts use the rebuilt path tree.
        roots = {m["root"] for z in self.p["zones"] if
                 (m := t.maps()[z["battle"]["map"]])["root"].startswith("map_") and m["terrain"] == "amphibious"}
        self.assertEqual(len(roots), 7)
        for root in roots:
            archive = ub.Edat(t.world_file(root))
            payload = cp.mapinfo.path(archive.get(cp.NAV), 1).payload
            total.update(cp.verify(payload, root, self.p))
            rows, cut, _, _ = cp.unpack(payload)
            offset = struct.unpack_from("<I", payload, 32)[0] + 4
            self.assertEqual(payload[offset:], cp.tree(np.array(rows[:cut-1])[:,:3]))
        self.assertEqual(total["sea-command"], 11)
        self.assertEqual(total["sea-sea"], 19)
        self.assertEqual(total["land-ground"], 14)

    def test_transport_models(self):
        import day0_build
        import port_command

        self.assertEqual(port_command.apply(self.p), {})
        models = Counter(day0_build.port_model(g)["name"] for g in self.p["groups"]
                         if g["nation"] == "CHI" and g["transport"]["mode"] == "sea")
        self.assertEqual(models, {"TYPE 726":62})
        self.assertEqual(day0_build.port_model({"units":[{"unitId":170521,"count":1}]})["name"],"ZUBR")

    @classmethod
    def setUpClass(cls):
        source = ub.WORK / "built-project.json"
        if not source.exists():
            raise unittest.SkipTest("No local candidate")
        cls.p = json.loads(source.read_bytes())
        if not all(z.get("battle") for z in cls.p["zones"]):
            raise unittest.SkipTest("No completed battle plan")
        cls.tier = ub.DIST / ub.TIER

    def test_campaign_launch_list(self):
        arc = ub.Edat(self.tier / "NDF_Win.dat")
        raw = arc.get(ub.MENU)
        menu = ex.verify_battles(raw, self.p["zones"])
        self.assertEqual(ex.register_battles(raw, self.p["zones"]), raw)
        parent, _, packs = ex.campaign_pack(menu)
        by_name = {menu.read(i)[0]["NetworkName"]: menu.read(i)[0] for i in packs[parent]}
        for key in arc.entries:
            if not key.endswith("\\mapinfo.ndfbin"):
                continue
            graph = ub.editor(arc.get(key)).template
            loaded = [graph.read(i)[0] for i in range(len(graph.objects)) if graph.cls(i) == "TMapLoadInfo"]
            for z in self.p["zones"]:
                entry = by_name[ex.path(z)]
                self.assertEqual(bool(entry.get(ex.MIXED)), z["terrain"] == "land", z["name"])
                match, = [r for r in loaded if r["GUID"] == entry["GUID"]]
                self.assertEqual(match["Path"], ex.path(z))
                self.assertEqual(match["MapTypeMask"], 16)
                self.assertEqual(match["RootDatapackName"], t.maps()[z["battle"]["map"]]["root"])

    def test_campaign_battle_filters(self):
        import battle_roster as roster
        import taipei

        arc = ub.Edat(self.tier / "NDF_Win.dat")
        source = ub.Edat(next(iter(ub.SOURCES)))
        roster.check(arc, source)
        member = arc.get(roster.KEY)
        self.assertEqual(roster.patch(member), member)
        tables = ub.editor(member).template.read(1)[0]
        original = ub.editor(source.get(roster.KEY)).template.read(1)[0]
        rules = dict(tables[roster.FILTER])
        self.assertEqual(rules[1], [12, 11, 7])
        self.assertEqual(set(rules[0]), {3, 6, 13, 9, 10, 8, 11, 7, 14, 15})
        self.assertEqual(set(rules[2]), set(rules[0]) | {12})
        for result, pairs in tables[roster.LOSSES]:
            old = dict(dict(original[roster.LOSSES])[result])
            self.assertEqual(dict(pairs), {**old, 14: old[13], 15: old[7]})

        data = ub.Edat(self.tier / "DataMap.dat")
        db = t.Scenario(data.get(roster.SCENE)).ndf
        sectors = [db.read(i)[0] for i in range(len(db.objects)) if "SectorName" in db.read(i)[0]]
        zone = next(v for z, v in zip(self.p["zones"], sectors, strict=True) if z["name"] == "台南")
        self.assertEqual(zone["DeckUnitesType"], 2)
        gfx = ub.editor(arc.get(taipei.GFX)).template

        def visible(unit, rule):
            return all(gfx.read(unit[k])[0]["Factory"] in rule
                       for k in ("unitId", "transportId") if unit.get(k))

        convoy = next(g for g in self.p["groups"] if g["id"] == "d0-CN-GA74-LIFT")
        boats = [u for u in convoy["units"] if u["unitId"] == 20272]
        self.assertEqual([u["count"] for u in boats], [1])
        self.assertEqual([visible(boats[0], rules[n]) for n in (0, 1, 2)], [False, True, True])
        self.assertEqual([sum(u["count"] for u in convoy["units"] if visible(u, rules[n]))
                          for n in (0, 1, 2)], [5, 11, 16])
        for group in self.p["groups"]:
            for unit in group["units"]:
                self.assertTrue(visible(unit, rules[2]), (group["name"], unit["unit"]))

    def test_strategic_deck_upgrade(self):
        archive = ub.Edat(self.tier / "DataMap.dat")
        original = t.Scenario(archive.get(r"map\scenario\campdyn_ub\leveldesign.scenario"))
        db = original.ndf
        sectors = [i for i in range(len(db.objects)) if "SectorName" in db.read(i)[0]]
        # Recreate an old export even after the local candidate has been upgraded.
        # Guam once lacked both fields. Also exercise repair of an explicit wrong value.
        b = ex.opening.Builder(db)
        b.objects = list(db.objects)
        for i, z in zip(sectors, self.p["zones"], strict=True):
            row, spans = db.read(i)
            if z["terrain"] == "sea":
                b.objects[i] = ub.edit(b, i, {"DeckUnitesType": ub.integer(3, 2)})
                continue
            for key in ("DeckUnitesType", "MapGUID"):
                if key in row and (key == "DeckUnitesType" or z["id"] == "zGuam"):
                    start, end = (v - db.object_offsets[i] for v in spans[key])
                    b.objects[i] = b.objects[i][:start - 4] + b.objects[i][end:]
        legacy = bytearray(original.data[:36])
        for part in (original.parts[0], b.emit(), original.parts[2]):
            legacy += ub.integer(len(part)) + part
        legacy[10:26] = hashlib.md5(legacy[:10] + legacy[28:]).digest()
        upgraded, names = ex.strategic(ex.align_scenario(bytes(legacy)), self.p)
        self.assertEqual(ex.strategic(upgraded, self.p), (upgraded, names))
        self.assertEqual(ex.verify_scenario(upgraded), ex.verify_scenario(original.data))
        after = t.Scenario(upgraded)
        self.assertEqual(after.parts[::2], original.parts[::2])
        self.assertEqual(len(db.objects), len(after.ndf.objects))
        counts = Counter()
        for i, z in zip(sectors, self.p["zones"], strict=True):
            expected = dict(db.read(i)[0], DeckUnitesType=2 if z["terrain"] == "land" else 1)
            self.assertEqual(after.ndf.read(i)[0], expected, z["name"])
            self.assertEqual(names[z["id"]], expected["SectorName"])
            counts[expected["DeckUnitesType"]] += 1
        self.assertEqual(counts, {2: 42, 1: 24})
        for i in set(range(len(db.objects))) - set(sectors):
            self.assertEqual(after.ndf.objects[i], db.objects[i])

    def test_opening_deck_types(self):
        stock = ub.Edat(t.SOURCE / "ZZ_Win.dat")
        dev = next(k for k in stock.entries if ub.OLD.lower() in k and "\\dev\\" in k
                   and k.endswith("leveldesignlocalisation.dic"))
        donor = "campdyn_2nd_korean_war"
        base = t.scenario(ub.OLD)
        # Only the strategic descriptors are under test. Keep the drawing,
        # preview and layout output entirely in memory.
        with patch.object(ex.opening, "drawing", return_value=base.parts[0]), \
             patch.object(ex.opening, "preview"):
            raw, _ = ub.opening(base.data, MagicMock(), stock.get(dev), t.scenario(donor).data,
                                stock.get(dev.replace(ub.OLD.lower(), donor)),
                                np.zeros((3840, 3840), dtype="<u2"), self.p)
        ex.verify_scenario(raw)
        q = t.Scenario(raw).ndf
        rows = [q.read(i)[0] for i in range(len(q.objects)) if "SectorName" in q.read(i)[0]]
        for row, z in zip(rows, self.p["zones"], strict=True):
            self.assertEqual(row["DeckUnitesType"], 2 if z["terrain"] == "land" else 1, z["name"])

    def test_battle_screenshots(self):
        data = ub.Edat(self.tier / "DataMap.dat")
        preview.verify(self.tier, self.p, data, redraw=True)
        ndf = ub.Edat(self.tier / "NDF_Win.dat")
        cluster = ndf.get(preview.CLUSTER)
        self.assertEqual(preview.cluster(cluster), cluster)
        outer = ub.Edat(self.tier / "ZZ_4.dat")
        self.assertIn(preview.PACK, outer.entries)
        shared = ub.Edat(t.Buffer(outer.get(preview.shop_art.PACK)))
        self.assertFalse(any(k.startswith(preview.shop_art.PREVIEW_DIR) for k in shared.entries))
        screens = preview.screenshots(self.p, data)
        raw = preview.shop_art.inspect(self.tier)[1]
        self.assertEqual(preview.bind(raw, screens), raw)
        for i, z in enumerate(self.p["zones"], 1):
            name, rows, uid, _ = screens[i]
            self.assertTrue(name.endswith("/" + ex.path(z) + ".png"))
            self.assertEqual(uid, z["battle"]["map"])
            self.assertEqual([v.get("Id", 0) for v in rows], list(range(len(rows))))
            self.assertEqual({a["id"]: row["AlamoPriority"]
                              for a, row in zip(z["battle"]["areas"], rows, strict=True)
                              if row.get("RoadLink") == "Alamo"},
                             project.alamo_priorities(z["battle"]))
            if z["id"] == "z03":
                self.assertEqual(rows[3]["RoadLink"],"Alamo")
                self.assertEqual(screens[i][-1][1][3][2],"核心防区A DMITRI")
            self.assertCountEqual(
                [v["RoadLink"] for v in rows if v.get("RoadLink", "").startswith("Link_")],
                ["Link_" + str(n) for n, _ in project.battle_links(self.p, z["id"]).values()],
            )

    def test_routes(self):
        edges = {r["id"]: r for r in self.p["links"]}
        bindings = Counter()
        for z in self.p["zones"]:
            b = z["battle"]
            m = t.maps()[b["map"]]
            project.check_battle(z)
            self.assertTrue(t.allowed(m, z["name"]))
            self.assertTrue(m.get("conquest"))
            if z["name"] in t.LOCAL_MAPS:
                self.assertEqual(t.LOCAL_MAPS[z["name"]],m["title"])
            self.assertNotIn("近海目标", [a["name"] for a in b["areas"]])
            r = project.battle_links(self.p, z["id"])
            self.assertEqual(set(r), {a["link"] for a in b["areas"] if a["link"]})
            if z["terrain"] == "sea":
                self.assertEqual(m["terrain"], "sea")
            else:
                coast = any(edges[e]["kind"] == "coast" for e in r)
                self.assertEqual(m["terrain"], "amphibious" if coast else "land")
                self.assertEqual(coast, any(s["kind"]=="sea" for s in b["spawns"]), z["name"])
                if any(edges[e]["kind"] == "land" for e in r):
                    self.assertIn("ground", {s["kind"] for s in b["spawns"]}, z["name"])
            for a in b["areas"]:
                if not a["link"]:
                    continue
                bindings[a["link"]] += 1
                kinds = {s["kind"] for s in b["spawns"] if s["area"] == a["id"]}
                marine = z["terrain"] == "sea" or edges[a["link"]]["kind"] == "coast"
                required = {"start", "air", "command"} | ({"sea"} if marine else {"ground", "fob"})
                self.assertTrue(required <= kinds)
                if project.amphibious_edge(edges[a["link"]]):
                    self.assertEqual(z["terrain"], "land")
                    dest = next(q for q in self.p["zones"] if q["id"]==r[a["link"]][1])
                    self.assertEqual(a["name"],f'向{dest["name"]}方向（两栖）')
                    self.assertEqual(kinds,required)
        self.assertEqual(
            bindings, Counter({k: 1 if project.amphibious_edge(v) else 2
                               for k, v in edges.items() if project.has_tactical_link(v)})
        )

    def test_regional_layouts(self):
        import island_entries
        import regional_layouts as regions

        zones = {z["id"]: z for z in self.p["zones"]}
        roots = {k: t.maps()[z["battle"]["map"]]["root"] for k, z in zones.items()}
        for edge in self.p["links"]:
            self.assertNotEqual(roots[edge["a"]], roots[edge["b"]], edge["id"])
        self.assertEqual(
            {zones[k]["name"] for k, r in roots.items() if r == "_3x3_Marine_2"}, regions.ISLETS
        )
        self.assertEqual(
            sorted(Counter(roots[k] for k, z in zones.items() if z["terrain"] == "sea").values()), [4] * 6
        )
        angles, ports = [], set()
        for k, z in zones.items():
            battle = z["battle"]
            scale = np.array(t.dimensions(roots[k])) / 10000
            routes = project.battle_links(self.p, k)
            spawns = ex.entry_roads.exported(battle)
            cores = [s for s in spawns if s["kind"] == "alamo"]
            self.assertIn(len(cores), (1, 2, 3))
            # The strategic bearings were authored around the original
            # cores. The new local road has no strategic counterpart.
            anchor = np.mean([s["xy"] for s in cores if s["area"] != island_entries.AREA], axis=0)
            for s in spawns:
                if s["kind"] == "ground":
                    road = ex.entry_roads.network(roots[k], t.maps()[battle["map"]].get("english"))[0]
                    dist = ex.entry_roads.projections(s["tail"] * scale, road)[1].min()
                    self.assertLess(dist, 0.01, z["name"])
            for a in battle["areas"]:
                if not a["link"]:
                    continue
                n, other = routes[a["link"]]
                markers = {s["kind"]: s for s in spawns if s["area"] == a["id"]}
                if project.CORRIDORS <= markers.keys():
                    ports.add(z["name"])
                    self.assertEqual(zones[other]["terrain"], "land")
                    self.assertEqual(self.p["links"][n - 1]["kind"], "land")
                origin = np.subtract(self.p["links"][n - 1]["xy"], z["center"])
                actual = (markers["start"]["xy"] - anchor) * scale
                angles.append(regions.difference(regions.bearing(actual), regions.bearing(origin)))
        self.assertEqual(ports, set(regions.PORTS) | regions.DEDICATED)
        self.assertLess(max(angles), 50)
        self.assertLess(np.mean(angles), 5)

    def test_coastal_link_flags(self):
        data = ub.Edat(self.tier / "DataMap.dat")
        db = t.Scenario(data.get(r"map\scenario\campdyn_ub\leveldesign.scenario")).ndf
        links = {db.read(i)[0]["Name"]: db.read(i)[0] for i in range(len(db.objects))
                 if db.cls(i).endswith("SectorLink_Wargame")}
        counts = Counter()
        for n, edge in enumerate(self.p["links"], 1):
            row = links[f"Link_{n}"]
            if edge["ground"] or edge["kind"] == "sea":
                continue
            counts[edge["kind"]] += 1
            self.assertEqual(row.get("HasTacticalZone", False), edge["kind"] == "coast")
            self.assertTrue(row["Deplacement_Aerien"])
            self.assertFalse(row.get("Deplacement_Terrestre") or row.get("Deplacement_Naval"))
        self.assertEqual(counts, {"coast": 15, "land": 7})

    def test_native_layout_and_flag_clearance(self):
        data = ub.Edat(self.tier / "DataMap.dat")
        screens = preview.screenshots(self.p, data)
        for i, z in enumerate(self.p["zones"], 1):
            battle = z["battle"]
            old = ex.layout(self.p, z, t.maps()[battle["map"]])
            self.assertNotEqual(battle["areas"], old["areas"], z["name"])
            _, rows, _, (_, drawing) = screens[i]
            boxes = []
            for row, (ring, center, title, _, arrows, _) in zip(rows, drawing, strict=True):
                self.assertEqual(list(center), row["PosOnScreenshot"])
                self.assertTrue(project.sh.Polygon(ring).covers(project.sh.Point(center)))
                if row.get("RoadLink", "").startswith("Link_"):
                    self.assertEqual(len(arrows), sum(row.get(f,False) for f in preview.CORRIDORS.values()))
                _, box = preview.caption(title, center)
                self.assertTrue(project.sh.box(0, 0, preview.SIZE, preview.SIZE).covers(box))
                self.assertTrue(all(box.disjoint(other) for other in boxes), z["name"])
                boxes.append(box)

    def test_actual_corridors(self):
        data = ub.Edat(self.tier / "DataMap.dat")
        maps = t.maps()
        roots = {maps[z["battle"]["map"]]["root"] for z in self.p["zones"]}
        for root in roots:
            with (
                t.world_file(root).open("rb") as f,
                mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as raw,
            ):
                h = ub.Edat(t.Buffer(raw)).get(r"output\heightfieldhighdef.tgv_pc")
            w, height = struct.unpack_from("<II", h, 8)
            field = np.frombuffer(
                zlib.decompressobj().decompress(h[h.index(b"ZIPO") + 8 :]), "<u2"
            ).reshape(height, w)
            for z in self.p["zones"]:
                if maps[z["battle"]["map"]]["root"] != root:
                    continue
                q = ex.Scenario(
                    data.get("map\\scenario\\" + ex.path(z).lower() + "\\leveldesign.scenario")
                ).ndf
                # Read back the projected tails, including the part of the
                # arrow outside the ownership polygon. Check the entire path.
                size = np.asarray(t.dimensions(root))
                battle = z["battle"]
                polygons = {a["id"]: project.sh.Polygon(a["polygon"]) for a in battle["areas"]}
                paths = []
                for i, s in enumerate(ex.entry_roads.exported(battle), 1):
                    if s["kind"] not in project.CORRIDORS:
                        continue
                    item = q.read(i)[0]
                    tip = np.asarray(item["Position"][:2]) * 10000 / size
                    tail = np.asarray(t.entry_tail(item, size))
                    msg = (z["name"], s["id"], s["kind"])
                    np.testing.assert_allclose(tip, s["xy"], rtol=0, atol=0.01)
                    np.testing.assert_allclose(tail, s["tail"], rtol=0, atol=0.01)
                    path = project.sh.LineString([tail, tip])
                    self.assertFalse(any(path.crosses(other) for other in paths), msg)
                    self.assertFalse(
                        any(path.intersects(poly) for aid, poly in polygons.items() if aid != s["area"]),
                        msg,
                    )
                    paths.append(path)
                    if s["kind"] != "air":
                        heights = (
                            ex.sample(root, np.linspace(tail, tip, 300) * size / 10000) * 65535 / 215000
                        )
                        if s["kind"] == "sea":
                            self.assertLess(heights.max(), 2300 if root.startswith("map_") else 9820, msg)
                        else:
                            self.assertGreaterEqual(
                                heights.min(), 2601 if root.startswith("map_") else 9820, msg
                            )
                            scale = size / 10000
                            course = ex.entry_roads.road_course(root, maps[battle["map"]].get("english"))
                            core = ex.entry_roads.core_position(battle, scale)
                            distance = ex.entry_roads.projections(tail * scale, course.segments)[1]
                            self.assertLess(distance.min(), 1, msg)
                            self.assertLessEqual(course.measure(tail*scale, tip*scale, core), 60, msg)
                actual = Counter()
                for r in q.read(0)[0]["GameDesignItemList"]:
                    item = q.read(r["ref"])[0]
                    kind = q.cls(item["AddOn"]["ref"])[17:]
                    if kind not in ("MaritimeCorridor", "ReinforcementLocation", "StartingFOB"):
                        continue
                    actual[t.SPAWNS[kind]] += 1
                    x, y = (np.array(item["Position"][:2]) / t.dimensions(root) * [w, height]).astype(int)
                    self.assertEqual(
                        field[y, x] < (2300 if root.startswith("map_") else 9820),
                        kind == "MaritimeCorridor",
                        (z["name"], kind, x, y, field[y, x]),
                    )
                self.assertEqual(actual, Counter(s["kind"] for s in z["battle"]["spawns"]
                                                 if s["kind"] in ("sea", "ground", "fob")), z["name"])

    def test_contact(self):
        p = self.p
        self.assertTrue(
            all(z["access"] == "redBlocked" for z in p["zones"] if z["name"] in air_contact.MARKERS)
        )
        groups = [air_contact.aircraft(p["groups"], prefix) for prefix in air_contact.PREFIXES]
        self.assertEqual(list(map(len, groups)), [6, 6])
        scenes = ub.Edat(self.tier / "DataMap.dat")
        sc = scenes.get(r"map\scenario\campdyn_ub\leveldesign.scenario")
        guids = stage_events.sector_guids(sc, p)
        arc = ub.Edat(self.tier / "ZZ_Win.dat")
        for key in arc.entries:
            if not key.endswith("effetmap.xyz"):
                continue
            graph = korea_events.descriptors(arc.get(key))
            tags = {
                tuple(r["GUID" + str(i)] for i in range(1, 5)): k
                for k, r in graph.items()
                if "GUID1" in r
            }
            markers = [tags[guids[n]] for n in air_contact.MARKERS]
            conditions = [r for r in graph.values() if r["type"] == "ConditionIsPawnInSector"]
            self.assertLess(len(conditions), 2000)
            self.assertCountEqual(
                [r["Pawn"] for r in conditions if r["Sectors"] == markers], [g[0] for g in groups]
            )
            dead = {r["Pawn"] for r in graph.values() if r["type"] == "ConditionIsPawnDestroyed"}
            self.assertTrue(set(sum(groups, [])) <= dead)


if __name__ == "__main__":
    unittest.main()
