"""Build the wider offline editor template. Never write engine assets here."""

import math
import hashlib
import json
from itertools import combinations

from regions import DATA, WORLD, affine_transform, center, main, sh, shape
from regions import sea_zones
from project import VERSION, add_link, check, geometry, lookup, mapping, merge, require
from terrain import BOUNDS, SCALE, land_rings

WEST, SOUTH, OLD_EAST, NORTH = BOUNDS
EAST = 127.87
FRAME = WEST, SOUTH, EAST, NORTH
SX, SY = WORLD / (OLD_EAST - WEST), WORLD / (NORTH - SOUTH)
WIDTH = SX * EAST - SX * WEST
SOURCE = DATA / "ne_10m_land.zip"
CITY_HASH = "0c749acd0048a5042a5ee701ddd5a87c17ff91afb9b728d23b7253799135b58f"
CITIES = {
    350100: "z43",
    350200: "z44",
    350300: "z45",
    350400: "z02",
    350500: "z46",
    350600: "z47",
    350700: "z48",
    350800: "z49",
    350900: "z50",
}


def world(poly):
    return affine_transform(poly, [SX, 0, 0, -SY, -SX * WEST, SY * NORTH])


def prefectures(province):
    """Use shared municipal edges, retaining the original province perimeter."""
    raw = (DATA / "350000_full.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == CITY_HASH, "福建市界文件版本不符")
    cities, names = {}, {}
    for feature in json.loads(raw)["features"]:
        prop = feature["properties"]
        code = int(prop["adcode"])
        geom = sh.make_valid(shape(feature["geometry"]))
        # Ningde contains a nested collection. Islets must not absorb Kinmen.
        cities[code] = world(main(sh.get_parts(sh.get_parts(geom))))
        names[code] = prop["name"].removesuffix("市")
    require(cities.keys() == CITIES.keys(), "福建市界数据不完整")
    lines = [sh.line_merge(a.boundary & b.boundary) for a, b in combinations(cities.values(), 2)]
    lines = [line for line in lines if line.length]
    # Join only dangling ends to the existing coastline or provincial border.
    extensions = []
    for pt in sh.get_parts(sh.union_all(lines).boundary):
        if province.contains(pt) and sum(line.touches(pt) for line in lines) == 1:
            x, y = sh.shortest_line(pt, province.boundary).coords[-1]
            extensions.append(sh.LineString([pt.coords[0], (2 * x - pt.x, 2 * y - pt.y)]))
    edges = sh.union_all([province.boundary, *lines, *extensions])
    parts = {code: [] for code in cities}
    for poly in sh.get_parts(sh.polygonize(sh.get_parts(edges))):
        if province.contains(poly.representative_point()):
            code = max(cities, key=lambda key: (poly & cities[key]).area)
            parts[code].append(poly)
    require(all(parts.values()), "未能分出福建九市")
    # A winding border can re-enter a small headland on the coarser coast.
    # Attach each such fragment to its contiguous neighbour.
    joined = {key: sh.union_all(p) for key, p in parts.items()}
    mainland = {key: main(g) for key, g in joined.items()}
    for code, g in joined.items():
        for p in sh.get_parts(g):
            if p.area > 1e6 * SCALE**2:
                continue
            adjacent = max(mainland, key=lambda k: (mainland[k].boundary & p.boundary).length)
            if adjacent != code:
                joined[code] -= p
                joined[adjacent] |= p
    polys = sh.coverage_simplify(list(joined.values()), 650 * SCALE, simplify_boundary=False)
    return {code: (names[code], p) for code, p in zip(parts, polys)}


def coastlines():
    """Separate retained physical coasts from the smoothed playable overlays."""
    windows = {
        "Kinmen": (118.2, 24.38, 118.49, 24.535),
        "Penghu": (119.2, 23.1, 119.81, 23.83),
        "Batanes": (121.6, 19.95, 122.25, 21.28),
        "GreenIsland": (121.44, 22.62, 121.52, 22.70),
        "Lanyu": (121.47, 22.0, 121.59, 22.10),
        "Ryukyu": (122.3, 23.95, 129, 27.9),
        "Xiamen": (118.06, 24.42, 118.2, 24.56),
    }
    found = {key: [] for key in windows}
    unchanged = []
    for ring in land_rings(SOURCE, FRAME):
        x, y = ring[0]
        # Only the offshore Chiayi sandbar. Leave the mainland and nearby
        # small coastal features alone, including the Penghu group.
        if 120.00 < x < 120.13 and 23.43 < y < 23.56 and sh.Polygon(ring).area > 0.001:
            continue
        for key, (w, s, e, n) in windows.items():
            if w <= x <= e and s <= y <= n:
                found[key].append(sh.Polygon(ring))
                break
        else:
            unchanged.append(ring)
    for parts in found.values():
        parts.sort(key=lambda p: -p.area)
    north, mid, south = found["Batanes"][:3]
    green, = found["GreenIsland"]
    lanyu, = found["Lanyu"]
    channel = sh.shortest_line(mid, south).buffer(0.018)
    merged = sh.union_all([mid, south, channel]).buffer(0.015).buffer(-0.015)
    okinawa, west, east, miyako = found["Ryukyu"][:4]
    require(
        123.6 < west.centroid.x < 124 < east.centroid.x < 124.4
        and 125.25 < miyako.centroid.x < 125.45
        and okinawa.centroid.x > 127.6
        and north.centroid.y > mid.centroid.y > south.centroid.y
        and merged.geom_type == "Polygon",
        "岛屿识别错误",
    )
    physical = {
        "z20": okinawa & sh.box(*FRAME),
        "z21": found["Kinmen"][0],
        "z22": merged,
        "z53": north,
        "z23": found["Penghu"][0],
        "z51": west | east,
        "z52": miyako,
        "z44": found["Xiamen"][0],
        "z54": green,
        "z55": lanyu,
    }
    return physical, unchanged


def envelope(raw):
    parts = list(sh.get_parts(raw))
    g = raw.buffer(0.018)
    if len(parts) == 2:
        bridge = sh.LineString([p.centroid for p in parts]).buffer(0.058)
        g = (g | bridge).buffer(0.055).buffer(-0.055)
    g = g.buffer(0.018).buffer(-0.018).simplify(0.0007)
    require(g.geom_type == "Polygon" and g.contains(raw), "跨海战区未覆盖岛屿")
    return sh.Polygon(g.exterior)


def municipal_links(doc, land):
    ids = set(CITIES.values())
    for row in doc["links"] + doc["sites"]:
        for key in ("a", "b", "zone"):
            if row.get(key) == "z02":
                pt = sh.Point(row["xy"])
                row[key] = min(ids, key=lambda i: land[i].distance(pt))
    existing = {frozenset((r["a"], r["b"])) for r in doc["links"]}
    for a, b in combinations(sorted(ids | {"z01", "z19", "z27"}), 2):
        if not ids.intersection((a, b)) or frozenset((a, b)) in existing:
            continue
        shared = sh.line_merge(land[a].boundary & land[b].boundary)
        if shared.length < 1000 * SCALE:
            continue
        segment = max(sh.get_parts(shared), key=lambda p: p.length)
        # Both halves of the scaled crossing must stay in the two
        # linked sectors, including the approach to a winding border.
        sides = [land[k].buffer(1) for k in (a, b)]
        for side in sides:
            sh.prepare(side)
        for ratio in (0.5, 0.3, 0.7, 0.15, 0.85, 0.4, 0.6):
            add_link(doc, a, b, segment.interpolate(ratio, normalized=True).coords[0])
            link = doc["links"].pop()
            candidate = crossing_angle(link, sides)
            if candidate is not None:
                doc["links"].append(dict(link, angle=candidate, id=f"l{a}_{b}"))
                break
        else:
            raise ValueError(f"无法连接 {a} 和 {b}")


def crossing_angle(link, sides):
    x, y = link["xy"]
    for delta in [0, *(s * d for d in range(2, 80, 2) for s in (1, -1))]:
        angle = link["angle"] + math.radians(delta)
        dx, dy = 12000 * SCALE * math.sin(angle), 12000 * SCALE * math.cos(angle)
        halves = [sh.LineString([(x, y), (x + s * dx, y - s * dy)]) for s in (1, -1)]
        if any(a.covers(halves[0]) and b.covers(halves[1]) for a, b in (sides, sides[::-1])):
            return angle
    return None


def expand(doc):
    """Expand a fresh legacy template. Keep IDs for unchanged content."""
    for county, city, name in (("z04", "z05", "新竹"), ("z10", "z26", "嘉义")):
        merge(doc, county, city)
        lookup(doc, "zones")[county]["name"] = name
    # Hsinchu city and county each had a crossing to Miaoli. Keep the
    # original county road, which occurs first in the legacy template.
    roads = {}
    for road in doc["links"]:
        roads.setdefault(frozenset((road["a"], road["b"])), road)
    doc["links"] = list(roads.values())
    doc.update(format=VERSION, bounds=list(FRAME), worldWidth=WIDTH)
    zones = lookup(doc, "zones")
    physical, _ = coastlines()
    original = zones["z02"]
    for code, (name, poly) in prefectures(shape(original["geometry"])).items():
        key = CITIES[code]
        if key == "z44":
            poly |= world(physical[key])
        zones[key] = dict(original, id=key, name=name, source=str(code), **geometry(poly))
    require(
        shape(zones["z02"]["geometry"]).contains(sh.Point(original["center"])),
        "旧福建编制位置未落在三明",
    )
    zones["z22"].update(name="巴丹南岛", source="BatanesSouth")
    zones["z51"] = dict(zones["z20"], id="z51", name="西表·石垣", source="Yaeyama")
    zones["z52"] = dict(zones["z20"], id="z52", name="宫古岛", source="Miyako")
    zones["z53"] = dict(zones["z22"], id="z53", name="巴丹北岛", source="BatanesNorth")
    # Taitung's legacy admin polygons have simplified coasts. Remove each
    # whole component before constructing the new zones from physical rings.
    taitung = zones["z14"]
    parts = list(sh.get_parts(shape(taitung["geometry"])))
    for key, name, source in [("z54", "绿岛", "GreenIsland"), ("z55", "兰屿", "Lanyu")]:
        point = world(physical[key]).representative_point()
        island, = [part for part in parts if part.contains(point)]
        parts.remove(island)
        zones[key] = dict(taitung, id=key, name=name, source=source)
    require(len(parts) == 1 and parts[0].contains(sh.Point(taitung["center"])), "台东本岛识别错误")
    taitung["geometry"] = mapping(parts[0])
    water = []
    for key, raw in physical.items():
        if key == "z44":
            continue
        coast = world(raw)
        cover = coast if key == "z20" else world(envelope(raw))
        zones[key].update(geometry(cover))
        zones[key]["center"] = list(center(coast))
        if key != "z20":
            water.append(cover - coast)
    doc["islandWater"] = mapping(sh.union_all(water))
    land = {k: shape(z["geometry"]) for k, z in zones.items() if z["terrain"] == "land"}
    ocean = sh.box(0, 0, WIDTH, WORLD) - sh.union_all(list(land.values()))
    seas = sea_zones(ocean, FRAME, world)
    for z in zones.values():
        if z["terrain"] == "sea":
            z.update(geometry(seas[z["source"]]))
    doc["zones"] = list(zones.values())
    municipal_links(doc, land)
    return check(doc)
