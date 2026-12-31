"""Explicit UB migration for islands whose strategic approaches are all naval."""

from copy import deepcopy

import numpy as np

import battle_layout
import entry_roads
import project
import regional_layouts as regions
import tactical as t


AREA = "aIsland"
MARINE = "f6e11029-bc72-4848-9aa0-73cff84401c2"
# Map, approximate road centre, ground arrow length, side for HQ, zone radius.
# Coordinates use the editor's 10000 x 10000 grid. Project onto the actual
# R0AD segment in world space, since e.g. Penghu has a 3:2 aspect ratio.
ISLANDS = {
    "z20": ("0b063e27-0e5b-0548-b5ee-5d9befbf21e6", (3578.65, 8130.88), 550, 1, 770),  # 冲绳
    "z22": (MARINE, (4685.43, 7041.65), 670, -1, 810),  # 巴丹南岛
    "z23": ("4587bb1d-3791-8055-8acb-d873ae9c0cab", (5272.19, 7802.07), 1060, -1, 595),  # 澎湖
    "z51": ("2426d9c6-a0cb-49be-b3f5-3fbab8652cdb", (7481.90, 4495.46), 620, -1, 660),  # 西表·石垣
    "z52": (MARINE, (5407.20, 2831.31), 800, 1, 820),  # 宫古岛
    "z54": (MARINE, (4724.37, 7526.04), 800, -1, 715),  # 绿岛
    "z55": (MARINE, (6311.65, 3766.72), 800, -1, 800),  # 兰屿
}


def _add(zone):
    uid, seed, length, sign, radius = ISLANDS[zone["id"]]
    battle = zone["battle"]
    if battle["map"] != uid or zone["terrain"] != "land":
        raise ValueError(zone["name"] + " 战术地图不符")
    old, = (s for s in battle["spawns"] if s["kind"] == "alamo")
    core = next(a for a in battle["areas"] if a["id"] == old["area"])
    if core["points"] != 4 or project.alamo_priorities(battle) != {core["id"]: 1}:
        raise ValueError(zone["name"] + " 原中央防区已更改")

    m = t.maps()[uid]
    root = m["root"]
    scale = np.array(t.dimensions(root)) / 10000
    course = entry_roads.road_course(root, m.get("english"))
    feet, distances, axes = entry_roads.projections(seed * scale, course.segments)
    i = distances.argmin()
    if distances[i] > 5:
        raise ValueError(zone["name"] + " 未找到预期公路")
    tail = feet[i] / scale
    forward = regions.unit(axes[i] / scale)
    if ((old["xy"] - tail) * scale) @ axes[i] < 0:
        forward = -forward
    tip = tail + forward * length
    side = sign * forward[::-1] * [1, -1]
    pos = tip + side * 105
    air = pos + side * 155
    command = pos + forward * 106 - side * 62
    fob = pos + forward * 108 + side * 80
    dry = np.vstack((np.linspace(tail, tip, 300), pos, command, fob))
    if battle_layout.depth(root, False, dry).min() < 25:
        raise ValueError(zone["name"] + " 岛内增援未落在实陆")

    # Both sides can request an Alamo. Keep the old position for a second
    # request, and split its income without changing any Link_N or sea entry.
    old["alamoPriority"] = 1
    core["points"] = 2
    poly = regions.outline(root, int(zone["id"][1:]), pos, -forward, None, radius / .48, True)
    battle["areas"].append(dict(
        id=AREA, name="岛内增援", link="", points=2,
        polygon=np.asarray(poly.exterior.coords[:-1]).round(3).tolist(),
    ))

    def mark(kind, xy, origin=None, **extra):
        if origin is not None:
            extra["tail"] = origin.tolist()
        battle["spawns"].append(dict(
            id="island-" + kind, area=AREA, kind=kind, xy=xy.tolist(),
            angle=round(regions.bearing(forward * scale)) % 360, **extra,
        ))

    mark("alamo", pos, alamoPriority=0)
    mark("command", command)
    mark("fob", fob)
    mark("air", air, air - forward * 1240)
    mark("ground", tip, tail)
    project.check_battle(zone)


def apply(plan):
    """Update the seven missing land entries in memory, never on editor save."""
    changes = {}
    for z in plan["zones"]:
        if z["id"] not in ISLANDS or any(s["kind"] == "ground" for s in z["battle"]["spawns"]):
            continue
        candidate = dict(z, battle=deepcopy(z["battle"]))
        _add(candidate)
        changes[z["id"]] = candidate["battle"]
    for z in plan["zones"]:
        if z["id"] in changes:
            z["battle"] = changes[z["id"]]
    return list(changes)
