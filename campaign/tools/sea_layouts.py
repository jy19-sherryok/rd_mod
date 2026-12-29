"""Plan the Taiwan campaign's maritime sectors on six unmodified conquest seas."""

from functools import lru_cache
import math

import numpy as np
import shapely as sh

import battle_layout as bl
import project
import tactical as t


# Length in normalized map coordinates. Leave enough of both arrows clear of
# the preview's name, flag and score, even at nearly horizontal bearings.
APPROACH = 1280

# Keep the open-ocean theatres on Waterworld. The archipelagos use denser
# reefs. Each row uses one physical terrain and four different focal points.
SEAS = {
    5: "TAIWAN EAST|TAIWAN NORTH 2|太平洋方向|日本海",
    4: "STRAIT 1A|STRAIT 2C|TAIWAN SOUTH|宫古北",
    9: "STRAIT 2A|STRAIT 2D|宫古南|东海",
    6: "STRAIT 2B|TAIWAN EAST 2|东沙群岛|日本方向",
    10: "马祖列岛|STRAIT 1B|关岛方向|TAIWAN SOUTHWEST",
    7: "STRAIT 1C|温州海域|TAIWAN NORTH|TAIWAN SOUTH 2",
}
ROOTS = {name: f"_4x4_Marine_{k}" for k, names in SEAS.items() for name in names.split("|")}


@lru_cache(None)
def contours():
    """Use irregular outlines from native campaign and conquest command zones."""
    pool = []
    for root in sorted(set(ROOTS.values())):
        for path, cells in bl.donors(root):
            for poly, _, valid in cells:
                if True not in valid or not 8 <= len(poly.exterior.coords) <= 65:
                    continue
                inner = sh.maximum_inscribed_circle(poly, tolerance=4)
                ring = np.asarray(poly.exterior.coords[:-1]) - inner.coords[0]
                radius = np.linalg.norm(ring, axis=1).max()
                if inner.length > radius * 0.43:
                    pool.append((root, ring / radius))
    return pool


def unit(v):
    return v / np.maximum(1e-9, np.linalg.norm(v, axis=-1, keepdims=True))


def core_sites(root, directions, used):
    # Give the busiest coast space, and avoid repeating a battle's centre.
    sites = np.mgrid[2350:7700:200, 2350:7700:200].reshape(2, -1).T
    depth = bl.depth(root, True, sites)
    keep = depth >= 305
    if used:
        keep &= np.linalg.norm(sites[:, None] - used, axis=2).min(axis=1) >= 1580
    preferred = 5000 - 1700 * directions.mean(axis=0)
    cost = np.linalg.norm(sites - preferred, axis=1) - 0.3 * np.minimum(depth, 880)
    ordered = sites[keep][np.argsort(cost[keep])]
    result = []
    for site in ordered:
        if all(np.linalg.norm(site - other) > 725 for other in result):
            result.append(site)
            if len(result) == 15:
                break
    return result


def candidates(root, centre):
    # Ray bearings are measured in world space. Rectangular maps use a
    # different number of world units per editor coordinate on each axis.
    aspect = np.array(t.dimensions(root)) / min(t.dimensions(root))
    angle, radius = np.mgrid[0:360:3, 1800:5200:130].reshape(2, -1)
    radians = np.deg2rad(angle)
    rays = unit(np.stack([np.cos(radians), np.sin(radians)], axis=1) / aspect)
    pts = centre + radius[:, None] * rays
    heads = pts + rays[:, ::-1] * [205, -205]
    ends = heads + rays * APPROACH
    air = ends - 2 * (heads - pts)
    keep = np.minimum(pts, 10000 - pts).min(axis=1) >= 1000
    keep &= np.minimum(air, 10000 - air).min(axis=1) >= 70
    keep &= np.minimum(ends, 10000 - ends).min(axis=1) >= 90
    pts, rays, heads, ends = (v[keep] for v in (pts, rays, heads, ends))
    depth = bl.depth(root, True, pts)
    path = np.linspace(heads, ends, 42)
    clear = bl.depth(root, True, path.reshape(-1, 2)).reshape(len(path), -1).min(axis=0)
    ok = (depth > 275) & (clear > 100)
    return pts[ok], rays[ok], radius[keep][ok], depth[ok]


def choose(root, dirs, used):
    """Search alternative cores and radii for crowded, nearly collinear links."""
    n = len(dirs)
    aspect = np.asarray(t.dimensions(root))
    preferred = 2100 + 180 * n
    best = None
    for centre in core_sites(root, dirs, used):
        pts, rays, radius, depth = candidates(root, centre)
        if not len(pts):
            continue
        angles = np.rad2deg(np.arccos(np.clip(dirs @ unit(rays * aspect).T, -1, 1)))
        base = angles**2 + ((radius - preferred) / 195) ** 2 + np.maximum(650 - depth, 0) / 22
        # The tightest sector goes first. Try both orders for close bearings.
        hard = np.argsort(np.sum(angles < 12, axis=1))
        sweep = np.argsort(np.arctan2(dirs[:, 1], dirs[:, 0]))
        for order in (hard, hard[::-1], sweep, sweep[::-1]):
            chosen = np.zeros(n, dtype=int)
            ok = np.ones(len(pts), bool)
            for k in order:
                if not ok.any():
                    break
                i = chosen[k] = np.argmin(np.where(ok, base[k], np.inf))
                other = pts - pts[i]
                ok &= np.linalg.norm(other, axis=1) >= 1650
                # Protect the arrow tails from other zones and their labels.
                ok &= np.linalg.norm(other - rays[i] * APPROACH, axis=1) >= 830
                ok &= np.linalg.norm(other + rays * APPROACH, axis=1) >= 830
            else:
                score = base[np.arange(n), chosen].mean() + angles[np.arange(n), chosen].max() ** 2
                if best is None or score < best[0]:
                    best = score, centre, pts[chosen], rays[chosen]
    if best is None:
        raise ValueError(f"No clear maritime approaches on {root}")
    return best[1:]


def place(battle, area, pos, ray, root, index, radius):
    pool = contours()
    local = [ring for r, ring in pool if r == root]
    rings = local if len(local) >= 8 else [ring for _, ring in pool]
    shape = rings[index % len(rings)]
    x, y = ray
    polygon = pos + radius * (shape @ [[x, y], [-y, x]])
    area["polygon"] = np.round(polygon, 2).tolist()
    side = np.array([y, -x])
    for s in battle["spawns"]:
        if s["area"] != area["id"]:
            continue
        kind = s["kind"]
        xy = pos
        if kind == "command":
            xy = pos - ray * 126
        elif kind in project.CORRIDORS:
            xy = pos + side * (205 if kind == "sea" else -205)
            tail = xy + ray * APPROACH
            s["tail"] = tail.round(2).tolist()
            s.pop("crossScale", None)
        s["xy"] = xy.round(2).tolist()
        dx, dy = -ray * t.dimensions(root)
        s["angle"] = round(math.degrees(math.atan2(dy, dx))) % 360


def apply(plan):
    """Modify only the existing maritime battles, retaining every strategic ID."""
    maps = {m["root"]: m["id"] for m in t.maps().values() if m["terrain"] == "sea" and m.get("conquest")}
    zones = {z["id"]: z for z in plan["zones"] if z["terrain"] == "sea"}
    links = {edge["id"]: edge for edge in plan["links"]}
    for edge in links.values():
        if edge["a"] in zones and edge["b"] in zones:
            if ROOTS[zones[edge["a"]]["name"]] == ROOTS[zones[edge["b"]]["name"]]:
                raise ValueError("Adjacent seas share a terrain")
    used = {root: [] for root in maps}
    # Lay out the busiest straits first while all core positions are available.
    busiest = sorted(zones.values(), key=lambda v: -len(v["battle"]["areas"]))
    for j, z in enumerate(busiest):
        b = z["battle"]
        root = ROOTS[z["name"]]
        b["map"] = maps[root]
        cores = project.alamo_priorities(b)
        entrances = [a for a in b["areas"] if a["id"] not in cores]
        dirs = unit(
            np.array([np.subtract(links[a["link"]]["xy"], z["center"]) for a in entrances if a["link"]])
        )
        # A small unlinked objective sits opposite the last remaining route.
        all_dirs = np.array([*dirs, -unit(dirs.mean(axis=0))]) if len(entrances) > len(dirs) else dirs
        centre, at, rays = choose(root, all_dirs, used[root])
        used[root].append(centre)
        (core,) = [a for a in b["areas"] if a["id"] in cores]
        place(b, core, centre, -rays[0], root, 13 * j, 990)
        order = sorted(entrances, key=lambda a: not a["link"])
        for k, (a, pos, ray) in enumerate(zip(order, at, rays, strict=True), 1):
            place(b, a, pos, ray, root, 13 * j + k, 780)
        # Two links can approach on almost the same bearing. Keep the
        # origin outside neighbouring capture zones, including their edges.
        polys = {a["id"]: sh.Polygon(a["polygon"]) for a in b["areas"]}
        for s in b["spawns"]:
            if "tail" not in s:
                continue
            path = sh.LineString([s["xy"], s["tail"]])
            for key, polygon in polys.items():
                if key == s["area"] or path.distance(polygon) > 55:
                    continue
                d = path.intersection(polygon.buffer(56)).distance(sh.Point(s["xy"]))
                if d < 820:
                    raise ValueError(f"Blocked maritime approach at {z['name']}")
                s["tail"] = np.round(path.interpolate(d - 1).coords[0], 2).tolist()
                path = sh.LineString([s["xy"], s["tail"]])
        project.check_battle(z)
    return plan
