"""Offline checks with temporary workspace files, no writes to installed games."""

import copy
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from campaign_editor import encode, save, server
from project import check, cut, lookup, merge, sh, shape, template, legacy_template, add_link


def rule(key):
    return dict(
        id=key,
        name="支线",
        side="red",
        zone="z02",
        turn=3,
        threshold=0,
        when="control",
        requires="",
        flag="",
        setFlag="",
        watch="",
        notes="",
    )


class ProjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = json.loads(encode(legacy_template()))

    def setUp(self):
        self.doc = copy.deepcopy(self.base)

    def test_tactical_exits_follow_links(self):
        from project import battle_links, has_tactical_link

        plan = template()
        exits = battle_links(plan, "z25")
        self.assertEqual({zone for i, zone in exits.values()}, {"z18", "zab6c1cc359", "z5785408646", "z7a7e1e4542"})
        self.assertFalse(battle_links(plan, "z56"))
        for key, (index, other) in exits.items():
            self.assertEqual(battle_links(plan, other)[key], (index, "z25"))
            plan["links"][index - 1]["ground"] = False
        self.assertFalse(battle_links(plan, "z25"))
        coast = next(r for r in plan["links"] if r["kind"] == "coast")
        coast["ground"] = False
        self.assertTrue(has_tactical_link(coast))
        for end in ("a", "b"):
            key = coast[end]
            self.assertEqual(coast["id"] in battle_links(plan, key), lookup(plan, "zones")[key]["terrain"] == "land")
        sea = next(r for r in plan["links"] if r["kind"] == "sea")
        sea["ground"] = False
        self.assertIn(sea["id"], battle_links(plan, sea["a"]))
        plan["links"].reverse()
        self.assertEqual(battle_links(plan, sea["b"])[sea["id"]][1], sea["a"])

    def test_retire_only_sea_side_amphibious_sectors(self):
        from project import battle_links, remove_amphibious_areas

        def sector(zone, terrain):
            # Both ends deliberately reuse the same local object identifiers.
            areas = [dict(id=key, link=link) for key, link in
                     (("a0", "viaAir"), ("a1", "viaPort"), ("a2", ""))]
            spawns = [dict(area="a0", kind=k) for k in ("start", "command", "sea", "air")]
            spawns.extend([dict(area="a1", kind="start"), dict(area="a2", kind="alamo")])
            return dict(id=zone, terrain=terrain, battle=dict(areas=areas, spawns=spawns))

        plan = dict(
            zones=[sector("offshore", "sea"), sector("island", "land"), dict(id="port", terrain="land")],
            links=[dict(id="viaAir", a="offshore", b="island", kind="coast", ground=False),
                   dict(id="viaPort", a="port", b="offshore", kind="coast", ground=True)],
        )
        expected = copy.deepcopy(plan)
        battle = expected["zones"][0]["battle"]
        del battle["areas"][0]
        del battle["spawns"][:4]
        self.assertEqual(remove_amphibious_areas(plan), 1)
        self.assertEqual(remove_amphibious_areas(plan), 0)
        self.assertEqual(plan, expected)
        self.assertEqual(battle_links(plan, "offshore"), {"viaPort": (2, "port")})
        self.assertEqual(battle_links(plan, "island"), {"viaAir": (1, "offshore")})

    def test_clear_central_corridors_once(self):
        from project import clear_central_corridors
        from copy import deepcopy

        markers = [dict(area="core", kind=k) for k in ("alamo","command","fob","ground","air","sea")]
        markers.append(dict(area="port", kind="sea"))
        plan = dict(zones=[dict(id=k, battle=dict(spawns=deepcopy(markers))) for k in ("island","sea","port")],
                    links=[dict(a="sea", b="port", kind="coast", ground=True),
                           dict(a="island", b="sea", kind="coast", ground=False)])
        removed = clear_central_corridors(plan)
        self.assertEqual(removed, {"sea": markers[3:6], "port": markers[3:6]})
        self.assertEqual(plan["zones"][0]["battle"]["spawns"], markers)
        self.assertEqual(plan["zones"][1]["battle"]["spawns"], markers[:3]+markers[6:])
        self.assertFalse(clear_central_corridors(plan))

    def test_tactical_region_validation(self):
        from project import check_battle

        area = dict(id="a", name="区域", polygon=[[5,5],[5,50],[50,50],[50,5]], points=3, link="l1")
        point = dict(id="p", area="a", kind="start", angle=120, xy=[25,25])
        battle = dict(map="8e66c881-c7b4-4a0d-898f-07e2f2a83684", areas=[area], spawns=[point])
        zone = self.doc["zones"][0]
        zone["battle"] = battle
        self.assertEqual(check(json.loads(encode(self.doc)))["zones"][0]["battle"], battle)
        for key, value in [
            ("areas", [dict(area, points=-1)]),
            ("areas", [dict(area, polygon=[[5,5],[50,50],[5,50],[50,5]])]),
            ("areas", [area, dict(area, id="b", link="")]),
            ("areas", [area, dict(area, id="b", polygon=[[80,80],[80,90],[90,90]])]),
            ("spawns", [dict(point, xy=[400,400])]),
            ("spawns", [dict(point, area="missing")]),
            ("spawns", [dict(point, angle=360)]),
        ]:
            with self.assertRaises(ValueError):
                check_battle({"battle": {**battle, key: value}})

    def test_main_island_coast(self):
        from project import border

        plan = template()
        zones = lookup(plan, "zones")
        areas = {k: shape(z["geometry"]) for k, z in zones.items()}
        dry = sh.union_all([areas[k] for k, z in zones.items() if z["terrain"] == "land"])
        island = next(p for p in sh.get_parts(dry) if p.contains(sh.Point(zones["z25"]["center"])))
        limit = border(areas["zab6c1cc359"], areas["z3458424cc2"]).length
        self.assertAlmostEqual(limit, 38850.69, delta=0.01)
        ground = air = skipped = 0
        for k, z in zones.items():
            if z["terrain"] != "land" or not island.contains(sh.Point(z["center"])):
                continue
            for q, water in zones.items():
                if water["terrain"] != "sea":
                    continue
                length = border(areas[k], areas[q]).length
                links = [link for link in plan["links"] if {link["a"], link["b"]} == {k, q}]
                self.assertEqual(len(links), int(length > limit), (z["name"], water["name"]))
                if links:
                    self.assertEqual(links[0]["kind"], "coast")
                    if links[0]["ground"]:
                        ground += 1
                    else:
                        air += 1
                elif length > 1:
                    skipped += 1
        self.assertEqual((ground, air, skipped), (8, 10, 6))
        self.assertEqual(areas["z10"].geom_type, "Polygon")
        self.assertTrue(areas["za0f4d79618"].contains(sh.Point(3808020, 4627500)))
        self.assertTrue(areas["z7ebf119feb"].contains(sh.Point(3852000, 4577000)))

    def test_formation_templates(self):
        d = self.doc
        g = d["groups"][0]
        for key in ("minUnitPoints", "canSurviveWithoutUC", "appearance"):
            del g[key]
        del d["formationTemplates"]
        check(d)
        self.assertIsNone(g["canSurviveWithoutUC"])
        g.update(minUnitPoints=0, canSurviveWithoutUC=False, appearance=dict(kind="unit", id=18881, name="步兵"),
                 units=[dict(unit="步兵 ＋ 载具", unitId=18881, transportId=20160, count=2, level=1)])
        preset = {k: v for k, v in g.items() if k not in ("zone", "ai", "arrival")}
        preset.update(id="tpl1", name="空突", canSurviveWithoutUC=True,
                      visionRange=-1, defaultVisibilityLevel=2)
        d["formationTemplates"].append(preset)
        restored = check(json.loads(encode(d)))
        self.assertEqual(restored["formationTemplates"], [preset])
        self.assertIs(restored["groups"][0]["canSurviveWithoutUC"], False)
        for change in (dict(visionRange=-2), dict(visionRange=True), dict(defaultVisibilityLevel=-1),
                       dict(minUnitPoints=-1), dict(canSurviveWithoutUC=1), dict(appearance={"kind": "unit"}),
                       dict(minUnitPercent=101), dict(minUnitPercent=True), dict(survivalBase="typo"),
                       dict(units=[dict(unit="步兵", transportId=20160, count=1, level=0)]),
                       dict(zone="z10"), dict(transport=dict(preset["transport"], returnGroup="g95"))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check(dict(d, formationTemplates=[dict(preset, **change)]))
        with self.assertRaisesRegex(ValueError, "名称重复"):
            check(dict(d, formationTemplates=[preset, dict(preset, id="tpl2")]))

    def test_hawaii_semicircle(self):
        from eastern import WIDTH

        base = shape(lookup(template(), "zones")["z56"]["geometry"])
        west, top, east, bottom = base.bounds
        self.assertAlmostEqual(east, WIDTH)
        self.assertAlmostEqual(east - west, (bottom - top) / 2)
        centre = sh.Point(east, (top + bottom) / 2)
        for point in base.exterior.coords:
            self.assertAlmostEqual(centre.distance(sh.Point(point)), east - west)
        self.assertTrue(base.covers(sh.LineString([(east, top), (east, bottom)])))

    def test_guam_airfield(self):
        from pacific import guam_airfield

        plan = template()
        before = encode(plan)
        guam_airfield(plan)
        self.assertEqual(encode(plan), before)
        zones = lookup(plan, "zones")
        base = shape(zones["zGuam"]["geometry"])
        x, y = plan["worldWidth"], plan["world"]
        self.assertTrue(base.covers(sh.Point(x, y)))
        self.assertAlmostEqual(base.area / shape(zones["z56"]["geometry"]).area, 1, places=3)
        radius = x - base.bounds[0]
        for pt in list(base.exterior.coords)[1:-1]:
            self.assertAlmostEqual(sh.Point(x, y).distance(sh.Point(pt)), radius)
        self.assertFalse(any("zGuam" in (link["a"], link["b"]) for link in plan["links"]))
        sites = lookup(plan, "sites")
        self.assertEqual(sites["sGuamAirfield"]["zone"], "zGuam")
        self.assertEqual(sites["sGuam"]["kind"], "seaAirport")
        self.assertEqual(sites["sGuam"]["zone"], "z0d0ea9c646")

    def test_roundtrip(self):
        d = self.doc
        d["groups"][0]["units"] = [dict(unit="测试单位", count=2, level=3)]
        d["shop"] = [
            dict(
                id="shop1",
                name="后续增援",
                group="g152",
                price=15,
                stock=1,
                category="增援",
                division="甲",
                country="",
                turn=0,
                slot=1,
                order=1,
                zone="z02",
                state="locked",
            )
        ]
        d["objectives"] = [dict(**rule("mission"), kind="side", result="points", reward=5, parent="")]
        e = dict(
            **rule("event"),
            action="unlock",
            offer="shop1",
            order=2,
            points=0,
            target="z02",
            group="",
        )
        e.update(when="complete", requires="mission")
        d["events"].append(e)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "plan.json"
            first = save(p, d, "")
            self.assertEqual(json.loads(p.read_bytes()), d)
            d["shop"][0]["price"] = 20
            save(p, d, first)
            with self.assertRaises(ValueError):
                save(p, self.base, first)
            self.assertEqual(
                json.loads(p.with_suffix(".bak.json").read_bytes())["shop"][0]["price"],
                15,
            )
            self.assertEqual(json.loads(p.read_bytes()), d)
        d["shop"].clear()
        with self.assertRaises(ValueError):
            check(d)

    def test_legacy_world(self):
        d = self.doc
        d["groups"][1]["ai"]["targets"] = [dict(kind="zone", ref="z30")]
        d["zones"][0].update(side="neutral", score=17)
        expected = copy.deepcopy(d)

        def shrink(coords):
            return [shrink(x) for x in coords] if isinstance(coords, list) else coords / 4

        d["world"] = 1966080
        for z in d["zones"]:
            z["geometry"]["coordinates"] = shrink(z["geometry"]["coordinates"])
            z["center"] = shrink(z["center"])
        for obj in d["links"] + d["sites"]:
            obj["xy"] = shrink(obj["xy"])
        self.assertEqual(json.loads(encode(check(d))), expected)
        self.assertEqual(json.loads(encode(check(d))), expected)
        d["world"] = 123
        with self.assertRaisesRegex(ValueError, "尺寸"):
            check(d)

    def test_cut_merge(self):
        d = self.doc
        poly = shape(lookup(d, "zones")["z02"]["geometry"])
        i = cut(d, "z02", [[1500000, 1250000], [1500000, 1800000]])
        self.assertEqual(len(check(d)["zones"]), 43)
        add_link(d, "z02", i, [1500000, 1500000])
        self.assertEqual(len(check(d)["links"]), 36)
        lookup(d, "zones")[i]["score"] = 15
        d["groups"][0]["zone"] = i
        merge(d, "z02", i)
        self.assertEqual(len(check(d)["links"]), 35)
        self.assertEqual(d["groups"][0]["zone"], "z02")
        z = lookup(d, "zones")["z02"]
        self.assertEqual(z["score"], 15)
        self.assertLess(sh.symmetric_difference(poly, shape(z["geometry"])).area, 1)

    def test_link_defaults_and_limits(self):
        d = json.loads(encode(template()))
        for link in d["links"]:
            del link["ground"], link["cost"]
        for link in check(d)["links"]:
            self.assertEqual(link["ground"], link["kind"] == "land")
            self.assertEqual(link["cost"], 100)
        old = {link["kind"]: link for link in d["links"]}
        for kind in ("land", "coast", "sea"):
            base = old[kind]
            add_link(d, base["a"], base["b"], base["xy"])
            link = d["links"][-1]
            self.assertTrue(link["ground"])
            self.assertEqual(link["cost"], 100)
            link.update(ground=False, cost=75)
            self.assertEqual(check(json.loads(encode(d)))["links"][-1], link)
        for key, value in (("cost", 0), ("cost", True), ("cost", 3.5),
                           ("cost", 2147483648), ("ground", 1)):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                check({**d, "links": [{**link, key: value}]})

    def test_okinawa(self):
        from eastern import WIDTH, WORLD, coastlines, envelope, world

        d = template()
        island = shape(lookup(d, "zones")["z20"]["geometry"])
        raw = coastlines()[0]["z20"]
        expected = world(envelope(raw)) & sh.box(0, 0, WIDTH, WORLD)
        self.assertLess(island.symmetric_difference(expected).area, 1)
        self.assertGreater(island.area, 1.4 * world(raw).area)
        self.assertLess(((island - world(raw)) - shape(d["islandWater"])).area, 1)
        self.assertEqual(sum("z20" in (r["a"], r["b"]) for r in d["links"]), 3)

    def test_sea(self):
        self.doc["zones"][28]["access"] = "closed"
        d = self.doc
        add_link(d, "z29", "z30", [4000000, 3000000])
        self.assertEqual(check(d)["links"][-1]["kind"], "sea")
        merge(d, "z29", "z30")
        self.assertEqual(lookup(d, "zones")["z29"]["access"], "closed")
        self.assertEqual(len(check(d)["zones"]), 41)
        with self.assertRaises(ValueError):
            merge(d, "z29", "z01")
        with self.assertRaises(ValueError):
            add_link(d, "z02", "z15", [1, 1])

    def test_ai_legacy_and_merge(self):
        d = self.doc
        for g in d["groups"]:
            del g["ai"]
        check(d)
        red, blue = d["groups"]
        self.assertEqual(red["ai"], dict(mode=None, targets=[], purchases=[]))
        blue["ai"].update(
            mode=1,
            targets=[
                dict(kind="zone", ref="z29"),
                dict(kind="zone", ref="z30"),
                dict(kind="follow", ref=red["id"]),
            ],
            purchases=[dict(turn=0, zones=["z30", "z29", "z31"]), dict(turn=4, zones=["z30"])],
        )
        merge(d, "z29", "z30")
        loaded = check(json.loads(encode(d)))["groups"][1]["ai"]
        self.assertEqual(loaded["mode"], 1)
        self.assertEqual([t["ref"] for t in loaded["targets"]], ["z29", "z29", red["id"]])
        self.assertEqual(
            loaded["purchases"], [dict(turn=0, zones=["z29", "z31"]), dict(turn=4, zones=["z29"])]
        )
        self.assertEqual(red["ai"]["targets"], [])

    def test_ai_invalid(self):
        g = self.doc["groups"][1]
        for change in [
            dict(mode=-1),
            dict(mode=True),
            dict(targets=[dict(kind="zone", ref="g95")]),
            dict(targets=[dict(kind="follow", ref=g["id"])]),
            dict(targets=[dict(kind="follow", ref="absent")]),
            dict(targets=[dict(kind="other", ref="z02")]),
            dict(purchases=[dict(turn=2, zones=[])]),
            dict(purchases=[dict(turn=2, zones=["z01", "z01"])]),
            dict(purchases=[dict(turn=2, zones=["missing"])]),
            dict(purchases=[dict(turn=-1, zones=["z01"])]),
        ]:
            g["ai"] = dict(mode=None, targets=[], purchases=[]) | change
            with self.subTest(change=change), self.assertRaises(ValueError):
                check(self.doc)

    def test_access_and_stats(self):
        d = self.doc
        z = d["zones"][1]
        g = d["groups"][0]
        self.assertEqual((g["morale"], g["maxAP"], g["cohesion"]), (5, 3, None))
        z["access"] = "blueBlocked"
        g.update(category="transportPlane", ap=0, cohesion=3)
        new = cut(d, z["id"], [[1500000, 1250000], [1500000, 1800000]])
        saved = check(json.loads(encode(d)))
        self.assertEqual(lookup(saved, "zones")[new]["access"], "blueBlocked")
        self.assertEqual(saved["groups"][0]["ap"], 0)
        g["ap"] = 4
        with self.assertRaisesRegex(ValueError, "行动力"):
            check(d)

    def test_neutral_ownership(self):
        d = self.doc
        zones = lookup(d, "zones")
        zones["z02"].update(side="neutral", access="blueBlocked")
        zones["z29"]["side"] = "neutral"
        new = cut(d, "z02", [[1500000, 1250000], [1500000, 1800000]])
        merge(d, "z29", "z30")
        restored = lookup(check(json.loads(encode(d))), "zones")
        for key in ("z02", "z29", new):
            self.assertEqual(restored[key]["side"], "neutral")
        self.assertEqual(restored[new]["access"], "blueBlocked")
        d["groups"][0]["side"] = "neutral"
        with self.assertRaisesRegex(ValueError, "编制"):
            check(d)

    def test_bad_refs(self):
        t = self.doc["groups"][0]["transport"]
        t.update(mode="sea", initial="loaded", loadCost=1, unloadCost=0, loadAP="yes", returnGroup="g95")
        with self.assertRaisesRegex(ValueError, "同阵营"):
            check(self.doc)
        t["returnGroup"] = ""
        self.assertEqual(check(json.loads(encode(self.doc)))["groups"][0]["transport"], t)

    def test_cycle_and_sites(self):
        d = self.doc
        d["objectives"] = [
            dict(**rule(k), kind="side", parent="", result="none", reward=0) for k in ["m1", "m2"]
        ]
        d["objectives"][0]["parent"] = "m2"
        d["objectives"][1].update(when="complete", requires="m1")
        with self.assertRaisesRegex(ValueError, "循环"):
            check(d)
        d["objectives"].clear()
        d["sites"][0]["zone"] = "z03"
        with self.assertRaises(ValueError):
            check(d)

    def test_http(self):
        self.doc = json.loads(encode(template()))
        with (
            tempfile.TemporaryDirectory() as tmp,
            server(path=Path(tmp) / "plan.json") as http,
        ):
            t = threading.Thread(target=http.serve_forever, daemon=True)
            t.start()
            try:
                origin = f"http://127.0.0.1:{http.server_port}"

                def send(url, payload, site=origin):
                    req = Request(
                        origin + url,
                        encode(payload),
                        {"Content-Type": "application/json", "Origin": site},
                    )
                    with urlopen(req, timeout=5) as r:
                        return json.load(r)

                with urlopen(origin + "/open", timeout=5) as r:
                    data = json.load(r)
                self.assertEqual(data["project"], self.doc)
                self.doc["groups"][1]["ai"].update(
                    mode=0,
                    targets=[dict(kind="zone", ref="z02")],
                    purchases=[dict(turn=1, zones=["z02"])],
                )
                payload = dict(project=self.doc, revision="")
                with self.assertRaises(HTTPError) as error:
                    # Rejected before reading a body. Avoid a reset with data still in flight.
                    send("/save", {}, "https://example.org")
                self.assertEqual(error.exception.code, 403)
                self.assertTrue(send("/save", payload)["revision"])
                with urlopen(origin + "/open", timeout=5) as r:
                    self.assertEqual(json.load(r)["project"], self.doc)
            finally:
                http.shutdown()
                t.join()


if __name__ == "__main__":
    unittest.main()
