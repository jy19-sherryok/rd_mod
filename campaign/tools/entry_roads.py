"""Snap authored land reinforcement tails to the compiled road graph on export."""

from functools import lru_cache
import json
import math
import mmap
import struct

import numpy as np
import shapely as sh

import business as ub
import mapinfo
import tactical as t

SOURCES = {
    "Tamsui Estuary": "tamsui",
    "Keelung Harbor": "keelung",
    "Kaohsiung Harbor": "kaohsiung",
    "Tainan Harbor": "tainan",
    "Okinawa West Coast": "okinawa",
}
TOLERANCE = 2.5
# Narrow asphalt on a large map is two 640-unit terrain texels.
FALLBACK_WIDTH = 1280.0


def road_widths(title, segments):
    widths = np.full(len(segments), FALLBACK_WIDTH)
    if title not in SOURCES:
        return widths
    path = ub.ROOT / "map creation/build" / SOURCES[title] / "map.json"
    if not path.exists():
        return widths
    source = json.loads(path.read_bytes())
    meta = source["native"]
    scale = np.array([meta["scaleX"], meta["worldUnitsPerMeter"]])
    origin = [meta["insetXMetres"], meta["insetYMetres"]]
    roads = source["roads"]
    tree = sh.STRtree([sh.LineString((np.asarray(r["points"]) + origin) * scale) for r in roads])
    middle = sh.points(segments.mean(axis=1))
    nearest = tree.nearest(middle)
    close = sh.distance(tree.geometries[nearest], middle) <= FALLBACK_WIDTH
    # Convert the transverse width with the map's two distinct axis scales.
    direction = segments[:, 1] - segments[:, 0]
    normal = direction[:, ::-1] / np.linalg.norm(direction, axis=1)[:, None]
    units = np.linalg.norm(normal * scale, axis=1)
    widths[close] = np.array([roads[i]["width"] for i in nearest[close]]) * units[close]
    return widths


@lru_cache(maxsize=16)
def network(root, title):
    with t.world_file(root).open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as raw:
        info = ub.Edat(t.Buffer(raw)).get(r"output\mapinfo.win")
    data = next((c.payload for c in mapinfo.chunks(info) if c.tag == b"R0AD"), None)
    if not data:
        return None
    n, m, va, ea, end, _ = struct.unpack_from("<2H4I", data)
    if not m:
        return None
    # Some original maps pad odd-sized edge tables to the next DWORD.
    if ea != va + n * 12 or end - (ea + m * 6) not in (0, 2):
        raise ValueError(f"Unknown road graph for {root}")
    points = np.frombuffer(data, "<f4", count=n * 3, offset=va).reshape(n, 3)[:, 1:]
    edges = np.frombuffer(data, "<u2", count=m * 3, offset=ea).reshape(m, 3)[:, :2]
    segments = points[edges].astype(float)
    segments = segments[np.linalg.norm(segments[:, 1] - segments[:, 0], axis=1) > 1]
    if not len(segments):
        return None
    return segments, road_widths(title, segments)


def projections(tail, segments):
    """Project a world-space origin onto each finite road segment."""
    vectors = segments[:, 1] - segments[:, 0]
    lengths = np.linalg.norm(vectors, axis=1)
    axis = vectors / lengths[:, None]
    along = np.sum((tail - segments[:, 0]) * axis, axis=1)
    foot = segments[:, 0] + np.clip(along, 0, lengths)[:, None] * axis
    distance = np.linalg.norm(foot - tail, axis=1)
    return foot, distance, axis


def align(tail, tip, road, area, scale, course=None, core=None):
    """Prefer the nearest compatible segment in either vertex order."""
    segments, widths = road
    foot, distance, axis = projections(tail, segments)
    heading = tip - tail
    candidates = np.flatnonzero(distance < widths * TOLERANCE)
    if not len(candidates):
        return None
    # At a junction, prefer the branch facing the drawn tip for equal distances.
    for i in sorted(candidates, key=lambda j: (round(distance[j], 3), -abs(axis[j] @ heading))):
        start = foot[i]
        if (tip - start) @ heading <= 0:
            continue
        # The engine derives facing from both endpoints. A small rotation
        # may be possible without displacing the tip outside its sector.
        end = tip
        projected = start + axis[i] * ((tip - start) @ axis[i])
        if (
            (projected - start) @ heading > 0
            and np.linalg.norm(projected - start) > 1
            and np.linalg.norm(projected - tip) < widths[i] * TOLERANCE
            and area.contains(sh.Point(projected / scale))
        ):
            end = projected
        if core is not None and course.angle(i, start, end, core) > MAX_DEVIATION:
            continue
        return start / scale, end / scale
    return None


def within_limits(tail, tip, start, end):
    """One-off layout migration limits, measured in the actual map aspect ratio."""
    old, new = tip - tail, end - start
    length = np.linalg.norm(old)
    return (
        length > 0
        and np.linalg.norm(new) > 0
        and np.linalg.norm(start - tail) <= length * 0.5
        and old @ new >= math.cos(math.radians(30)) * length * np.linalg.norm(new)
    )


def snap_layout(battle):
    """Explicit batch edit only. Leave distant entries and non-land markers untouched."""
    import battle_export as ex

    m = t.maps()[battle["map"]]
    root = m["root"]
    size = np.asarray(t.dimensions(root))
    scale = size / 10000
    ground = [s for s in battle["spawns"] if s["kind"] == "ground"]
    if not ground:
        return {}
    road = network(root, m.get("english"))
    if road is None:
        return {s["id"]: False for s in ground}
    areas = {a["id"]: sh.Polygon(a["polygon"]) for a in battle["areas"]}
    report = {}
    for s in ground:
        tip = s["xy"] * scale
        if "tail" in s:
            tail = s["tail"] * scale
        else:
            item = dict(Position=tip, Rotation=math.radians(s["angle"]))
            tail = t.entry_tail(item, size) * scale
        feet, distance, _ = projections(tail, road[0])
        start = feet[distance.argmin()]
        area = areas[s["area"]]
        # Reuse the normal heading correction so the project matches the export.
        result = align(start, tip, road, area, scale)
        report[s["id"]] = False
        if result is None:
            continue
        start, end = result
        if not within_limits(tail, tip, start * scale, end * scale):
            continue
        if not area.contains(sh.Point(end)) or np.any(start < 0) or np.any(start > 10000):
            continue
        heights = ex.sample(root, np.array([start, end]) * scale)
        if heights.min() < (2601 if root.startswith("map_") else 9820) * 215000 / 65535:
            continue
        report[s["id"]] = True
        if "tail" in s and distance.min() < 0.0001 and np.linalg.norm(end * scale - tip) < 0.0001:
            continue
        dx, dy = (end - start) * scale
        s.update(
            tail=start.tolist(), xy=end.tolist(), angle=round(math.degrees(math.atan2(dy, dx))) % 360
        )
    return report


def alternate_marker(road, course, scale, area, blocked, core, tail, tip, root):
    """Fallback for a bend or an air corridor blocking the original tip."""
    import battle_export as ex

    seg = course.segments
    length = np.linalg.norm(tip - tail)
    foot, dist, axis = projections(tail, seg)
    near = np.flatnonzero(dist <= length * 1.65)
    x, y, x1, y1 = area.bounds
    grid = np.mgrid[x:x1:90, y:y1:90].reshape(2, -1).T
    tips = grid[sh.contains_xy(area.buffer(-70), *grid.T)] * scale
    tips = np.vstack([tip, tips])
    offsets = np.linalg.norm(tips - tip, axis=1)
    tips = tips[offsets.argsort()]
    origins = np.vstack(
        [foot[near]] + [seg[near, 0] * (1 - f) + seg[near, 1] * f for f in (0.15, 0.5, 0.85)]
    )
    ids = np.tile(near, 4)
    shifts = np.linalg.norm(origins - tail, axis=1)
    best = None
    for n in shifts.argsort():
        pt = origins[n]
        i = ids[n]
        if shifts[n] > 1.65 * length or (best and shifts[n] > best[0]):
            break
        if course.angle(i, pt, core, core) > MAX_DEVIATION:
            continue
        delta = tips - pt
        lengths = np.linalg.norm(delta, axis=1)
        good = (lengths > 0.62 * length) & (lengths < length * 2.1)
        good &= delta @ (tip - tail) > lengths * length * 0.5
        good &= delta @ (core - pt) > lengths * np.linalg.norm(core - pt) * 0.5
        good &= (delta @ axis[i]) * (axis[i] @ (core - pt)) > 0
        if not good.any():
            continue
        ends = tips[good]
        paths = sh.linestrings(np.stack([np.broadcast_to(pt, ends.shape), ends], axis=1) / scale)
        for target in ends[sh.distance(paths, blocked) > 35]:
            score = shifts[n] + np.linalg.norm(target - tip) * 1.5
            if best and score > best[0]:
                break
            if (
                ex.sample(root, np.linspace(pt, target, 301)).min()
                < (2601 if root.startswith("map_") else 9820) * 215000 / 65535
            ):
                continue
            result = align(pt, target, road, area, scale)
            if result is None:
                continue
            start, end = result
            if sh.LineString([start, end]).distance(blocked) < 30:
                continue
            angle = course.measure(start * scale, end * scale, core)
            turn = deviation(tip - tail, (end - start) * scale)
            if angle > MAX_DEVIATION or turn > 60 or np.any(start < 0) or np.any(start > 10000):
                continue
            score += length * (angle / 700 + turn / 500)
            if best is None or score < best[0]:
                best = score, start, end, angle
            break
    return best


def exported(battle):
    spawns = battle["spawns"]
    if not any(s["kind"] == "ground" and "tail" in s for s in spawns):
        return spawns
    m = t.maps()[battle["map"]]
    root = m["root"]
    road = network(root, m.get("english"))
    if road is None:
        return spawns
    scale = np.asarray(t.dimensions(root)) / 10000
    core = core_position(battle, scale)
    course = road_course(root, m.get("english")) if core is not None else None
    areas = {a["id"]: sh.Polygon(a["polygon"]) for a in battle["areas"]}
    result = list(spawns)
    for i, s in enumerate(spawns):
        if s["kind"] != "ground" or "tail" not in s:
            continue
        match = align(s["tail"] * scale, s["xy"] * scale, road, areas[s["area"]], scale, course, core)
        if match is not None:
            start, end = match
            theta = math.atan2(*((end - start) * scale)[::-1])
            result[i] = dict(
                s, tail=start.tolist(), xy=end.tolist(), angle=round(math.degrees(theta)) % 360
            )
    return result


# The direction test uses the compiled map's world coordinate
# system. The editor normalises both axes to 10000 even on a rectangle.
MAX_DEVIATION = 60
SAMPLES = (10000.0, 20000.0)


def deviation(a, b):
    return math.degrees(math.atan2(abs(a[0] * b[1] - a[1] * b[0]), a @ b))


class RoadCourse:
    """Follow the straightest continuation, stopping at dead ends or sharp turns."""

    def __init__(self, segments):
        from collections import defaultdict

        self.segments = segments
        vectors = segments[:, 1] - segments[:, 0]
        self.axis = vectors / np.linalg.norm(vectors, axis=1)[:, None]
        self.branches = defaultdict(list)
        for i, (a, b) in enumerate(segments):
            self.branches[tuple(a)].append((i, 1))
            self.branches[tuple(b)].append((i, -1))

    def walk(self, start, i, sign):
        target = start
        length = 0.0
        points = []
        seen = set()
        while i not in seen:
            seen.add(i)
            heading = self.axis[i] * sign
            end = self.segments[i, int(sign > 0)]
            step = np.linalg.norm(end - target)
            while length + step >= SAMPLES[len(points)]:
                points.append(target + heading * (SAMPLES[len(points)] - length))
                if len(points) == len(SAMPLES):
                    return points, SAMPLES[-1]
            length += step
            target = end
            dot, i, sign = max((heading @ self.axis[j] * d, j, d) for j, d in self.branches[tuple(end)])
            if dot < math.cos(math.radians(50)):
                break
        return points + [target] * (len(SAMPLES) - len(points)), length

    def angle(self, i, start, tip, core):
        # Segment storage order is arbitrary. Face towards the arrow tip.
        heading = tip - start
        target = core - start
        if min(np.linalg.norm(heading), np.linalg.norm(target)) < 1:
            return 180.0
        sign = 1 if heading @ self.axis[i] >= 0 else -1
        tangent = self.axis[i] * sign
        angle = max(deviation(tangent, target), deviation(heading, target))
        ahead, forward = self.walk(start, i, sign)
        back, behind = self.walk(start, i, -sign)
        if forward < 4000 or forward + behind < 0.8 * SAMPLES[-1]:
            return 180.0
        for a, b in zip(ahead, back):
            angle = max(angle, deviation(a - b, target), deviation(a - start, target))
        return angle

    def measure(self, start, tip, core):
        feet, dist, axis = projections(start, self.segments)
        # Resolve junctions at the same precision as the float32 scene.
        candidates = np.flatnonzero(dist < dist.min() + 1.0)
        i = max(candidates, key=lambda j: abs(axis[j] @ (tip - start)))
        return self.angle(i, feet[i], tip, core)


@lru_cache(maxsize=24)
def road_course(root, title):
    return RoadCourse(network(root, title)[0])


def core_position(battle, scale):
    anchors = [s["xy"] for s in battle["spawns"] if s["kind"] == "alamo"]
    return np.mean(anchors, axis=0) * scale if anchors else None


def correct_approaches(battle):
    """One-off adjustment. Keep the polygon and every non-ground marker."""
    import battle_export as ex

    ground = [s for s in battle["spawns"] if s["kind"] == "ground"]
    if not ground:
        return {}
    m = t.maps()[battle["map"]]
    root = m["root"]
    scale = np.asarray(t.dimensions(root)) / 10000
    core = core_position(battle, scale)
    if core is None:
        return {}
    course = road_course(root, m.get("english"))
    road = network(root, m.get("english"))
    segments = course.segments
    polys = {a["id"]: sh.Polygon(a["polygon"]) for a in battle["areas"]}
    report = {}
    for s in ground:
        if "tail" not in s:
            continue
        tail, tip = s["tail"] * scale, s["xy"] * scale
        old = course.measure(tail, tip, core)
        if old <= MAX_DEVIATION:
            continue
        report[s["id"]] = (old, None)
        length = np.linalg.norm(tip - tail)
        foot, dist, _ = projections(tail, segments)
        near = np.flatnonzero(dist <= 0.5 * length)
        candidates = [foot[near]]
        for f in (0.12, 0.32, 0.5, 0.68, 0.88):
            candidates.append(segments[near, 0] * (1 - f) + segments[near, 1] * f)
        candidates = np.vstack(candidates)
        idx = np.tile(near, 6)
        blocked = sh.union_all(
            [poly for k, poly in polys.items() if k != s["area"]]
            + [
                sh.LineString([item["tail"], item["xy"]])
                for item in battle["spawns"]
                if item is not s and "tail" in item
            ]
        )
        best = None
        distances = np.linalg.norm(candidates - tail, axis=1)
        for n in np.argsort(distances):
            shift = distances[n]
            if shift > length * 0.5 or best is not None and shift > best[0]:
                break
            pt = candidates[n]
            if not within_limits(tail, tip, pt, tip):
                continue
            if course.angle(idx[n], pt, tip, core) > MAX_DEVIATION:
                continue
            # Respect the same road junction and tiny heading corrections
            # as the game export. Reject accidental jumps across rivers.
            result = align(pt, tip, road, polys[s["area"]], scale)
            if result is None:
                continue
            start, end = result
            angle = course.measure(start * scale, end * scale, core)
            if angle > MAX_DEVIATION or not within_limits(tail, tip, start * scale, end * scale):
                continue
            line = sh.LineString([start, end])
            if np.any(start < 0) or np.any(start > 10000) or line.distance(blocked) < 12:
                continue
            heights = ex.sample(root, np.linspace(start, end, 301) * scale)
            if heights.min() < (2601 if root.startswith("map_") else 9820) * 215000 / 65535:
                continue
            turn = deviation(tip - tail, (end - start) * scale)
            # Within the original half-length limit, prefer a straighter
            # approach when a small move can avoid a nearly transverse bend.
            score = shift + length * (angle / 42 + turn / 500)
            if best is None or score < best[0]:
                best = score, start, end, angle
        if best is None:
            best = alternate_marker(road, course, scale, polys[s["area"]], blocked, core, tail, tip, root)
        if best:
            _, start, end, angle = best
            dx, dy = (end - start) * scale
            s.update(
                tail=start.tolist(), xy=end.tolist(), angle=round(math.degrees(math.atan2(dy, dx))) % 360
            )
            report[s["id"]] = old, angle
    return report
