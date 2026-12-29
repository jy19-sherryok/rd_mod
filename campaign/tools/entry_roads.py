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
    "Tamsui Estuary": "tamsui", "Keelung Harbor": "keelung",
    "Kaohsiung Harbor": "kaohsiung", "Tainan Harbor": "tainan",
    "Okinawa West Coast": "okinawa",
}
TOLERANCE = 2.5
# Narrow asphalt on a large map is two 640-unit terrain texels.
FALLBACK_WIDTH = 1280.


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
    points = np.frombuffer(data, "<f4", count=n*3, offset=va).reshape(n, 3)[:, 1:]
    edges = np.frombuffer(data, "<u2", count=m*3, offset=ea).reshape(m, 3)[:, :2]
    segments = points[edges].astype(float)
    segments = segments[np.linalg.norm(segments[:, 1]-segments[:, 0], axis=1) > 1]
    if not len(segments):
        return None
    return segments, road_widths(title, segments)


def align(tail, tip, road, area, scale):
    """Use the nearest segment in either vertex order. Never reverse an entry."""
    segments, widths = road
    vectors = segments[:, 1] - segments[:, 0]
    lengths = np.linalg.norm(vectors, axis=1)
    axis = vectors / lengths[:, None]
    along = np.sum((tail - segments[:, 0]) * axis, axis=1)
    foot = segments[:, 0] + np.clip(along, 0, lengths)[:, None] * axis
    distance = np.linalg.norm(foot - tail, axis=1)
    heading = tip - tail
    candidates = np.flatnonzero(distance < widths * TOLERANCE)
    if not len(candidates):
        return None
    # At a junction, prefer the branch facing the drawn tip for equal distances.
    i = min(candidates, key=lambda j: (round(distance[j], 3), -abs(axis[j] @ heading)))
    start = foot[i]
    if (tip - start) @ heading <= 0:
        return None
    # The engine derives facing from the two endpoints. Only adjust the tip
    # within the same small tolerance, inside the very same control polygon.
    projected = start + axis[i] * ((tip - start) @ axis[i])
    if ((projected - start) @ heading > 0 and np.linalg.norm(projected - start) > 1
            and np.linalg.norm(projected - tip) < widths[i] * TOLERANCE
            and area.contains(sh.Point(projected / scale))):
        tip = projected
    return start / scale, tip / scale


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
    areas = {a["id"]: sh.Polygon(a["polygon"]) for a in battle["areas"]}
    result = list(spawns)
    for i, s in enumerate(spawns):
        if s["kind"] != "ground" or "tail" not in s:
            continue
        match = align(s["tail"] * scale, s["xy"] * scale, road, areas[s["area"]], scale)
        if match is not None:
            start, end = match
            theta = math.atan2(*((end-start)*scale)[::-1])
            result[i] = dict(s, tail=start.tolist(), xy=end.tolist(), angle=round(math.degrees(theta)) % 360)
    return result
