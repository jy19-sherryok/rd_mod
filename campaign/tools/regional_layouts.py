"""Explicit redesign of the UB land theatres. Never rerun on editor save."""

from functools import lru_cache

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
import shapely as sh

import battle_layout as bl
import battle_export as ex
import entry_roads as roads
import tactical as t
import project
from sea_layouts import unit

PORTS = {
    "桃园": "新竹",
    "台中": "彰化 苗栗",
    "台南": "高雄 嘉义",
    "广东": "漳州",
    "浙江": "宁德",
    "福州": "泉州 宁德",
    "厦门": "漳州 泉州 金门",
    "泉州": "厦门 漳州 福州",
}
DEDICATED = {"高雄", "基隆", "淡水河口"}
DUAL = set("桃园 台中 台南 新北西 浙江 厦门 泉州 江西".split())
TRIPLE = {"台北", "广东", "福州"}
ISLETS = {"绿岛", "兰屿", "宫古岛", "巴丹北岛", "巴丹南岛"}


def norm(x):
    return np.linalg.norm(x, axis=-1)


def bearing(v):
    return np.degrees(np.arctan2(v[..., 1], v[..., 0]))


def difference(a, b):
    return abs((a - b + 180) % 360 - 180)


def interior(x):
    return np.minimum(x, 10000 - x).min(axis=-1)


@lru_cache(None)
def water(root, basin):
    # The strait map has two unconnected open seas. Never put two approaches
    # to the same battle on opposite sides of its land bridge.
    h = ex.terrain(root)
    ids, _ = ndimage.label(h < (1650 if root.startswith("map_") else 8000))
    label = 1 + np.argsort(np.bincount(ids.ravel())[1:])[::-1][basin]
    return ndimage.distance_transform_edt(ids == label, sampling=10000 / np.array(h.shape))


def depth(root, basin, pos):
    if basin is None:
        return bl.depth(root, False, pos)
    a = water(root, basin)
    return ndimage.map_coordinates(a, (pos.T[::-1] * np.array(a.shape)[:, None]) / 10000, order=1)


@lru_cache(None)
def terrain(uid, basin):
    m = t.maps()[uid]
    root = m["root"]
    scale = np.array(t.dimensions(root)) / 10000
    seg = roads.network(root, m.get("english"))[0] / scale
    # Uniform samples on the original road network, not nearest raster pixels.
    pts = np.concatenate([seg[:, 0], seg.mean(axis=1), seg[:, 1]])
    pts = pts[(interior(pts) > 180) & (bl.depth(root, False, pts) > 40)]
    _, ix = np.unique((pts / 70).astype(int), axis=0, return_index=True)
    land = pts[ix]
    if root == "_3x3_Marine_2":
        # The SW and NE road stubs are on two separate, unreachable islands.
        land = land[(land[:, 0] > 2000) & (land[:, 0] < 8000)]
    tree = cKDTree(land)
    hubs = np.mgrid[1500:8600:180, 1500:8600:180].reshape(2, -1).T.astype(float)
    dist = bl.depth(root, False, hubs)
    hubs = hubs[dist > 165]
    if root == "_3x3_Marine_2":
        hubs = hubs[(hubs[:, 0] > 2000) & (hubs[:, 0] < 8000)]
    # Prefer connected built-up ground near several road junctions.
    d = tree.query(hubs, k=8)[0].mean(axis=1)
    ranks = d + norm(hubs - 5000) * 0.08
    if basin is None:
        return land, hubs, ranks, None, None
    sea = np.mgrid[640:9370:140, 640:9370:140].reshape(2, -1).T
    sea = sea[depth(root, basin, sea) > 210].astype(float)
    return land, hubs, ranks, sea, cKDTree(sea) if len(sea) else None


def clusters(hubs, ranks, count, limit):
    pool = []
    ordered = np.argsort(ranks)
    for i in ordered:
        v = hubs[i]
        if pool and np.min(norm(v - np.asarray(pool))) < 615:
            continue
        pool.append(v)
        if len(pool) >= limit:
            break
    for origin in pool:
        points = [origin]
        for _ in range(1, count):
            dist = norm(hubs[:, None] - np.asarray(points))
            cost = ranks + abs(dist - 1650).mean(axis=1) * 0.55
            cost[dist.min(axis=1) < 1440] = np.inf
            if not np.isfinite(cost).any():
                break
            points.append(hubs[np.argmin(cost)])
        if len(points) == count:
            yield np.array(points)


def candidates(uid, basin, centre, water_entry):
    land, _, _, sea, _ = terrain(uid, basin)
    root = t.maps()[uid]["root"]
    scale = np.array(t.dimensions(root))
    # For ground entries start on the road and walk inwards. For naval
    # entries work outwards from a safe deep-water arrival point.
    seeds = sea if water_entry else land
    seeds = seeds[norm(seeds - centre) > (1480 if water_entry else 1840)]
    rays = unit(seeds - centre)
    lengths = (
        np.where(interior(seeds + rays * 930) > 90, 930, 550) if water_entry else np.full(len(seeds), 800)
    )
    other = seeds + rays * lengths[:, None] * (1 if water_entry else -1)
    heads, tails = (seeds, other) if water_entry else (other, seeds)
    wet = basin if water_entry else None
    keep = (interior(heads) > 755) & (interior(tails) > 55)
    keep &= depth(root, wet, heads) > 165
    heads, tails = heads[keep], tails[keep]
    if len(heads):
        middle = np.linspace(heads, tails, 9)[1:-1]
        valid = depth(root, wet, middle.reshape(-1, 2)).reshape(len(middle), -1).min(axis=0) > 15
        heads, tails = heads[valid], tails[valid]
    return heads, tails, bearing((heads - centre) * scale), norm(heads - centre)


def choose(z, uid, basin, tasks, count, limit=42):
    land, hubs, ranks, sea, shore = terrain(uid, basin)
    if basin is not None and (shore is None or not len(sea)):
        return []
    root = t.maps()[uid]["root"]
    compact = max(t.dimensions(root)) >= 2600000
    preferred = (2250 if compact else 2750) + max(0, len(tasks) - 4) * 110
    results = []
    if z["name"] == "西表·石垣":
        # Isolated coastal objectives may lie off the road network.
        hubs = np.mgrid[1100:8900:115, 1100:8900:115].reshape(2, -1).T.astype(float)
        hubs = hubs[bl.depth(root, False, hubs) > 175]
        ranks = norm(hubs - 5000) * 0.12
    for cores in clusters(hubs, ranks, count, limit):
        centre = cores.mean(axis=0)
        candidates_by_type = {w: candidates(uid, basin, centre, w) for w in {v[1] for v in tasks}}
        if any(not len(entry[0]) for entry in candidates_by_type.values()):
            continue
        choices = []
        for angle, wet, port in tasks:
            at, tail, angles, radii = candidates_by_type[wet]
            errors = difference(angles, angle)
            loss = errors**2 + ((radii - preferred) / 110) ** 2
            loss += (np.maximum(0, radii - 3800) / 60) ** 2
            loss[norm(at[:, None] - cores).min(axis=1) < 1450] = np.inf
            cost = loss.copy()
            water_tip = None
            if port:
                d, j = shore.query(at)
                water_tip = sea[j]
                cost += np.minimum(430, (d / 75) ** 2)
            ix = np.argsort(cost)
            ix = ix[np.isfinite(cost[ix])][:160]
            if not len(ix):
                break
            choices.append((at[ix], tail[ix], cost[ix], errors[ix], water_tip[ix] if port else None))
        if len(choices) != len(tasks):
            continue
        first = np.array([v[2][0] for v in choices])
        hard = np.argsort(-first)
        for order in (hard, hard[::-1]):
            selected = {}
            used = list(cores)
            for k in order:
                at, tail, cost, err, extra = choices[k]
                gaps = norm(at[:, None] - np.array(used))
                ok = gaps.min(axis=1) > 1400
                if not ok.any():
                    break
                rank = cost + np.maximum(0, 1750 - gaps.min(axis=1)) / 9
                j = np.where(ok, rank, np.inf).argmin()
                pier = None
                if (
                    extra is not None
                    and norm(extra[j] - at[j]) <= 1420
                    and norm(extra[j] - np.array(used)).min() > 1120
                ):
                    pier = extra[j]
                    used.append(pier)
                selected[k] = (at[j], tail[j], rank[j], err[j], pier)
                used.append(at[j])
            else:
                picked = [selected[i] for i in range(len(tasks))]
                total = sum(v[2] for v in picked) + max((v[3] for v in picked), default=0) ** 2
                if any(v[2] for v in tasks) and not any(v[4] is not None for v in picked):
                    total += 8500
                if any(v[3] > 72 for v in picked):
                    total += 10000
                total += np.mean([ranks[np.argmin(norm(hubs - v))] for v in cores]) * 0.25
                results.append((float(total), uid, basin, cores, picked))
    return results


def tasks_for(plan, z):
    routes = project.battle_links(plan, z["id"])
    zones = {v["id"]: v for v in plan["zones"]}
    tasks = []
    for a in z["battle"]["areas"]:
        if not a["link"]:
            continue
        i, other = routes[a["link"]]
        link = plan["links"][i - 1]
        out = bearing(np.subtract(link["xy"], z["center"]))
        tasks.append(
            (out, link["kind"] == "coast", zones[other]["name"] in PORTS.get(z["name"], "").split())
        )
    return tasks


def options(plan, z, limit=None):
    name = z["name"]
    if limit is None:
        limit = (
            125
            if name
            in {"冲绳", "泉州", "浙江", "福州", "漳州", "厦门", "宜兰", "宁德", "西表·石垣", "广东"}
            else 42
        )
    count = 3 if name in TRIPLE else 2 if name in DUAL else 1
    tasks = tasks_for(plan, z)
    options = []
    for m in t.maps().values():
        if not m.get("conquest"):
            continue
        root = m["root"]
        if (name in ISLETS) != (root == "_3x3_Marine_2"):
            continue
        if name in t.LOCAL_MAPS or name in ex.INLAND:
            if m["id"] != z["battle"]["map"]:
                continue
        elif m["terrain"] != "amphibious" or root.startswith("map_") or "reduite" in m["path"]:
            continue
        for basin in (
            [None] if not any(task[1] for task in tasks) else [0, 1] if root == "_5x3_Marine_1" else [0]
        ):
            options.extend(choose(z, m["id"], basin, tasks, count, limit))
    return sorted(options, key=lambda v: v[0])


def optimise(plan, opts, clearance=1250):
    """Pick one layout per region. All strategic links, even air-only,
    prohibit sharing terrain. Separate hubs of nonadjacent repeat uses.
    """
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import coo_matrix
    from collections import defaultdict

    maps = t.maps()
    adjacent = {frozenset((edge["a"], edge["b"])) for edge in plan["links"]}
    names = {z["id"]: z["name"] for z in plan["zones"]}
    rows, cols, lower, upper = [], [], [], []
    variables, costs = [], []
    uses = defaultdict(list)

    def constrain(indices, lo, hi):
        rows.extend([len(lower)] * len(indices))
        cols.extend(indices)
        lower.append(lo)
        upper.append(hi)

    for key, options_for_zone in opts.items():
        group = []
        for entry in options_for_zone:
            loss, uid, basin, cores, picked = entry
            root = maps[uid]["root"]
            if (names[key] in ISLETS) != (root == "_3x3_Marine_2"):
                continue
            if names[key] in PORTS and not any(v[4] is not None for v in picked):
                continue
            at = cores.mean(axis=0)
            peers = [(j, xy) for j, xy in uses[root] if variables[j][0] == key]
            if len(peers) >= 12 or any(norm(at - xy) < 640 for _, xy in peers):
                continue
            i = len(variables)
            group.append(i)
            variables.append((key, entry))
            costs.append(loss)
            blocked = [
                j
                for j, xy in uses[root]
                if variables[j][0] != key
                and (frozenset((key, variables[j][0])) in adjacent or norm(at - xy) < clearance)
            ]
            for j in blocked:
                constrain([i, j], 0, 1)
            uses[root].append((i, at))
        if not group:
            raise ValueError("No suitable approach for " + names[key])
        constrain(group, 1, 1)
    for group in uses.values():
        constrain([i for i, _ in group], 0, 9)
    matrix = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(lower), len(costs))).tocsr()
    result = milp(
        costs, integrality=1, bounds=Bounds(0, 1), constraints=LinearConstraint(matrix, lower, upper)
    )
    if not result.success:
        raise ValueError(result.message)
    return dict(variables[i] for i in np.flatnonzero(result.x > 0.5))


@lru_cache(None)
def outlines(root):
    """Keep asymmetries and offsets of the native capture-zone outlines."""
    result = []
    for _, cells in bl.donors(root):
        for poly, _, _ in cells:
            if not 7 <= len(poly.exterior.coords) <= 58:
                continue
            inner = sh.maximum_inscribed_circle(poly, tolerance=3)
            ring = np.asarray(poly.exterior.coords[:-1]) - inner.coords[0]
            radius = norm(ring).max()
            if inner.length > 0.43 * radius:
                result.append(ring / radius)
    if not result:
        from sea_layouts import contours

        result = [ring for _, ring in contours()]
    return result


def naval_origin(root, basin, head, aim):
    # Check the whole approach, including the part outside the capture polygon.
    theta = np.deg2rad(np.arange(0, 360, 4))
    rays = np.stack((np.cos(theta), np.sin(theta)), axis=1)
    candidates = []
    for length in (1200, 950, 750, 540, 390):
        tails = head + length * rays
        path = np.linspace(head, tails, 81)
        clear = depth(root, basin, path.reshape(-1, 2)).reshape(len(path), -1).min(axis=0)
        cost = difference(bearing(rays), bearing(aim)) + (1200 - length) / 13
        good = (interior(tails) > 55) & (clear > 60)
        if good.any():
            i = np.where(good, cost, np.inf).argmin()
            candidates.append((cost[i], tails[i]))
    if not candidates:
        raise ValueError((root, head, "no clear maritime path"))
    return min(candidates, key=lambda v: v[0])[1]


def outline(root, index, at, ray, pier, gap, core):
    pool = outlines(root)

    def shape(point, n, radius):
        x, y = ray
        ring = pool[n % len(pool)]
        return sh.Polygon(point + radius * (ring @ [[x, y], [-y, x]]))

    poly = shape(at, index, min(1050 if core else 910, interior(at) - 45, gap * 0.48))
    if pier is not None:
        # Extend only this sector out to the pier. One strategic S point
        # still owns all three arrows and its original land retreat link.
        dock = shape(pier, index + 3, min(560, interior(pier) - 45, gap * 0.46))
        poly = poly.union(dock).convex_hull
    return sh.orient_polygons(poly)


def island_road(uid, at, ray):
    land = terrain(uid, None)[0]
    cost = norm(land - (at + ray * 1120))
    valid = (norm(land - at) > 700) & (norm(land - at) < 1750)
    root = t.maps()[uid]["root"]
    path = np.linspace(at, land, 40)
    valid &= bl.depth(root, False, path.reshape(-1, 2)).reshape(len(path), -1).min(axis=0) > 5
    if not valid.any():
        raise ValueError("No land approach to the airfield on " + root)
    return land[np.where(valid, cost, np.inf).argmin()]


def objective(uid, centre, footprints):
    # Keep the additional neutral objective clear of both spawns and the coast.
    land, hubs, _, _, _ = terrain(uid, None)
    cost = abs(norm(hubs - centre) - 2030)
    gap = np.min([sh.distance(line, sh.points(hubs)) for line in footprints], axis=0)
    if gap.max() < 1240:
        raise ValueError("No site for the neutral objective")
    return hubs[(cost + np.maximum(0, 1750 - gap) * 4).argmin()]


def draw(z, entry, tasks, index):
    _, uid, basin, cores, picks = entry
    b = z["battle"]
    b["map"] = uid
    root = t.maps()[uid]["root"]
    size = t.dimensions(root)
    centre = cores.mean(axis=0)
    old = project.alamo_priorities(b)
    central = [a for a in b["areas"] if a["id"] in old]
    neutral = [a for a in b["areas"] if not a["link"] and a["id"] not in old]
    links = [a for a in b["areas"] if a["link"]]
    while len(central) < len(cores):
        a = dict(id="aCore" + str(len(central)), link="", points=2)
        central.append(a)
        b["areas"].append(a)
    if len(central) != len(cores):
        raise ValueError("Existing central sectors would be lost")
    keep_road = {s["area"] for s in b["spawns"] if s["kind"] == "ground"}
    b["spawns"] = []
    positions = {}
    lines = {}

    def reserve(a, pos, ray, pier=None):
        key = a["id"]
        positions[key] = (pos, ray, pier)
        lines[key] = sh.Point(pos) if pier is None else sh.LineString((pos, pier))

    def mark(a, kind, pos, ray, tail=None):
        s = dict(id="s" + str(len(b["spawns"])), kind=kind, area=a["id"], xy=pos.round(3).tolist())
        if tail is not None:
            s["tail"] = tail.tolist()
            ray = tail - pos
        s["angle"] = round(bearing(-ray * size)) % 360
        b["spawns"].append(s)
        return s

    def station(a, pos, ray, wet, tail=None, pier=None):
        side = np.array([ray[1], -ray[0]])
        reserve(a, pos, ray, pier)
        mark(a, "command", pos - ray * 106 + side * 62, ray)
        if not wet:
            mark(a, "fob", pos - ray * 108 - side * 80, ray)
        if tail is None:
            return
        air = pos - side * 155
        end = air + ray * 1240
        if interior(end) < 45:
            end = np.clip(end, 45, 9955)
        mark(a, "air", air, ray, end)
        if wet:
            head = pos + side * 105
            mark(a, "sea", head, ray, naval_origin(root, basin, head, ray))
        else:
            mark(a, "ground", pos + side * 105, ray, tail)
        if pier is not None:
            mark(a, "sea", pier, ray, naval_origin(root, basin, pier, pier - pos))

    for a, pick, task in zip(links, picks, tasks, strict=True):
        pos, tail, _, _, pier = pick
        ray = unit(tail - pos)
        mark(a, "start", pos, ray)
        station(a, pos, ray, task[1], tail, pier)
    for i, (a, pos) in enumerate(zip(central, cores, strict=True)):
        if len(cores) > 1:
            a.update(name="核心防区" + chr(65 + i), points=3 if not i else 2)
        ray = unit(pos - centre) if norm(pos - centre) > 50 else np.array([1.0, 0.0])
        tail = None
        if a["id"] in keep_road:
            tail = island_road(uid, pos, ray)
            ray = unit(tail - pos)
        s = mark(a, "alamo", pos, ray)
        if len(cores) > 1:
            s["alamoPriority"] = i
        station(a, pos, ray, False, tail)
    for a in neutral:
        pos = objective(uid, centre, lines.values())
        reserve(a, pos, unit(pos - centre))
    for i, a in enumerate(b["areas"]):
        key = a["id"]
        gap = min(line.distance(lines[key]) for k, line in lines.items() if k != key)
        poly = outline(root, 17 * index + i, *positions[key], gap, a in central)
        a["polygon"] = np.asarray(poly.exterior.coords[:-1]).round(3).tolist()
    separate_entries(b, basin)
    project.check_battle(z)


def apply(plan, selected=None):
    """Explicit migration. Use an in-memory project and save only after verification."""
    import sea_layouts
    import port_layouts

    land = [z for z in plan["zones"] if z["terrain"] == "land" and z["name"] not in DEDICATED]
    if selected is None:
        selected = optimise(plan, {z["id"]: options(plan, z) for z in land})
    for i, z in enumerate(land):
        draw(z, selected[z["id"]], tasks_for(plan, z), i)
    port_layouts.apply(plan)
    sea_layouts.apply(plan)
    project.remove_amphibious_areas(plan)
    for z in plan["zones"]:
        roads.correct_approaches(z["battle"])
    roots = {z["id"]: t.maps()[z["battle"]["map"]]["root"] for z in plan["zones"]}
    for edge in plan["links"]:
        if roots[edge["a"]] == roots[edge["b"]]:
            raise ValueError("Adjacent regions share terrain on " + edge["id"])
    project.check(plan)
    return plan


def separate_entries(b, basin):
    """Keep paths dry/wet through their full length, outside other sectors.
    Place air corridors last so that they can yield to constrained surfaces.
    """
    uid = b["map"]
    root = t.maps()[uid]["root"]
    size = np.asarray(t.dimensions(root))
    polygons = {a["id"]: sh.Polygon(a["polygon"]) for a in b["areas"]}
    blocked = []
    for kind in ("sea", "ground", "air"):
        for s in b["spawns"]:
            if s["kind"] != kind:
                continue
            at = np.array(s["xy"])
            key = s["area"]
            ray = unit(s["tail"] - at)
            barriers = sh.union_all([v for k, v in polygons.items() if k != key] + blocked)
            if kind == "ground":
                ends = terrain(uid, None)[0]
                ends = np.vstack([s["tail"], ends])
            else:
                angles = np.deg2rad(bearing(ray) + np.arange(-80, 81, 5))
                rays = np.stack([np.cos(angles), np.sin(angles)], axis=1)
                ends = np.vstack([s["tail"]] + [at + rays * n for n in (1200, 1050, 870, 710, 520, 380)])
            delta = ends - at
            distance = norm(delta)
            error = difference(bearing(ray * size), bearing(delta * size))
            score = abs(distance - 1180) / 14 + error
            if kind == "ground":
                score += norm(ends - s["tail"]) / 35
            mask = (interior(ends) > 40) & (distance > 350) & (distance < 1760)
            order = np.argsort(score)
            for j in order[mask[order]]:
                end = ends[j]
                if kind != "air":
                    path = np.linspace(at, end, 121)
                    level = depth(root, basin if kind == "sea" else None, path)
                    if level.min() < (38 if kind == "sea" else 3):
                        continue
                line = sh.LineString([at, end])
                if line.distance(barriers) < 28:
                    continue
                s.update(tail=end.tolist(), angle=round(bearing((at - end) * size)) % 360)
                blocked.append(line.buffer(36))
                break
            else:
                raise ValueError((root, key, kind, "no free path"))
    if not all(roads.snap_layout(b).values()):
        raise ValueError("Unsnapped land entry on " + root)
