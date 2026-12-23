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
SCALE = 4 * CASE / W
MARGIN = (3 * CASE / SCALE - H) / 2
NX, NY = W // 10, H // 10
GX, GY = 477, 346
AFF = rasterio.transform.from_bounds(*BOUNDS, NX, NY)
LOCAL = rasterio.Affine.scale(10, 10)


def raster(path, bands):
    result = np.full((bands, NY, NX), np.nan, dtype="f4")
    with rasterio.open(path) as source:
        for i, a in enumerate(result):
            reproject(
                rasterio.band(source, i + 1),
                a,
                dst_transform=AFF,
                dst_crs=CRS,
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
    # Grid samples are at vertices, including both edge rows and columns.
    grid = cv2.remap(
        z,
        *np.meshgrid(
            np.linspace(-0.5, NX - 0.5, GX, dtype="f4"),
            np.linspace(-0.5, NY - 0.5, GY, dtype="f4"),
        ),
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )
    grid.astype("<f4").tofile(OUT / "terrain.f32")
    water.astype("u1").tofile(OUT / "water.u8")
    return z, water, air, parks, urban, trees, color


def road_layer(groups):
    roads = []
    for kind, width in ROADS.items():
        for segment in geo.get_parts(
            geo.line_merge(geo.multilinestrings(groups[kind]))
        ):
            if segment.length < (
                540 if kind == "tertiary" else 145 if kind == "secondary" else 20
            ):
                continue
            pts = np.array(segment.simplify(8).coords).round(1).tolist()
            roads.append(
                dict(id=f"r{len(roads) + 1}", kind=kind, width=width, points=pts)
            )
    return roads


def districts(roads, z, water, air, parks, urban):
    # Choose sparse playable groups. Fit the entire stock district inside a clear footprint.
    no_build = (water | air | parks).astype("u1")
    for r in roads:
        cv2.polylines(
            no_build,
            [np.int32(np.array(r["points"]) / 10)],
            False,
            1,
            round(r["width"] / 10) + 1,
        )
    clearance = cv2.distanceTransform(1 - no_build, cv2.DIST_L2, 5)
    slope = cv2.dilate(z, np.ones((13, 13), "u1")) - cv2.erode(
        z, np.ones((13, 13), "u1")
    )
    candidates = (clearance > 7.4) & urban & (slope < 20)
    candidates[:9, :] = candidates[-9:, :] = False
    candidates[:, :9] = candidates[:, -9:] = False
    rng = np.random.default_rng(40)
    zones = []
    # One stock two-house group per spaced site, no overlap between neighbours.
    for j in range(0, NY, 40):
        for i in range(0, NX, 40):
            ys, xs = np.where(candidates[j : j + 40, i : i + 40])
            if not len(ys):
                continue
            q = rng.integers(len(ys))
            x, y = int(i + xs[q]), int(j + ys[q])
            cv2.circle(candidates.view("u1"), (x, y), 24, 0, -1)
            zones.append([x * 10 + 5, y * 10 + 5])
    print("Selected", len(zones), "housing sites")
    return zones


def native_textures(z, water, color, roads):
    # A 4:3 case grid needs a narrow non-playable lip above and below the requested frame.
    def padded(im, w, h):
        pad = round(h * MARGIN / (H + MARGIN * 2))
        a = np.asarray(im.resize((w, h - 2 * pad), Image.Resampling.BILINEAR))
        return Image.fromarray(
            np.pad(a, [(pad, pad), (0, 0)] + ([(0, 0)] if a.ndim == 3 else []), "edge")
        )

    bed = cv2.distanceTransform(water.astype("u1"), cv2.DIST_L2, 5)
    heights = np.where(water, np.maximum(0, 27 - 6 * bed), 35 + z * 0.51)
    hm = Image.fromarray(
        np.round(heights / 686 * 65535).clip(0, 65535).astype("uint16")
    )
    padded(hm, 4096, 3072).save(NATIVE / "HeightMap.png")
    padded(color, 2048, 1536).save(NATIVE / "Div_map.webp", lossless=True)
    for f in ["Splat_map.png", "sdb.png"]:
        Image.new("RGB", (4096, 3072)).save(NATIVE / f)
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
    im = padded(Image.fromarray(preview), 1024, 768)
    im.save(NATIVE / "Preview.webp", quality=95)
    im.resize((512, 384)).save(NATIVE / "Minimap.webp", lossless=True)
    im.resize((424, 272), Image.Resampling.LANCZOS).save(
        NATIVE / "Overview.webp", quality=95
    )
    return {
        "cases": [4, 3],
        "worldUnitsPerMeter": SCALE,
        "insetYMetres": MARGIN,
        "WaterHeightInLBU": 35,
        "heightmap": [4096, 3072],
        "LBUPerMeter": 0.51,
    }


def native_items(roads, sites, groups, trees, water):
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
    path = SRC / "urban.ndfbin"
    path.write_bytes(raw)
    items = Items(path)

    def world(pts):
        return [(x * SCALE, (y + MARGIN) * SCALE) for x, y in pts]

    source = items.ndf.read(76)[0]
    assert source["SurfaceSceneryDescriptor"] == "Selection_Zone"
    assert [
        items.ndf.read(i)[0]["SceneryDescriptor"] for i in [13300, 13310, 13315]
    ] == ["Dio_Pavilion_Urban_19", "Dio_Pavilion_Urban_15", "tag_Mid_District"]
    shape = (np.array(source["Positions"]) - source["SurfaceCenterAxeT"])[:, :2] / SCALE
    assert np.max(np.linalg.norm(shape, axis=1)) < 73
    zones = []
    for site in sites:
        items.district(*world([site])[0])
        zones.append(
            {"id": f"b{len(zones) + 1}", "points": (shape + site).round(2).tolist()}
        )
    for r in roads:
        points = world(r["points"])
        items.path(
            "MultiLine_RoadBitumen" + ("_Small" if r["width"] < 22 else ""), points
        )
        items.path("Road", points)
    # Put water marks inside representative submerged samples of major water bodies.
    parts = geo.get_parts(geo.union_all(groups["water"] + groups["riverbank"]))
    for poly in parts:
        if poly.area < 60000:
            continue
        p = poly.buffer(-20).representative_point()
        if not p.is_empty:
            items.point("WaterBody_Mark", *world(p.coords)[0], 35 * 215)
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
    for x, y in sites:
        cv2.circle(forest, (x // 10, y // 10), 11, 0, -1)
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
    report = items.save(NATIVE / "Items.sav")
    assert report["districts"] == len(zones)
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
    sites = districts(roads, z, water, air, parks, urban)
    native = native_textures(z, water, color, roads)
    report, zones = native_items(roads, sites, groups, trees, water)
    report.update(native)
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
