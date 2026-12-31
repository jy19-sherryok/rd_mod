"""In-memory UB island migration and compiled scene checks, without installing."""

from collections import Counter
from copy import deepcopy
import json
import unittest

import numpy as np
import shapely as sh

import battle_export as ex
import battle_preview as preview
import business as ub
import entry_roads as roads
import island_entries as islands
import project
import tactical as t


class IslandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = ub.ROOT / "campaign/projects/unfinished-business.json"
        cls.plan = json.loads(source.read_bytes())
        islands.apply(cls.plan)

    def test_all_theatres(self):
        counts = Counter()
        for z in self.plan["zones"]:
            battle = z["battle"]
            entries = {s["area"] for s in battle["spawns"] if s["kind"] == "ground"}
            air = {s["area"] for s in battle["spawns"] if s["kind"] == "air"}
            self.assertEqual(bool(entries & air), z["terrain"] == "land", z["name"])
            self.assertEqual(islands.AREA in entries, z["id"] in islands.ISLANDS)
            if z["terrain"] == "sea":
                self.assertFalse(entries)
            counts[z["terrain"]] += 1
        self.assertEqual(counts, {"land": 42, "sea": 24})

    def test_migration_keeps_old_positions_and_income(self):
        original = deepcopy(self.plan)
        for z in original["zones"]:
            if z["id"] not in islands.ISLANDS:
                continue
            b = z["battle"]
            old, = (s for s in b["spawns"] if s["kind"] == "alamo" and s["area"] != islands.AREA)
            self.assertEqual(project.alamo_priorities(b), {islands.AREA: 0, old["area"]: 1})
            self.assertEqual([a["points"] for a in b["areas"] if a["id"] in
                              (islands.AREA, old["area"])], [2, 2])
            # Reconstitute the original single core, then require a lossless
            # round trip, including all pre-existing land and sea positions.
            b["spawns"] = [s for s in b["spawns"] if s["area"] != islands.AREA]
            b["areas"] = [a for a in b["areas"] if a["id"] != islands.AREA]
            old.pop("alamoPriority")
            next(a for a in b["areas"] if a["id"] == old["area"])["points"] = 4
        self.assertCountEqual(islands.apply(original), islands.ISLANDS)
        self.assertEqual(islands.apply(original), [])
        self.assertEqual(original, self.plan)

    def test_spawn_and_preview(self):
        for z in self.plan["zones"]:
            if z["id"] not in islands.ISLANDS:
                continue
            with self.subTest(zone=z["name"]):
                b = z["battle"]
                m = t.maps()[b["map"]]
                root = m["root"]
                size = np.asarray(t.dimensions(root))
                scale = size / 10000
                scene = t.Scenario(ex.design(self.plan, z, m)[0])
                rows, (_, drawing) = preview.layout(self.plan, z, scene)
                i = next(i for i, a in enumerate(b["areas"]) if a["id"] == islands.AREA)
                self.assertFalse(b["areas"][i]["link"])
                self.assertEqual(rows[i]["RoadLink"], "Alamo")
                self.assertEqual(rows[i]["AlamoPriority"], 0)
                self.assertTrue(rows[i]["HasReinforcementLocation"] and rows[i]["HasAerialCorridor"])
                labels = sh.union_all([preview.caption(r[2], r[1])[1] for r in drawing]).buffer(4)
                for kind, start, tip in drawing[i][4]:
                    visible = sh.LineString([start, tip]).difference(labels)
                    self.assertGreaterEqual(max(p.length for p in sh.get_parts(visible)), 45, kind)

                markers = {}
                for j, s in enumerate(b["spawns"], 1):
                    if s["area"] == islands.AREA:
                        markers[s["kind"]] = scene.ndf.read(j)[0]
                self.assertCountEqual(markers, ["alamo", "command", "fob", "air", "ground"])
                land = markers["ground"]
                tail = np.array(t.entry_tail(land, size)) * scale
                tip = np.array(land["Position"][:2])
                course = roads.road_course(root, m.get("english"))
                _, distances, axis = roads.projections(tail, course.segments)
                self.assertLess(distances.min(), 1)
                self.assertGreater(abs(axis[distances.argmin()] @ (tip - tail)) /
                                   np.linalg.norm(tip - tail), .99999)
                core = roads.core_position(b, scale)
                self.assertLessEqual(course.measure(tail, tip, core), roads.MAX_DEVIATION)
                path = np.vstack([np.linspace(tail, tip, 300)] +
                                 [markers[k]["Position"][:2] for k in ("alamo", "command", "fob")])
                heights = ex.sample(root, path) * 65535 / 215000
                self.assertGreaterEqual(heights.min(), 2601 if root.startswith("map_") else 9820)


if __name__ == "__main__":
    unittest.main()
