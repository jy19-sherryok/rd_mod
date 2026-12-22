"""Build a planar strategic board. Units of all engine geometry are world units."""

# ruff: noqa: E402 -- pyshp and Shapely live in the local build directory.
import hashlib
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from terrain import BOUNDS, WORLD, SCALE

DATA = Path(__file__).resolve().parents[1] / "build/campaign-map-research"
sys.path.insert(0, str(DATA / "deps"))
import shapefile
import shapely as sh
from shapely.geometry import shape
from shapely.affinity import affine_transform

ADMIN_HASH = "efc59726337323058f9446210adc96673179cd344e053666ee3d28cb58ba2b05"
RED = {"Fujian", "Zhejiang", "Guangdong", "Jiangxi"}


def main(poly):
    return max(sh.get_parts(poly), key=lambda p: p.area)


def center(poly):
    return sh.maximum_inscribed_circle(main(poly), tolerance=200 * SCALE).coords[0]


def geography():
    source = DATA / "admin1.zip"
    if hashlib.sha256(source.read_bytes()).hexdigest() != ADMIN_HASH:
        raise ValueError("Unrecognised Natural Earth admin 1 archive")
    west, south, east, north = BOUNDS
    sx, sy = WORLD / (east - west), WORLD / (north - south)

    def world(poly):
        return affine_transform(poly, [sx, 0, 0, -sy, -sx * west, sy * north])

    clip = sh.box(*BOUNDS)
    land = {}
    with shapefile.Reader(str(source)) as reader:
        for sr in reader.iterShapeRecords(bbox=BOUNDS):
            geom = shape(sr.shape.__geo_interface__) & clip
            if not geom.area:
                continue
            label = sr.record.name
            if label in RED:
                geom = main(geom)
            land[label] = world(geom)
    assert len(land) == 27 and RED <= land.keys()
    polygons = sh.coverage_simplify(list(land.values()), 1700 * SCALE)
    land = dict(zip(land, polygons))
    ocean = sh.box(0, 0, WORLD, WORLD) - sh.union_all(polygons)
    sea = sea_zones(ocean, BOUNDS, world)
    zones = {**land, **sea}
    assert abs(sum(p.area for p in zones.values()) / WORLD**2 - 1) < 0.0001
    assert all(p.is_valid and p.area for p in zones.values())
    return zones


def sea_zones(ocean, bounds, world):
    west, south, east, north = bounds
    sea = {}
    # The three cross-sections track the coastal slope, with four cells across.
    levels = [
        (25.65, 119.61, 121.64),
        (24.65, 118.62, 120.96),
        (23.65, 117.54, 120.41),
        (22.5, 116.77, 120.51),
    ]

    def row(level):
        lat, x0, x1 = level
        return [(x, lat) for x in [west, *np.linspace(x0, x1, 5)[1:]]]

    for r, (hi, lo) in enumerate(zip(levels, levels[1:])):
        top, bot = row(hi), row(lo)
        for c in range(4):
            quad = sh.Polygon([top[c], top[c + 1], bot[c + 1], bot[c]])
            sea[f"Strait {chr(65 + r)}{c + 1}"] = ocean & world(quad)
    sea["North"] = ocean & world(sh.box(west, levels[0][0], east, north))
    sea["South"] = ocean & world(sh.box(west, south, east, levels[-1][0]))
    sea["East"] = ocean - world(
        sh.Polygon([row(levels[0])[0]] + [row(v)[-1] for v in levels] + [row(levels[-1])[0]])
    )
    sea["East"] &= world(sh.box(west, levels[-1][0], east, levels[0][0]))
    return sea


def routes(zones, *, same_side=True):
    # The rotation of a retail SectorLink follows its shared border tangent.
    paths = []
    for name, a in zones.items():
        for other, b in zones.items():
            if other <= name or (same_side and (name in RED) != (other in RED)):
                continue
            edges = sh.line_merge(a.boundary.intersection(b.boundary))
            if edges.is_empty:
                continue
            line = max(sh.get_parts(edges), key=lambda p: p.length)
            if line.length < 18000 * SCALE:
                continue
            for t in (0.5, 0.3, 0.7, 0.15, 0.85):
                pt = line.interpolate(t, normalized=True)
                x, y = pt.coords[0]
                diff = np.subtract(
                    line.interpolate(t * line.length + 4500 * SCALE).coords[0],
                    line.interpolate(t * line.length - 4500 * SCALE).coords[0],
                )
                angle = math.atan2(diff[1], diff[0])
                normal = np.array([-math.sin(angle), math.cos(angle)]) * 12000 * SCALE
                ends = [sh.Point([x, y] + sgn * normal) for sgn in (1, -1)]
                if all(any(p.contains(e) for e in ends) for p in (a, b)):
                    paths.append((name, other, (x, y), angle))
                    break
    return paths


def preview(zones, paths, facilities, work, rows):
    from eastern import WIDTH

    size = 1800
    frame = Image.new("RGB", (round(size * WIDTH / WORLD), size), "#19364a")
    draw = ImageDraw.Draw(frame)

    def point(p):
        return tuple(round(z * size / WORLD) for z in p)

    for i, (name, poly) in sorted(
        enumerate(zones.items()), key=lambda r: rows[r[1][0]]["terrain"] != "sea"
    ):
        base = (
            (168, 78, 66)
            if rows[name]["side"] == "red"
            else (50, 112, 163)
            if rows[name]["terrain"] == "land"
            else (27, 61, 82)
        )
        color = tuple(c + (i % 3) * 7 for c in base)
        for part in sh.get_parts(poly):
            if part.area > 1:
                draw.polygon(
                    list(map(point, part.exterior.coords)),
                    fill=color,
                    outline="#9abaca",
                    width=2,
                )
                for ring in part.interiors:
                    draw.line(list(map(point, ring.coords)), fill="#9abaca", width=2)
    for a, b, xy, angle in paths:
        delta = np.array([-math.sin(angle), math.cos(angle)]) * 10500 * SCALE
        draw.line([point(xy - delta), point(xy + delta)], fill="#ffd096", width=4)
    for name, poly in zones.items():
        x, y = point(rows[name]["center"])
        label = name.replace("Strait ", "")
        if name in ("Chiayi", "Hsinchu") and name + " City" in zones:
            label += " Co."
        elif name not in ("Chiayi City", "Hsinchu City"):
            label = label.replace(" City", "")
        sz = 13 if poly.area < 1.4e10 * SCALE**2 else 19
        draw.text(
            (x, y),
            label,
            font=ImageFont.truetype("arialbd.ttf", sz),
            anchor="mm",
            fill="white",
            stroke_width=2,
            stroke_fill="#193447",
        )
    for kind, name, xy in facilities:
        x, y = point(xy)
        draw.rectangle((x - 10, y - 11, x + 10, y + 11), fill="#f9d391")
        draw.text(
            (x, y),
            {"seaAirport": "T", "navalRefit": "R"}.get(kind, kind[0].upper()),
            font=ImageFont.truetype("arialbd.ttf", 15),
            anchor="mm",
            fill="#192c3b",
        )
    frame.save(work / "board.png")


# Dummy game infrastructure. Offsets are relative to each region's inscribed circle.
SITES = [
    (202, "Port", "Fujian"),
    (163, "Airport", "Guangdong"),
    (268, "Port", "Kaohsiung City"),
    (175, "Airport", "Hualien"),
]


def sites(zones):
    facilities = []
    for oid, kind, title in SITES:
        circle = sh.maximum_inscribed_circle(main(zones[title]), tolerance=200 * SCALE)
        x, y = circle.coords[0]
        pos = (x + circle.length * 0.6, y + circle.length * 0.38)
        if kind == "Port":
            coast = main(zones[title]).boundary.intersection(
                sh.union_all(list(zones.values())[27:]).boundary
            )
            inner = main(zones[title]).buffer(-14500 * SCALE)
            shore = sh.shortest_line(sh.Point(x, y), coast).coords[-1]
            pos = sh.shortest_line(sh.Point(shore), inner).coords[-1]
        assert zones[title].contains(sh.Point(pos))
        facilities.append((kind, title, pos))
    return facilities
