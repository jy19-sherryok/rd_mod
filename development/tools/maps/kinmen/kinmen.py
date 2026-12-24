"""Generate Kinmen and Penghu source maps with read-only 3D editor previews."""

from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys

import argparse
from prepare import CRS, HEIGHT, WORK, WIDTH, PROJECT, TILES, dem_name
import cv2
import numpy as np
from PIL import Image
import pyproj
import rasterio
from rasterio.features import shapes
import shapely as geo
from shapely.affinity import affine_transform

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "taipei"))
import build as base  # noqa: E402
from city import layout, partition, rings  # noqa: E402
from grading import earthworks  # noqa: E402
from streets import network  # noqa: E402

ROAD = {
    "trunk": 28,
    "primary": 24,
    "secondary": 22,
    "tertiary": 14,
    "residential": 10,
    "unclassified": 10,
}
LABELS = [
    ("Lieyu", 118.238, 24.427),
    ("Kinmen Bridge", 118.278, 24.462),
    ("Jincheng", 118.32, 24.433),
    ("Shuitou", 118.297, 24.412),
    ("Cihu", 118.305, 24.468),
    ("Guningtou", 118.314, 24.482),
    ("Shangyi", 118.362, 24.429),
    ("Qionglin", 118.373, 24.459),
    ("Taiwu", 118.417, 24.461),
    ("Jinhu", 118.414, 24.44),
    ("Shamei", 118.414, 24.487),
    ("Jinsha", 118.445, 24.484),
    ("Liaoluo", 118.433, 24.408),
]


PENGHU_LABELS = [
    ("Magong", 119.565, 23.568),
    ("Xiyu", 119.51, 23.60),
    ("Baisha", 119.59, 23.654),
    ("Wang'an", 119.505, 23.37),
    ("Qimei", 119.431, 23.201),
    ("Jibei", 119.612, 23.74),
    ("Huxi", 119.65, 23.585),
    ("Dongji", 119.672, 23.257),
    ("Huayu", 119.326, 23.403),
]


class Frame:
    def __init__(self, area):
        self.area = area
        self.region = area.split("-")[0]
        self.src = WORK / "sources" / self.region
        self.out = WORK / "build" / area
        self.native = self.out / self.region.capitalize()
        if area == "kinmen":
            self.name = "Kinmen Crossing"
            self.labels = LABELS
            self.projection = rasterio.Affine(1.8, 0, 612030, 0, -1.8, 2721416)
            self.bearing = 0
        elif area == "penghu-core":
            self.name = "Penghu Inner Sea"
            self.labels = [label for label in PENGHU_LABELS if 23.49 < label[2] < 23.70]
            self.projection = rasterio.Affine(1.7, 0, 743270, 0, -1.7, 2626139)
            self.bearing = 0
        else:
            self.name = "Penghu Sound"
            self.labels = PENGHU_LABELS
            self.projection = rasterio.Affine(0, 3.6, 726430, 3.6, 0, 2556860)
            self.bearing = 90
        self.scale = math.hypot(self.projection.a, self.projection.d)

    def local(self, x, y):
        return (~self.projection) * PROJECT.transform(x, y)


def geography(frame):
    rows = json.loads((frame.src / "utm.json").read_text(encoding="utf8"))
    transform = ~frame.projection
    extent = geo.box(0, 0, WIDTH, HEIGHT)
    layers = defaultdict(list)
    for k, kind, name, wkb in rows:
        if name in ("金門大橋", "澎湖跨海大橋", "中正橋", "永安橋"):
            key = "crossing/" + name
        elif k == "highway":
            key = "road/" + kind
        else:
            key = kind
        geom = affine_transform(
            geo.from_wkb(wkb),
            [
                transform.a,
                transform.b,
                transform.d,
                transform.e,
                transform.c,
                transform.f,
            ],
        )
        if extent.contains(geom):
            layers[key].append(geom)
    return layers


def long_bridge(parts, scale, name):
    # The main span is recorded as two opposing lanes with identical endpoints.
    # Average the lanes in the direction of increasing easting, then join the ramps.
    groups = defaultdict(list)
    for line in parts:
        if line.coords[0] > line.coords[-1]:
            line = line.reverse()
        groups[line.coords[0], line.coords[-1]].append(line)
    runs = []
    for lanes in groups.values():
        if len(lanes) == 1:
            runs.append(lanes[0])
            continue
        if len(lanes) != 2 or lanes[0].hausdorff_distance(lanes[1]) > 50:
            raise ValueError("Unexpected bridge alignment")
        t = np.linspace(0, 1, 40)
        samples = [
            geo.get_coordinates(geo.line_interpolate_point(line, t, normalized=True))
            for line in lanes
        ]
        runs.append(geo.LineString(np.mean(samples, axis=0)))
    deck = geo.line_merge(geo.MultiLineString(runs))
    if deck.geom_type != "LineString" or not deck.is_simple:
        raise ValueError("Disconnected or folded bridge: " + name)
    if name == "金門大橋" and not 4800 < deck.length * scale < 5500:
        raise ValueError("Unexpected Kinmen deck length")
    if deck.coords[0] > deck.coords[-1]:
        deck = deck.reverse()
    return geo.LineString(np.round(deck.simplify(3).coords, 5))


def islands(layers):
    shore = geo.union_all(layers["coastline"])
    faces = geo.get_parts(geo.polygonize(geo.get_parts(shore)))
    return sorted(faces, key=lambda p: -p.area)


def sources(frame, layers, faces):
    transform = frame.projection * base.LOCAL

    def read(stem, n):
        return base.raster(frame.src / (stem + ".tif"), n, transform=transform, crs=CRS)

    dem = read(dem_name(frame.region), 1)
    sat = np.full((*dem.shape, 3), np.nan, "f4")
    for stem, _ in TILES[frame.region]:
        tile = read(stem, 3)
        sat = np.where(np.isfinite(sat), sat, tile)
    kept = [p for p in faces if p.area > 3500]
    coast = geo.union_all(kept)
    for key in (
        "runway",
        "taxiway",
        "aerodrome",
        "residential",
        "commercial",
        "industrial",
    ):
        layers[key] = [q for q in layers[key] if coast.covers(q.representative_point())]
    land = base.mask(kept)
    ponds = [p for p in layers["water"] if p.area > 24000]
    lakes = base.mask(ponds) if ponds else np.zeros_like(land)
    land = base.soften(land & ~lakes, 1.1) > 0.52
    # Leave a dry landing for the rails after resampling the narrow causeways.
    for key, parts in layers.items():
        if not key.startswith("crossing/"):
            continue
        line = long_bridge(parts, frame.scale, key.split("/")[1])
        coords = np.array(line.coords)
        for start, p in ((coords[0], coords[1]), (coords[-1], coords[-2])):
            unit = (start - p) / np.linalg.norm(start - p)
            land |= base.mask([geo.LineString([start, start + unit * 115]).buffer(53)])
    if np.any(land & (~np.isfinite(dem) | ~np.isfinite(sat).any(axis=2))):
        raise ValueError("Incomplete island coverage")
    sat = np.where(np.isfinite(sat), sat, np.array([29, 66, 91], "f4"))
    dem = np.nan_to_num(dem, copy=False)
    Image.fromarray(np.uint8(sat)).save(frame.out / "satellite.jpg", quality=95)
    urban = base.mask(
        layers["residential"] + layers["industrial"] + layers["commercial"]
    )
    air = base.mask(layers["aerodrome"])
    parks = base.mask(layers["park"])
    forest = base.mask(layers["forest"] + layers["wood"])
    r, g, b = sat.transpose(2, 0, 1)
    built = (r + g + b > 343) & (2 * g - r - b < 12) & (r - b < 46)
    urban |= (base.soften(built, 4) > 0.32) & land & ~air & ~parks & ~forest
    trees = (
        (forest | ((base.soften(2 * g - r - b, 1.8) > 17) & (g < 90)))
        & land
        & ~air
        & ~urban
    )
    floor = cv2.morphologyEx(
        dem, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))
    )
    weight = base.soften(urban, 4) * 0.45 + 0.45
    z = (base.soften(dem * (1 - weight) + floor * weight, 1.8) / frame.scale).clip(
        5, 500
    )
    z[~land] = 0
    return z, ~land, air, parks, urban, trees, sat


def road_network(frame, layers, water, urban):
    wet = geo.union_all(
        [
            geo.geometry.shape(p).simplify(4)
            for p, k in shapes(water.astype("u1"), mask=water, transform=base.LOCAL)
            if k
        ]
    )
    spans = {}
    for name, parts in layers.items():
        if name.startswith("crossing/"):
            n = name.split("/")[1]
            deck = long_bridge(parts, frame.scale, n)
            spans[n] = [(0, deck.length, deck)]
    roads = []
    for kind, width in ROAD.items():
        for part in geo.get_parts(
            geo.line_merge(geo.MultiLineString(layers["road/" + kind]))
        ):
            if part.length < 42:
                continue
            if width == 10:
                x, y = np.int32(
                    np.array(part.interpolate(0.5, normalized=True).coords[0]) / 10
                )
                if part.length < 150 or (
                    part.length < 300
                    and not urban[max(0, y - 6) : y + 7, max(0, x - 6) : x + 7].any()
                ):
                    continue
            roads.append(
                dict(kind=kind, points=list(part.simplify(5).coords), width=width)
            )
    routes = network(roads, wet, spans, [], finish=None)
    return routes, spans, wet


def blocks_for(roads, layers, wet, z, water, air, parks, urban):
    # First occupy street rings, then clip village footprints to road shoulders.
    blocks = layout(roads, z, water, air, parks, urban)
    streets = geo.union_all(
        [geo.LineString(r["points"]).buffer(r["width"] / 2 + 8) for r in roads]
    )
    reserve = geo.union_all(
        [
            streets,
            wet.buffer(36),
            *layers["aerodrome"],
            *layers["park"],
            *[geo.Polygon(b["points"]).buffer(12) for b in blocks],
        ]
    )
    hamlets = [
        geo.geometry.shape(p).simplify(9)
        for p, k in shapes(urban.astype("u1"), mask=urban, transform=base.LOCAL)
        if k
    ]
    villages = geo.union_all(hamlets).buffer(18, quad_segs=2).difference(reserve)
    for piece in geo.get_parts(villages):
        if piece.area < 6200 or piece.buffer(-31).is_empty:
            continue
        p = piece.simplify(8).buffer(-4, quad_segs=1).simplify(3)
        if (
            p.geom_type != "Polygon"
            or p.interiors
            or p.intersects(reserve)
            or p.area / p.convex_hull.area < 0.62
        ):
            continue
        if p.area < 4200 or p.buffer(-25).is_empty:
            continue
        if not p.is_valid or len(p.exterior.coords) > 28:
            continue
        cells = partition(p)
        if any(c.area > 75000 or len(c.exterior.coords) > 20 for c in cells):
            continue
        blocks.append(
            dict(
                id=f"b{len(blocks) + 1}",
                points=rings(p),
                cells=[rings(c) for c in cells],
            )
        )
    return blocks


def ground_color(out, layers, z, water, air, urban, trees, sat):
    dry = cv2.distanceTransform((~water).astype("u1"), cv2.DIST_L2, 5)
    depth = cv2.distanceTransform(water.astype("u1"), cv2.DIST_L2, 5)
    dy, dx = np.gradient(base.soften(z.clip(0), 2.5), 10)
    light = np.clip((dx + dy) * 0.75 + 1, 0.69, 1.17)
    a = np.full_like(sat, [154, 157, 100])
    a[base.mask(layers["farmland"])] = [178, 162, 107]
    a[trees] = [73, 114, 75]
    a[urban] = [182, 151, 121]
    a[air] = [150, 156, 103]
    a = base.soften(a, 1.1)
    a = (a + 0.43 * (sat - 88)) * light[..., None]
    sand = base.mask(layers["beach"])
    beach = np.maximum(np.clip(1 - dry / 6, 0, 1), base.soften(sand, 1.6))[..., None]
    a = a * (1 - beach) + beach * ([215, 194, 148] + 0.1 * (sat - 100))
    w = depth[water, None]
    a[water] = (
        [26, 66, 91] + np.exp(-w / 38) * [18, 50, 48] + np.exp(-w / 6) * [37, 47, 35]
    )
    for kind, w in (("taxiway", 2), ("runway", 5)):
        for track in layers[kind]:
            cv2.polylines(
                a, [np.int32(np.array(track.coords) / 10)], False, (91, 91, 84), w
            )
    im = Image.fromarray(np.uint8(a.clip(0, 255)))
    im.save(out / "terrain.jpg", quality=95, subsampling=0)
    water.astype("u1").tofile(out / "water.u8")
    return im


def offshore(water, decks):
    # A planning overlay, distinct from a baked fleet navigation mesh.
    sea = water.astype("u1")
    for deck in decks:
        cv2.polylines(sea, [np.int32(np.array(deck.coords) / 10)], False, 0, 3)
    depth = cv2.distanceTransform(sea, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    _, areas = cv2.connectedComponents((depth >= 100).astype("u1"), connectivity=4)
    if not areas[0, 0]:
        raise ValueError("Outer corner is not open sea")
    clear = areas == areas[0, 0]
    regions = [
        geo.geometry.shape(p).simplify(12)
        for p, k in shapes(clear.astype("u1"), mask=clear, transform=base.LOCAL)
        if k
    ]
    y, x = np.where(~water)
    return dict(
        clearance=1000,
        areaKm2=round(float(clear.sum()) / 10000, 2),
        marginMetres=[
            int(v) * 10
            for v in (x.min(), y.min(), base.NX - 1 - x.max(), base.NY - 1 - y.max())
        ],
        rings=[
            list(r.coords) for poly in regions for r in (poly.exterior, *poly.interiors)
        ],
    )


def build(frame):
    OUT, NATIVE = frame.out, frame.native
    NATIVE.mkdir(parents=True, exist_ok=True)
    layers = geography(frame)
    faces = islands(layers)
    z, water, air, parks, urban, trees, sat = sources(frame, layers, faces)
    routes, spans, wet = road_network(frame, layers, water, urban)
    roads = [
        dict(
            id=f"r{i + 1}",
            points=list(line.coords),
            width=14 * w,
            kind="secondary" if w == 2 else "tertiary",
        )
        for i, (w, line) in enumerate(routes)
    ]
    blocks = blocks_for(roads, layers, wet, z, water, air, parks, urban)
    decks = [span[0][-1] for span in spans.values()]
    z = earthworks(z, water, air, roads, [deck.coords for deck in decks], basin=False)
    color = ground_color(OUT, layers, z, water, air, urban, trees, sat)
    base.editor_height(z, OUT)
    native = base.native_textures(
        z,
        color,
        roads + [dict(points=list(deck.coords), width=24) for deck in decks],
        NATIVE,
        open_sea=True,
    )
    report, _ = base.native_items(
        roads,
        blocks,
        layers,
        trees,
        water,
        routes,
        spans,
        folder=NATIVE,
        sources=frame.src,
    )
    report.update(
        native,
        stage="Draft only. No baked navigation or gameplay test.",
        bridgeMetres=[deck.length for deck in decks],
    )
    (NATIVE / "source.json").write_text(json.dumps(report, indent=2))
    ll = pyproj.Transformer.from_crs(CRS, 4326, always_xy=True)
    level = dict(
        name=frame.name,
        width=WIDTH,
        height=HEIGHT,
        grid=[base.GX, base.GY],
        crs=CRS,
        offshore=offshore(water, decks),
        origin=frame.projection * (0, 0),
        axes="map metres, right and down",
        north=frame.bearing,
        toUTM=list(frame.projection)[:6],
        realMetresPerMapMetre=frame.scale,
        corners=[
            ll.transform(*(frame.projection * q))
            for q in [(0, 0), (WIDTH, 0), (WIDTH, HEIGHT), (0, HEIGHT)]
        ],
        roads=roads,
        blocks=blocks,
        bridges=report["bridges"],
        native=native,
        labels=[[name, *frame.local(x, y)] for name, x, y in frame.labels],
    )
    h = hashlib.sha256(json.dumps(level, sort_keys=True).encode())
    h.update((OUT / "terrain.f32").read_bytes())
    level["id"] = frame.area + "-" + h.hexdigest()[:16]
    (OUT / "map.json").write_text(
        json.dumps(level, separators=(",", ":")), encoding="utf8"
    )
    print(level["id"], len(blocks), report["inventory"], report["bridgeMetres"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "area", choices=[*TILES, "penghu-core"], nargs="?", default="kinmen"
    )
    build(Frame(parser.parse_args().area))
