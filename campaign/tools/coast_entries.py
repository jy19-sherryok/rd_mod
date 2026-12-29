"""One-time addition of amphibious TO areas without reflowing hand-drawn layouts."""

import math

import numpy as np
import shapely as sh

import battle_layout as bl
import project
import tactical as t


def approach(root, head, water=True):
    # Prefer an inward-facing approach through continuous land or water.
    angles = np.arange(0, 360, 5) * math.pi / 180
    rays = np.column_stack((np.cos(angles), np.sin(angles)))
    order = np.argsort(rays @ (5000 - head))
    for length in (1100, 850, 600, 400, 250, 150):
        ends = head + rays[order] * length
        paths = np.linspace(head, ends, 33)
        depths = bl.depth(root, water, paths.reshape(-1, 2)).reshape(33, -1)
        good = np.flatnonzero((depths.min(axis=0) > (50 if water else 20)) &
                              (np.minimum(ends, 10000 - ends).min(axis=1) > 90))
        if len(good):
            return ends[good[0]]
    raise ValueError((root, head))


def apply(plan):
    zones = {z["id"]: z for z in plan["zones"]}
    added = []
    for number, edge in enumerate(plan["links"], 1):
        if edge["kind"] != "coast" or edge["ground"]:
            continue
        for source, dest in (("a", "b"), ("b", "a")):
            z, other = zones[edge[source]], zones[edge[dest]]
            b = z["battle"]
            if any(a["link"] == edge["id"] for a in b["areas"]):
                continue
            root = t.maps()[b["map"]]["root"]
            vector = np.subtract(edge["xy"], z["center"])
            target = 5000 + 3800 * vector / max(1, np.linalg.norm(vector))
            used = [sh.Polygon(a["polygon"]) for a in b["areas"]]
            poly, at = bl.extra(root, True, target, used)
            area = "aCoast" + str(number)
            b["areas"].append(dict(id=area, name=project.entry_name(edge, other["name"]), link=edge["id"],
                                    polygon=np.round(poly.exterior.coords[:-1], 2).tolist(), points=3))
            for kind in ("start", "command", "sea", "air"):
                head = (at + bl.OFFSETS[kind]).round(2)
                delta = 5000 - head
                spawn = dict(id=area + kind, kind=kind, area=area, xy=head.tolist())
                if kind in ("sea", "air"):
                    tail = (approach(root, head) if kind == "sea" else
                            head - delta * min(0.28, 1000 / max(1, np.linalg.norm(delta))))
                    spawn["tail"] = tail.round(2).tolist()
                    delta = head - tail
                dx, dy = delta * t.dimensions(root)
                spawn["angle"] = round(math.degrees(math.atan2(dy, dx))) % 360
                b["spawns"].append(spawn)
            project.check_battle(z)
            added.append((number, z["id"]))
    return added
