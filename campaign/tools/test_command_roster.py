"""Editor-only tests. No game installation, campaign build or live project writes."""
import copy
import csv
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from command_roster import STORY, install, read_designs
from project import check, check_hierarchy, template


class CommandRosterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nodes = read_designs()
        cls.by_id = {p["id"]: p for p in cls.nodes}

    def test_fleet_supply(self):
        from fleet_supply import equip
        types = {"CHI": 20272, "US": 20270, "JAP": 20270}
        for g in self.nodes:
            if g["category"] != "fleet":
                continue
            rows = [(r["unitId"], r["count"]) for r in g["units"] if r["unitId"] in types.values()]
            expected = [] if g["virtual"] or g["nation"] not in types else [(types[g["nation"]], 3)]
            self.assertEqual(rows, expected, g["id"])
        plan = {"formationTemplates": copy.deepcopy(self.nodes), "groups": []}
        for nation in types:
            fleet = next(g for g in self.nodes if g["category"] == "fleet" and
                         not g["virtual"] and g["nation"] == nation)
            plan["groups"].extend([copy.deepcopy(fleet), copy.deepcopy(fleet)])
        for copy_ in plan["groups"]:
            copy_["units"].pop()
        self.assertEqual(equip(plan), {"formationTemplates": 0, "groups": 6})
        self.assertFalse(any(equip(plan).values()))

    def test_sea_escorts(self):
        from sea_escorts import allocations, equip

        commands = {139389, 139408, 151767, 151871, 156029}
        plan = {"formationTemplates": copy.deepcopy(self.nodes), "groups": []}
        for t in self.nodes:
            g = dict(copy.deepcopy(t), origin=t["id"])
            if g["category"] == "ground" and g["parentId"] != "US-AB82":
                g["transport"]["mode"] = "sea"
            copies = 1
            if t["parentId"] == "US-SBCT" and t["id"] != "US-SBCT-REC":
                copies = 2
            if t["id"] in ("US-AD1-B2", "US-AD1-B3", "US-AD1-ART"):
                copies = 3
            plan["groups"].extend(copy.deepcopy(g) for _ in range(copies))
        expected = copy.deepcopy(plan)
        templates = {t["id"]: t for t in plan["formationTemplates"]}
        for g, row in allocations(plan):
            if g["category"] == "swim":  # The six original landing convoys already have command hulls.
                self.assertTrue(any(u["unitId"] in commands for u in g["units"]))
                continue
            self.assertEqual(g["units"].count(row), 1, g["id"])
            g["units"].remove(row)
            units = templates[g["origin"]]["units"]
            if row in units:
                units.remove(row)
        counts = {"TYPE 056A": 62, "LEGEND": 33, "TYPE 054B": 7, "LCS INDEPENDENCE": 6}
        self.assertEqual(equip(plan, commands), {"formationTemplates": counts, "groups": dict(counts, LEGEND=45)})
        self.assertFalse(any(equip(plan, commands).values()))
        self.assertEqual(plan, expected)
        # Preserve larger non-command stocks. The additional escort is one separate row.
        group = next(g for g in plan["groups"] if g["id"] == "CN-B2")
        group["units"][-1]["count"] = 3
        self.assertEqual(equip(plan, commands)["groups"], {"TYPE 056A": 1})
        self.assertFalse(any(equip(plan, commands).values()))
        self.assertEqual([u["count"] for u in group["units"] if u["unitId"] == 139426], [3, 1])

    def test_hierarchy(self):
        with (STORY / "strait_formations_2030.csv").open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                if (row["编号"].startswith("TW-") and row["军兵种"] in
                        ("陆军", "海军陆战队", "后备", "宪兵", "防空")) or row["上级或参考体系"] in {
                            f"第{n}集团军" for n in (71, 72, 73, 74, 82)}:
                    self.assertIn(row["编号"], self.by_id)
        self.assertEqual(Counter(p["nation"] for p in self.nodes if not p["virtual"]),
                         {"US": 138, "CHI": 177, "TW": 149, "JAP": 8})
        for p in self.nodes:
            self.assertEqual(p["virtual"], not p["units"])
            if p["parentId"] == "US-MD1":
                self.assertFalse(p["virtual"])
            if p["parentId"].startswith("US-AF"):
                self.assertFalse(any(u["unit"].startswith(("F-35B", "F-35C", "F/A-18", "EA-18"))
                                     for u in p["units"]))
        for key in ("TW-ART21", "TW-ART43", "TW-ART58"):
            self.assertEqual({p["id"] for p in self.nodes if p["parentId"] == key},
                             {key + suffix for suffix in ("-GUN", "-MLRS", "-AA")})
        self.assertEqual(self.by_id["TW-AA791"]["parentId"], "TW-AIRDEF")
        self.assertEqual(self.by_id["TW-UAS6"]["parentId"], "TW-C6")

    def test_taiwan_support(self):
        battalions = [p for p in self.nodes if p["nation"] == "TW" and p["id"].endswith("-CAB")]
        self.assertEqual(len(battalions), 7)
        for p in battalions:
            self.assertEqual(p["visionRange"], 1)
            ids = {u["unitId"] for u in p["units"]}
            self.assertTrue({157038, 156937} <= ids)  # Scouts and Stingers
            self.assertTrue(ids & {157786, 157822})  # CM-22 or CM-23
            self.assertEqual(self.by_id[p["parentId"] + "-GUN"]["parentId"], p["parentId"])
        for corps, artillery in [(6, 21), (10, 58), (8, 43)]:
            for key in [f"TW-ART{artillery}", f"TW-RC{corps}", f"TW-UAS{corps}"]:
                self.assertEqual(self.by_id[key]["parentId"], f"TW-C{corps}")
            for key in [f"TW-RC{corps}", f"TW-UAS{corps}"]:
                self.assertEqual(self.by_id[key]["visionRange"], 1)
        for p in self.nodes:
            if p["nation"] != "TW":
                continue
            ids = {u["unitId"] for u in p["units"]}
            if ids & {158333, 158362, 158406}:
                self.assertEqual(p["parentId"], "TW-AIRDEF")
            if ids & {158157, 158113, 158069}:
                self.assertIn(p["parentId"], {"TW-ART21", "TW-ART58", "TW-ART43"})

    def test_inventory(self):
        rows = [u for p in self.nodes if p["parentId"] == "US-MD1" for u in p["units"]]
        self.assertEqual(sum(u["count"] for u in rows), 207)
        self.assertEqual(sum(u["count"] for u in rows if u["transportId"]), 99)
        self.assertEqual(sum(u["count"] for u in rows if u["unitId"] == 19389), 8)
        self.assertEqual([(p["id"], u["count"]) for p in self.nodes for u in p["units"]
                          if u["unitId"] == 160037], [("US-AD1-B3", 24)])
        self.assertFalse(any(p["plannedUnits"] for p in self.nodes))
        self.assertEqual([(p["id"], u["count"]) for p in self.nodes for u in p["units"]
                          if u["unitId"] == 170621], [("US-FW3", 2)])
        for uid, count, ride in [(170521, 4, None), (170345, 3, None), (170479, 2, 170474)]:
            actual = [u for p in self.nodes for u in p["units"] if u["unitId"] == uid]
            self.assertEqual(sum(u["count"] for u in actual), count)
            self.assertEqual({u["transportId"] for u in actual}, {ride})

    def test_scouting(self):
        for n in (71, 72, 73, 74, 82):
            root = f"CN-GA{n}"
            for tag in ("-REC", "-SUP"):
                self.assertEqual(self.by_id[root + tag]["parentId"], root)
            self.assertEqual(self.by_id[root + "-REC"]["defaultVisibilityLevel"], 0)
            self.assertEqual(self.by_id[root + "-SUP"]["visionRange"], int(n == 73))
        for key, vision, visibility in (
            ("CN-U1", 3, 0), ("US-AF-AEW", 3, 1), ("TW-W6-AEW", 3, 1),
            ("CN-CVA2-AEW", 3, 1), ("US-CVW5-VAW", 3, 1), ("US-FW3", 1, 0),
            ("CN-AF77", 3, 1),
            ("CN-LHD76", 1, 1), ("US-CSG1", 1, 2), ("US-MD3-LIFT", 1, 1),
            ("US-SOFN-NS1", 1, 0), ("CN-AH71", 2, 0)):
            p = self.by_id[key]
            self.assertEqual((p["visionRange"], p["defaultVisibilityLevel"]), (vision, visibility), key)
        self.assertEqual(sum(p["defaultVisibilityLevel"] == 2 for p in self.nodes), 10)

    def test_airborne_corps(self):
        corps = self.by_id["CN-AB"]
        self.assertTrue(corps["virtual"])
        leaves = {p["id"][6:]: p for p in self.nodes if p["parentId"] == corps["id"]}
        self.assertEqual(set(leaves), {"127", "128", "130", "131", "133", "134", "SOF", "LS"})
        added = {"127": 37, "128": 41, "130": 0, "131": 37, "133": 43, "134": 16, "SOF": 17, "LS": 5}
        planes = {"130": (0, 0, 0), "134": (2, 1, 1), "SOF": (0, 1, 1), "LS": (0, 0, 0)}

        def stock(key):
            return {u["unitId"]: u["count"] for u in leaves[key]["units"]}
        for key, p in leaves.items():
            self.assertEqual(p["nation"], "CHI")
            self.assertEqual(p["defaultVisibilityLevel"], int(key not in ("SOF", "LS")))
            self.assertEqual(p["visionRange"], 2 if key == "130" else 1)
            self.assertEqual(p["transport"]["mode"], "none" if key == "130" else "air")
            transports = tuple(stock(key).get(i, 0) for i in (135290, 172696, 172706))
            self.assertEqual(transports, planes.get(key, (1, 1, 1)))
            self.assertNotIn(172850, stock(key))
            copies = [u for u in p["units"] if "[Airborne]" in u["unit"]]
            self.assertEqual(sum(u["count"] for u in copies), added[key])
            # ZBD-03 and its fixed-ride team already have independent airborne cards.
            originals = [u for u in p["units"] if u["unitId"] < 162605 and
                         u["unitId"] not in (135290, 138856, 139048, 140693, 135479) and
                         u["transportId"] not in (138856, 135407, 135505, 140761, 140645)]
            for ground, air in zip(originals, copies, strict=True):
                for field in ("transportId", "count", "level"):
                    self.assertEqual(ground[field], air[field])
            self.assertFalse(set(stock(key)) & {155914, 155955, 172532, 172542})
        self.assertGreater(stock("127")[135585], stock("128")[135585])
        self.assertTrue({135706, 139587} <= set(stock("128")))
        self.assertEqual(leaves["130"]["category"], "helicopter")
        self.assertTrue({135407, 135505} <= {u["transportId"] for u in leaves["130"]["units"]})
        self.assertTrue({135859, 138564, 162618} <= set(stock("131")))
        self.assertTrue({138898, 138877} <= {u["transportId"] for u in leaves["133"]["units"]})
        mech = stock("134")
        self.assertEqual(mech[135585], mech[162647])
        self.assertEqual(mech[138856], mech[162633])
        self.assertIn(140415, mech)
        elite = [(key, u["count"]) for key, p in leaves.items() for u in p["units"]
                 if u["unitId"] == 135898 and u["level"] == 4]
        self.assertEqual(elite, [("LS", 3)])
        self.assertEqual(sum(u["count"] for p in leaves.values() for u in p["units"]), 510)

    def test_lift(self):
        planes = {155914,155955,159367,135290,172532,172542,172696,172706}
        self.assertFalse(any(g["units"] and all(u["unitId"] in planes for u in g["units"])
                             for g in self.nodes))
        for n in (1,2,3):
            units = self.by_id[f"US-AB82-B{n}"]["units"]
            self.assertEqual({u["unitId"]:u["count"] for u in units[8:12]},
                             {172532:1,155955:2,155914:3,172542:2})
            for ground, air in zip(units[:8],units[12:],strict=True):
                self.assertNotEqual(ground["unitId"],air["unitId"])
                self.assertIn("[Airborne]",air["unit"])
                for k in ("level","count","transportId"):
                    self.assertEqual(ground[k],air[k])
        self.assertEqual({g['id'] for g in self.nodes
                          if any(u['unitId'] in (162777,170479,156029) for u in g['units'])},
                         {f"CN-GA{n}-LIFT" for n in range(71,75)}|{"US-MD1-LPD","US-MD3-LIFT"})

    def test_swim_convoys(self):
        carriers = {p["id"] for p in self.nodes if any(u["unitId"] in (162777, 170479) for u in p["units"])}
        self.assertEqual(carriers, {f"CN-GA{n}-LIFT" for n in range(71, 75)})
        for key in carriers:
            p = self.by_id[key]
            self.assertEqual((p["category"], p["transport"]["mode"]), ("swim", "none"))
            self.assertTrue({135268, 135731, 141204, 141146, 162777} <= {u["unitId"] for u in p["units"]})
            self.assertEqual(p["parentId"], key[:-5])
        self.assertFalse(any(k.startswith("CN-LPD") for k in self.by_id))

    def test_naval_split(self):
        ships = [p for p in self.nodes if "strategicHull" in p]
        self.assertEqual(len(ships), 16)
        self.assertFalse(any(u["unitId"] in {156029, 159912} for p in ships for u in p["units"]))
        self.assertEqual(len({p["airWingId"] for p in ships if p.get("airWingId")}), 14)
        for key in ("US-MD1-LPD", "US-MD3-LIFT"):
            p = self.by_id[key]
            self.assertEqual(p["category"], "swim")
            self.assertIn((156029, 170667, 2), [(u["unitId"], u["transportId"], u["count"]) for u in p["units"]])
        self.assertEqual(sum(u["count"] for p in self.nodes for u in p["units"] if u["unitId"] == 162777), 7)
        for p in ships:
            self.assertFalse(p["parentId"])
            self.assertEqual(p["category"], "fleet")
            if p["convoyId"]:
                self.assertIn(self.by_id[p["convoyId"]]["category"], {"swim", "amphibious"})
            self.assertEqual(set(p["strategicHull"]), {"name", "count"})
        for key, escort, total in [("CN-CV1", 139408, 2), ("CN-CV2", 139389, 1),
                                   ("US-CSG5", 151767, 2), ("US-CSG1", 151767, 2)]:
            fleet = self.by_id[key]
            convoy = self.by_id[fleet["convoyId"]]
            def quantity(p):
                return sum(u["count"] for u in p["units"] if u["unitId"] == escort)
            self.assertEqual(quantity(convoy), 1)
            self.assertEqual(quantity(fleet) + quantity(convoy), total)
            self.assertTrue(any(u["transportId"] for u in convoy["units"]))

    def test_bad_links(self):
        for key, field, value in [
            ("US-CSG1", "airWingId", "CN-CVA0"), ("US-CSG1", "airWingId", "US-CVW5"),
            ("US-MD1", "parentId", "US-MD1"), ("US-MD1", "units", [1]),
            ("US-MD1-MR1", "parentId", "US-MD1-MR5"), ("US-MD1-MR1", "parentId", "missing"),
            ("US-MD1-MR1", "parentId", "TW-C6"), ("US-MD1-MR1", "parentId", "CN-GA82"),
        ]:
            nodes = copy.deepcopy(self.by_id)
            nodes[key][field] = value
            with self.assertRaises(ValueError):
                check_hierarchy(list(nodes.values()))

    def test_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "editor.json"
            original = json.loads(json.dumps(check(template())))
            path.write_text(json.dumps(original), encoding="utf-8")
            install(path, self.nodes, True)
            project = json.loads(path.read_bytes())
            self.assertEqual(install(path, self.nodes, True), project)
            self.assertEqual(project.pop("formationTemplates"), self.nodes)
            original.pop("formationTemplates")
            self.assertEqual(original, project)
            edited = copy.deepcopy(self.nodes)
            edited[1]["units"][0]["count"] += 1
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                install(path, edited, True)
            self.assertEqual(path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
