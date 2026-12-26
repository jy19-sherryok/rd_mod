"""Build the Taipei working draft. Never bake, install, or touch a game directory."""

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

from workspace import OUT, SRC
from extract import (
    WIDTH as W,
    HEIGHT as H,
    BOUNDS,
    LEFT,
    TOP,
    ROADS,
    CRS,
    unproject,
    extract,
)
import cv2
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.warp import reproject, Resampling
from PIL import Image
import shapely as geo

NATIVE = OUT / "Taipei"
CASE = 655360
SCALE = 2 * CASE / 17600
MARGIN = 180
LEFT_PAD = 1300
NX, NY = W // 10, H // 10
GX, GY = 477, 346
AFF = rasterio.transform.from_bounds(*BOUNDS, NX, NY)
LOCAL = rasterio.Affine.scale(10, 10)


def raster(path, bands, *, transform=AFF, crs=CRS):
    result = np.full((bands, NY, NX), np.nan, dtype="f4")
    with rasterio.open(path) as source:
        for i, a in enumerate(result):
            reproject(
                rasterio.band(source, i + 1),
                a,
                dst_transform=transform,
                dst_crs=crs,
                dst_nodata=np.nan,
                resampling=Resampling.bilinear,
            )
    return result[0] if bands == 1 else result.transpose(1, 2, 0)


def mask(polys):
    return rasterize(polys, (NY, NX), transform=LOCAL, dtype="uint8").astype(bool)


def soften(a, r):
    return cv2.GaussianBlur(a.astype("f4"), (0, 0), r)


def terrain(groups):
    satellite = raster(SRC / "TCI.tif", 3)
    dem = np.fmax(*[raster(f, 1) for f in sorted(SRC.glob("Copernicus*DEM.tif"))])
    assert np.isfinite(dem).all()
    satellite = np.nan_to_num(satellite)
    Image.fromarray(np.uint8(satellite)).save(OUT / "satellite.jpg", quality=95)
    water = mask(groups["water"] + groups["riverbank"])
    # Keep connected waterways. Small isolated pools create unreachable navigation islands.
    water = cv2.morphologyEx(
        water.astype("u1"),
        cv2.MORPH_CLOSE,
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)),
    )
    _, labels, stats, _ = cv2.connectedComponentsWithStats(water)
    water = (labels > 0) & (stats[labels, cv2.CC_STAT_AREA] > 1600)
    water = soften(water, 1.3) > 0.42
    air = mask(groups["aerodrome"])
    parks = mask(groups["park"])
    urban = mask(
        sum(
            [groups[k] for k in ("residential", "industrial", "commercial", "retail")],
            [],
        )
    )
    r, g, b = satellite.transpose(2, 0, 1)
    veg = soften(2 * g - r - b, 1.3)
    trees = (veg > 9) & ~urban & ~water & ~air
    built = soften(urban | ((veg < 6) & (g > 65)), 4) > 0.38
    # The DSM includes towers and tree crowns. Use a local ground envelope in town.
    floor = cv2.morphologyEx(
        dem, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (29, 29))
    )
    city = soften(built | urban | air, 4).clip(0, 1)
    z = soften(dem * (1 - city) + floor * city, 2.4).clip(5, 1000)
    z[air] = 9
    dist = cv2.distanceTransform((~water).astype("uint8"), cv2.DIST_L2, 5)
    z = np.minimum(z, 4 + dist * 5)
    z[water] = 0
    # Relief shading is baked only into the preview colour, never into the DEM.
    dy, dx = np.gradient(soften(z, 2), 10)
    light = ((dx + dy) * 0.50 + 0.95) / np.sqrt(1 + dx * dx + dy * dy)
    colors = np.full_like(satellite, [130, 149, 99])
    colors[trees] = [65, 107, 79]
    colors[urban | built] = [164, 160, 140]
    colors[parks] = [110, 146, 95]
    colors[air] = [149, 164, 103]
    colors = soften(colors, 1.6)
    colors = colors * (0.68 + 0.34 * light[..., None]) + (
        (satellite.clip(10, 215) - 90) * 0.24
    )
    colors[(dist > 0) & (dist < 2.3)] = [172, 166, 128]
    channel = cv2.distanceTransform(water.astype("uint8"), cv2.DIST_L2, 5)
    colors[water] = [49, 112, 132] + np.exp(-channel[water, None] / 3) * [42, 42, 33]
    # Preserve the actual runway. It is not part of the highway graph.
    for kind, width in [("taxiway", 3), ("runway", 6)]:
        for track in groups[kind]:
            if kind == "runway" and track.length < 500:
                continue
            pts = np.int32(np.array(track.coords) / 10)
            cv2.polylines(colors, [pts], False, (79, 85, 84), width)
            if kind == "runway":
                for i in range(10, int(track.length) - 10, 80):
                    a, b = [
                        tuple(np.int32(track.interpolate(t).coords[0]) / 10)
                        for t in (i, i + 40)
                    ]
                    cv2.line(
                        colors,
                        tuple(map(int, a)),
                        tuple(map(int, b)),
                        (220, 219, 192),
                        1,
                    )
    color = Image.fromarray(np.uint8(colors.clip(0, 255)))
    color.save(OUT / "terrain.jpg", quality=94, subsampling=0)
    water.astype("u1").tofile(OUT / "water.u8")
    return z, water, air, parks, urban, trees, color


def editor_height(z, folder=OUT):
    # Grid samples are at vertices, including both edge rows and columns.
    grid = cv2.remap(
        np.maximum(0, z),
        *np.meshgrid(
            np.linspace(-0.5, NX - 0.5, GX, dtype="f4"),
            np.linspace(-0.5, NY - 0.5, GY, dtype="f4"),
        ),
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )
    grid.astype("<f4").tofile(folder / "terrain.f32")


def road_layer(groups):
    roads = []
    for kind, width in ROADS.items():
        for segment in geo.get_parts(
            geo.line_merge(geo.multilinestrings(groups[kind]))
        ):
            if segment.length < (
                200 if kind == "tertiary" else 45 if kind == "secondary" else 20
            ):
                continue
            pts = np.array(segment.simplify(8).coords).round(1).tolist()
            roads.append(
                dict(id=f"r{len(roads) + 1}", kind=kind, width=width, points=pts)
            )
    return roads


def native_textures(z, color, roads, folder=NATIVE, *, open_sea=False, cases=(3, 2)):
    nx, ny = cases
    w, h = nx * 1024, ny * 1024

    # Fit the same capture inside the world grid with non-playable margins.
    def padded(im, w, h):
        pad = round(h * MARGIN / (H + MARGIN * 2))
        px = round(w * LEFT_PAD / (W + 2 * LEFT_PAD))
        a = np.asarray(im.resize((w - 2 * px, h - 2 * pad), Image.Resampling.BILINEAR))
        return Image.fromarray(
            np.pad(
                a, [(pad, pad), (px, px)] + ([(0, 0)] if a.ndim == 3 else []), "edge"
            )
        )

    heights = 35 + soften(z, 0.65) * 0.51
    hm = Image.fromarray(
        np.round(heights / 686 * 65535).clip(0, 65535).astype("uint16")
    )
    raster = np.array(padded(hm, w, h))
    # WaterBody_Mark is relative to its local bed. Give each connected pool
    # a submerged zero datum, including shallow tributaries after resampling.
    wet = (raster < round(35 * 65535 / 686)).astype("u1")
    _, labels, stats, _ = cv2.connectedComponentsWithStats(wet)
    depth = cv2.distanceTransform(wet, cv2.DIST_L2, 5)
    # Open water can reach the outer edge. Keep the marker and datum patch inside.
    if open_sea:
        depth[:32] = depth[-32:] = 0
        depth[:, :32] = depth[:, -32:] = 0
    marks = []
    for i in range(1, len(stats)):
        if stats[i, cv2.CC_STAT_AREA] < 500:
            continue
        y, x = np.unravel_index(np.argmax(depth * (labels == i)), depth.shape)
        if depth[y, x] < 4 or min(x, y, w - 1 - x, h - 1 - y) < 4:
            continue
        patch = raster[y - 3 : y + 4, x - 3 : x + 4]
        yy, xx = np.mgrid[-3:4, -3:4]
        patch[:] = np.rint(patch * np.clip(np.hypot(yy, xx) - 2.9, 0, 1)).astype(
            "uint16"
        )
        marks.append([int(x * 640 + 320), int(y * 640 + 320)])
    Image.fromarray(raster).save(folder / "HeightMap.png")
    (folder / "water.json").write_text(json.dumps(marks))
    padded(color, w // 2, h // 2).save(folder / "Div_map.webp", lossless=True)
    for f in ["Splat_map.png", "sdb.png"]:
        Image.new("RGB", (w, h)).save(folder / f)
    preview = np.array(color)
    for r in roads:
        cv2.polylines(
            preview,
            [np.int32(np.array(r["points"]) / 10)],
            False,
            (210, 198, 169),
            max(1, round(r["width"] / 10)),
            cv2.LINE_AA,
        )
    im = padded(Image.fromarray(preview), 1024, 768 if nx == 4 else 684)
    im.save(folder / "Preview.webp", quality=95)
    im.resize((512, 384 if nx == 4 else 342)).save(
        folder / "Minimap.webp", lossless=True
    )
    im.resize((424, 318 if nx == 4 else 272), Image.Resampling.LANCZOS).save(
        folder / "Overview.webp", quality=95
    )
    return {
        "cases": list(cases),
        "insetXMetres": LEFT_PAD,
        "worldUnitsPerMeter": SCALE,
        "insetYMetres": MARGIN,
        "WaterHeightInLBU": 35,
        "heightmap": [w, h],
        "LBUPerMeter": 0.51,
    }


def native_items(
    roads,
    sites,
    groups,
    trees,
    water,
    routes,
    spans,
    *,
    folder=NATIVE,
    sources=SRC,
    scale_x=None,
):
    import zstandard

    sys.path[:0] = [
        str(Path(__file__).resolve().parents[1]),
        str(Path(__file__).resolve().parents[2] / "controller"),
    ]
    from scenario_io import Edat
    from shoreline_items import Items
    import os

    game = Path(os.environ.get("WARNO_DIR", "D:/SteamLibrary/steamapps/common/WARNO"))
    archive = max(
        (game / "Data/PC").glob("*/Maps/_1x1_Urban_Details.dat"),
        key=lambda p: int(p.parents[1].name),
    )
    raw = Edat(archive).get("Items.sav")
    if raw[44:48] == bytes.fromhex("28b52ffd"):
        raw = bytearray(raw[:40]) + zstandard.decompress(raw[44:])
        raw[12:16] = bytes(4)
    path = sources / "urban.ndfbin"
    path.write_bytes(raw)
    items = Items(path)

    def world(pts):
        return [
            ((x + LEFT_PAD) * (scale_x or SCALE), (y + MARGIN) * SCALE) for x, y in pts
        ]

    from city import housing, roads_and_bridges

    zones = sites
    housing(items, world, zones)
    bridges = roads_and_bridges(items, world, routes, spans)
    for x, y in json.loads((folder / "water.json").read_text()):
        items.point("WaterBody_Mark", x, y, 35 * 215)
    for track in groups["runway"] + groups["taxiway"]:
        if track.length < 25:
            continue
        p = track.simplify(5).buffer(
            28 if track.length > 2400 else 10, cap_style="flat"
        )
        if p.geom_type == "Polygon" and not p.interiors:
            items.path(
                "Filler_Asphalt_Grey",
                world(list(p.simplify(3).exterior.coords)[:-1]),
                surface=True,
            )
    forest = np.uint8(soften(trees, 7) > 0.75)
    for r in roads:
        cv2.polylines(forest, [np.int32(np.array(r["points"]) / 10)], False, 0, 13)
    forest[water] = 0
    for block in zones:
        pts = np.int32(np.asarray(block["points"]) / 10)
        cv2.fillPoly(forest, [pts], 0)
        cv2.polylines(forest, [pts], True, 0, 11)
    # Small tiles avoid surfaces with negative rings unsupported by the source path format.
    for j in range(0, NY, 80):
        for i in range(0, NX, 80):
            contours, desc = cv2.findContours(
                forest[j : j + 80, i : i + 80], cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE
            )
            for idx, c in enumerate(contours):
                if cv2.contourArea(c) < 450 or desc[0, idx, 2] != -1:
                    continue
                pts = (cv2.approxPolyDP(c, 2, True).reshape(-1, 2) + [i, j]) * 10 + 5
                if len(pts) > 2 and geo.Polygon(pts).is_valid:
                    items.path("Multifiller_Forest", world(pts), surface=True)
    report = items.save(folder / "Items.sav")
    assert report["districts"] == sum(len(b["cells"]) for b in zones)
    report["bridges"] = bridges
    report["blocks"] = len(zones)
    return report, zones


def build():
    NATIVE.mkdir(parents=True, exist_ok=True)
    cache = SRC / "vectors.json"
    if not cache.exists() or json.loads(cache.read_text())[0] != list(BOUNDS):
        extract()
    groups = defaultdict(list)
    for kind, _, hexdata in json.loads(cache.read_text())[1]:
        groups[kind].extend(geo.get_parts(geo.from_wkb(hexdata)))
    roads = road_layer(groups)
    z, water, air, parks, urban, trees, color = terrain(groups)
    from city import crossings, layout, thin_roads
    from grading import earthworks
    from rasterio.features import shapes

    sites = layout(roads, z, water, air, parks, urban)
    original_count = len(roads)
    roads = thin_roads(roads, sites)
    river = geo.union_all(
        [
            geo.geometry.shape(p).simplify(6)
            for p, k in shapes(water.astype("u1"), mask=water, transform=LOCAL)
            if k
        ]
    )
    spans = crossings(roads, river)
    from streets import network

    routes = network(roads, river, spans, sites)
    corridors = [
        dict(points=list(line.coords), width=14 * width) for width, line in routes
    ]
    decks = [d.coords for pieces in spans.values() for a, b, d in pieces]
    z = earthworks(z, water, air, corridors, decks)
    editor_height(z)
    native = native_textures(z, color, corridors)
    report, zones = native_items(corridors, sites, groups, trees, water, routes, spans)
    report.update(native)
    report["before_thinning"] = original_count
    report["stage"] = (
        "Source layers only. Requires an official map project, baking and bridge/nav checks."
    )
    (NATIVE / "source.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    level = {
        "name": "台北",
        "width": W,
        "height": H,
        "grid": [GX, GY],
        "crs": CRS,
        "origin": [LEFT, TOP],
        "axes": "metres east and south from upper left",
        "nw": unproject.transform(LEFT, TOP),
        "se": unproject.transform(LEFT + W, TOP - H),
        "roads": roads,
        "blocks": zones,
        "bridges": report["bridges"],
        "native": native,
    }
    h = hashlib.sha256(json.dumps(level, sort_keys=True).encode())
    h.update((OUT / "terrain.f32").read_bytes())
    level["id"] = "taipei-" + h.hexdigest()[:16]
    (OUT / "map.json").write_text(
        json.dumps(level, ensure_ascii=False, separators=(",", ":")), encoding="utf8"
    )
    print(
        level["id"],
        len(roads),
        "roads,",
        len(zones),
        "districts,",
        z.min(),
        z.max(),
        "m",
        report["inventory"],
    )


if __name__ == "__main__":
    build()
