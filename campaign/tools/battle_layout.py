"""Fit strategic entrances to native command zones without editing the source maps."""

from functools import lru_cache
import math

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy import ndimage
import shapely as sh
from shapely.affinity import translate, scale

import tactical as t
import project


@lru_cache(None)
def surfaces(root, water):
    from battle_export import terrain

    field = terrain(root)
    imported = root.startswith("map_")
    if water:
        ok = field < (1650 if imported else 8000)
        groups, n = ndimage.label(ok)
        assert n
        ok = groups == np.bincount(groups.ravel())[1:].argmax() + 1
    else:
        ok = field > (2750 if imported else 9900)
    return ndimage.distance_transform_edt(ok, sampling=10000 / np.array(ok.shape))


def depth(root, water, points):
    d = surfaces(root, water)
    return ndimage.map_coordinates(
        d, (points.T[::-1] * np.array(d.shape)[:, None]) / 10000, order=1
    )


OFFSETS = dict(
    start=(0, 0),
    alamo=(0, 0),
    command=(85, 95),
    fob=(105, -100),
    air=(-95, -110),
    ground=(-110, 110),
    sea=(-110, 110),
)


def position(root, poly, water):
    # All five objects must have space within a single polygon on traversable terrain.
    a, b, c, d = poly.bounds
    y, x = np.mgrid[b + 115 : d - 100 : 45, a + 115 : c - 105 : 45]
    pts = np.stack((x.ravel(), y.ravel()), axis=1)
    pts = pts[sh.contains_xy(poly.buffer(-152), *pts.T)]
    if not len(pts):
        return
    distance = depth(root, water, pts)
    good = distance > 178
    if water and root.startswith("map_") and good.mean() < 0.45:
        return
    if not good.any():
        return
    center = np.array(poly.centroid.coords[0])
    score = np.minimum(distance, 450) * 0.65 - np.linalg.norm(pts - center, axis=1)
    score[~good] = -np.inf
    return pts[score.argmax()].round(2)


@lru_cache(None)
def donors(root):
    sources = []
    for uid, m in t.maps().items():
        if m["root"] != root or m["path"].endswith("_Destruction"):
            continue
        scene = t.layout(uid)
        if not scene["areas"] or scene["skipped"]:
            continue
        cells = []
        for area in scene["areas"]:
            poly = sh.orient_polygons(sh.Polygon(area["polygon"]))
            kinds = {s["kind"] for s in scene["spawns"] if s["area"] == area["id"]}
            valid = {}
            for water in (
                [False, True] if root.startswith("map_") else ["Marine_" in root]
            ):
                at = position(root, poly, water)
                if at is not None:
                    valid[water] = at
            if valid and all(
                not poly.relate_pattern(q, "T********") for q, _, _ in cells
            ):
                cells.append((poly, kinds, valid))
        if cells:
            sources.append((m["path"], cells))
    return sources


def extra(root, water, target, used):
    """Where a custom coastal scenario lacks an entrance, fit a retail contour."""
    from battle_export import sites

    pts, quality = sites(root, water)
    centers = np.array([q.centroid.coords[0] for q in used])
    distance = np.linalg.norm(pts[:, None] - centers, axis=2).min(axis=1)
    scores = (
        quality
        + np.minimum(distance, 3000) * 0.75
        - np.linalg.norm(pts - target, axis=1) * 0.68
    )
    scores -= np.maximum(0, 1450 - np.minimum(pts, 10000 - pts).min(axis=1))
    scores[distance < 1200] = -np.inf
    chosen = pts[scores.argsort()[::-1]]
    src = "_4x4_Marine_9" if water else "_3x3_Pyeongtaek"
    pool = [
        q
        for key, items in donors(src)
        if key.startswith("WG3_")
        for q, _, valid in items
        if water in valid and 5 <= len(q.exterior.coords) <= 48 and q.area > 650000
    ]
    assert pool
    mask = sh.union_all(used).buffer(100)
    sh.prepare(mask)
    for size in (1420, 1170, 940):
        for x, y in chosen[:160]:
            for i in range(min(5, len(pool))):
                q = pool[(len(used) * 3 + i) % len(pool)]
                factor = min(
                    size / math.sqrt(q.area),
                    1650 / max(np.ptp(sh.get_coordinates(q), axis=0)),
                )
                q = scale(q, factor, factor, origin="centroid")
                q = translate(q, x - q.centroid.x, y - q.centroid.y)
                if sh.intersects(mask, q) or not sh.box(150, 150, 9850, 9850).covers(q):
                    continue
                at = position(root, q, water)
                if at is not None:
                    return q, at
    raise ValueError((root, water, target))


def fit(battle):
    m = t.maps()[battle["map"]]
    root = m["root"]
    specs = battle["areas"]
    n = len(specs)
    jobs = []
    for spec in specs:
        group = [s for s in battle["spawns"] if s["area"] == spec["id"]]
        water = (
            any(s["kind"] == "sea" for s in group)
            or spec["name"] == "近海目标"
            or m["terrain"] == "sea"
        )
        target = np.array(sh.Polygon(spec["polygon"]).centroid.coords[0])
        jobs.append((group, water, target))
    best = math.inf
    for path, cells in donors(root):
        cost = np.full((n, len(cells) + n), 20000.0)
        for i, (group, water, target) in enumerate(jobs):
            for j, (poly, kinds, valid) in enumerate(cells):
                if water not in valid:
                    continue
                gap = np.linalg.norm(valid[water] - target)
                cost[i, j] = gap + (
                    1450 if bool(specs[i]["link"]) != ("start" in kinds) else 0
                )
                if not group:
                    cost[i, j] = gap * 0.5
                # Prefer layouts with enough room for carriers, command units and the live flag.
                radius = sh.maximum_inscribed_circle(poly, tolerance=8).length
                cost[i, j] += max(0, 520 - radius) * 10
        _, cols = linear_sum_assignment(cost)
        loss = cost[np.arange(n), cols].sum() + abs(n - len(cells)) * 500
        if not path.startswith(("WG3_", "scenario_import_")):
            loss += 4000
        if loss < best:
            best = loss
            result = [
                (cells[j][0], cells[j][2][w])
                if j < len(cells) and cost[i, j] < 20000
                else None
                for i, (j, (_, w, _)) in enumerate(zip(cols, jobs))
            ]
            source = path
    used = [r[0] for r in result if r]
    native = len(used)
    for i, (group, water, target) in enumerate(jobs):
        if result[i] is None:
            options = [
                (np.linalg.norm(valid[water] - target), q, valid[water])
                for _, cells in donors(root)
                for q, _, valid in cells
                if water in valid and all(q.distance(p) > 70 for p in used)
            ]
            if options:
                _, q, at = min(options, key=lambda o: o[0])
                result[i] = q, at
            else:
                result[i] = extra(root, water, target, used)
            used.append(result[i][0])
        poly, at = result[i]
        specs[i]["polygon"] = np.round(sh.get_coordinates(poly)[:-1], 3).tolist()
        dx, dy = (5000 - at) * t.dimensions(root)
        for s in group:
            s["xy"] = (at + OFFSETS[s["kind"]]).round(2).tolist()
            s["angle"] = round(math.degrees(math.atan2(dy, dx))) % 360
    project.check_battle(dict(battle=battle))
    return source, native


def shore_points(root, poly):
    """Require a deep-water spawn and room for a ground CV in the same zone."""
    a, b, c, d = poly.bounds
    y, x = np.mgrid[b:d:55, a:c:55]
    pts = np.stack((x.ravel(), y.ravel()), axis=1)
    pts = pts[sh.contains_xy(poly.buffer(-130), *pts.T)]
    if not len(pts):
        return
    dry = depth(root, False, pts)
    wet = depth(root, True, pts)
    if dry.max() >= 125 and wet.max() >= 210:
        return pts[wet.argmax()]


def shore_access(battle):
    """A local, capturable port, without adding a strategic link or start."""
    if any(s["kind"] == "sea" for s in battle["spawns"]):
        return
    root = t.maps()[battle["map"]]["root"]
    area, = [a for a in battle["areas"] if a["name"] == "近海目标" and not a["link"]]
    assert not any(s["area"] == area["id"] for s in battle["spawns"])
    poly = sh.Polygon(area["polygon"])
    mask = sh.union_all([sh.Polygon(a["polygon"]) for a in battle["areas"] if a != area]).buffer(75)
    sh.prepare(mask)
    # Slide the original outline toward shore. Keep every linked zone fixed.
    y, x = np.mgrid[450:9600:120, 450:9600:120]
    pts = np.stack((x.ravel(), y.ravel()), axis=1)
    nearby = np.maximum(depth(root, True, pts), depth(root, False, pts)) < 350
    pts = pts[nearby]
    offsets = pts - np.array(poly.centroid.coords[0])
    bounds = sh.box(150, 150, 9850, 9850)
    for dx, dy in offsets[np.argsort(np.linalg.norm(offsets, axis=1))]:
        q = translate(poly, dx, dy)
        if not bounds.covers(q) or sh.intersects(mask, q):
            continue
        at = shore_points(root, q)
        if at is None:
            continue
        area["polygon"] = sh.get_coordinates(q)[:-1].round(3).tolist()
        dx, dy = (5000 - at) * t.dimensions(root)
        battle["spawns"].append(dict(id="localSea", area=area["id"], kind="sea",
                                     xy=at.round(2).tolist(),
                                     angle=round(math.degrees(math.atan2(dy, dx))) % 360))
        return
    raise ValueError(f"No accessible shoreline for {root}")


def migrate(plan):
    """Explicit migration only. Refuse to overwrite hand-edited battles."""
    from battle_export import layout

    for z in plan["zones"]:
        battle = z.get("battle")
        if not battle:
            continue
        if battle != layout(plan, z, t.maps()[battle["map"]]):
            raise ValueError(f"Not an untouched auto-layout: {z['name']}")
        source, native = fit(battle)
        print(z["name"], source, native, len(battle["areas"]))
    return project.check(plan)
