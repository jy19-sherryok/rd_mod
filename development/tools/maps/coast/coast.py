"""Build a rotated coastal crop. Distance and area use the playable metres grid."""

from geography import WORK, SRC, SITES, project, CRS
from pathlib import Path
import sys
import json
import hashlib
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kinmen"))
import kinmen as km
from kinmen import base, geo, cv2, np, Image, earthworks, shapes
from rasterio import Affine
from shapely.affinity import affine_transform
from rasterio.warp import reproject, Resampling
import rasterio

W, H = 23800, 17240
SCALES = {
    "tamsui": 0.80,
    "keelung": 0.78,
    "tainan": 0.81,
    "kaohsiung": 0.80,
    "okinawa": 0.62,
}


def frame(area):
    lon, lat, bearing = SITES[area]
    s = SCALES[area]
    a = (
        Affine.translation(*project.transform(lon, lat))
        * Affine.rotation(144 - bearing)
        * Affine.scale(s, -s)
    )
    latlon = {
        "okinawa": [(26, 127)],
        "tamsui": [(25, 121)],
        "keelung": [(25, 121)],
        "tainan": [(22, 120), (23, 120)],
        "kaohsiung": [(22, 120)],
    }

    def tile(lat, lon):
        name = f"Copernicus_DSM_COG_10_N{lat}_00_E{lon}_00_DEM.tif"
        return next(
            folder / name
            for folder in (SRC, WORK / "build/terrain-study")
            if (folder / name).exists()
        )

    def dem(t, step):
        z = np.full((H // step, W // step), np.nan, "f4")
        for k in latlon[area]:
            with rasterio.open(tile(*k)) as src:
                reproject(
                    rasterio.band(src, 1),
                    z,
                    dst_transform=t * Affine.scale(step),
                    dst_crs=CRS,
                    dst_nodata=np.nan,
                    init_dest_nodata=False,
                    resampling=Resampling.bilinear,
                )
        return np.nan_to_num(z)

    def pose(d):
        return a * Affine.translation(-W / 2 + 0.59 * d, -H / 2 + 0.81 * d)

    lo, hi = -5500, 6400
    for _ in range(13):
        d = (lo + hi) * 0.5
        z = dem(pose(d), 40)
        depth = cv2.distanceTransform(np.uint8(z < 0.5), cv2.DIST_L2, 5)
        _, label = cv2.connectedComponents(np.uint8(depth >= 25), connectivity=4)
        if (label == label[0, 0]).mean() > 0.303:
            lo = d
        else:
            hi = d
    t = pose(d + {"okinawa": 770, "kaohsiung": 190}.get(area, 0))
    return t, dem(t, 10)


def simple(wet):
    water = cv2.morphologyEx(
        np.uint8(wet),
        cv2.MORPH_CLOSE,
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)),
    )
    for val, n in ((1, 3500), (0, 1000)):
        _, ids, stats, _ = cv2.connectedComponentsWithStats(np.uint8(water == val))
        water[(ids != 0) & (stats[ids, 4] < n)] = 1 - val
    return base.soften(water, 1.55) > 0.50


def geography(area, t):
    layers = defaultdict(list)
    b = ~t
    bounds = geo.box(120, 120, W - 120, H - 120)
    for tag, blob in json.loads((SRC / area / "vectors.json").read_bytes()):
        g = geo.from_wkb(blob)
        line = g.geom_type == "LineString"
        if tag == "coastline":
            continue
        g = affine_transform(g, [b.a, b.b, b.d, b.e, b.c, b.f])
        if not bounds.intersects(g):
            continue
        for part in geo.get_parts(bounds.intersection(g)):
            if part.is_empty:
                continue
            if line and part.geom_type == "LineString":
                if tag == "motorway":
                    tag = "trunk"
                k = "road/" + tag if tag in km.ROAD else tag
                layers[k].append(part)
            if not line and part.geom_type == "Polygon" and part.area > 500:
                layers[tag].append(part)
    return layers


def terrain(area):
    t, z = frame(area)
    out = WORK / "build" / area
    out.mkdir(exist_ok=True, parents=True)
    water = simple(z < 0.5)
    if area in ("okinawa", "tainan", "kaohsiung"):
        # Omit narrow canals where no crossings can be placed.
        water = simple(
            cv2.morphologyEx(
                water.astype("u1"),
                cv2.MORPH_OPEN,
                cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21)),
            )
        )

    def save():
        clear = km.offshore(water, [])
        print(
            area,
            round(water.mean(), 3),
            round(clear["areaKm2"] / 410.312, 3),
            np.round((~t) * project.transform(*SITES[area][:2])),
            flush=True,
        )
        return clear

    clear = save()
    # Save a compact diagnostic terrain plan, in the same orientation as the bake.
    pic = np.uint8(
        np.clip(
            np.array([182, 166, 118])
            + np.minimum(z, 220)[..., None] * [-0.43, -0.22, -0.15],
            0,
            255,
        )
    )
    pic[water] = [46, 135, 161]
    for ring in clear["rings"]:
        cv2.polylines(pic, [np.int32(np.asarray(ring) / 10)], True, (240, 230, 178), 10)
    Image.fromarray(pic).resize((595, 431)).save(out / "crop.png")
    return t, z, water, clear


def build(area):
    t, z, water, clear = terrain(area)
    layers = geography(area, t)
    out = WORK / "build" / area
    native = out / area.title()
    native.mkdir(exist_ok=True)
    dry = ~water
    air = base.mask(layers["aerodrome"]) & dry
    parks = base.mask(layers["park"]) & dry
    urban = (
        base.mask(
            layers["industrial"]
            + layers["residential"]
            + layers["commercial"]
            + layers["retail"]
        )
        & dry
    )
    floor = cv2.morphologyEx(
        z, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
    )
    urban |= (base.soften((z - floor) > 5, 9) > 0.16) & (floor < 60) & dry
    z = base.soften(floor * 0.81 + z * 0.19, 2.6).clip(6, 330)
    # Separate foliage from roads and built-up plots before native scenery generation.
    noise = np.random.default_rng(list(SITES).index(area)).standard_normal(
        z.shape, dtype="f4"
    )
    grain = base.soften(noise, 18) * 62
    trees = (
        (base.mask(layers["forest"] + layers["wood"]) | (z > 45) | (grain > 0.88))
        & dry
        & ~urban
        & ~air
    )
    trees |= parks & ~urban
    for key in ("runway", "taxiway"):
        layers[key] = [
            g
            for g in layers[key]
            if g.length > 300
            and all(dry[int(y / 10), int(x / 10)] for x, y in g.segmentize(40).coords)
        ]
    wet = geo.union_all(
        [
            geo.geometry.shape(p).simplify(4)
            for p, k in shapes(water.astype("u1"), mask=water, transform=base.LOCAL)
            if k
        ]
    )
    roads = []
    for kind, w in km.ROAD.items():
        if not layers["road/" + kind]:
            continue
        for line in geo.get_parts(
            geo.line_merge(geo.MultiLineString(layers["road/" + kind]))
        ):
            if line.length > 65:
                roads.append(
                    dict(kind=kind, points=list(line.simplify(6).coords), width=w)
                )
    print("Input roads", len(roads), flush=True)
    spans = {}
    if area == "tamsui":
        deck = geo.LineString([(17230, 12400), (18440, 12400)])
        spans["estuary"] = [(0, deck.length, deck)]
        for x, y in deck.coords:
            roads.append(
                dict(
                    kind="primary",
                    points=[(x, y), (x + (-1 if x < 18000 else 1) * 1100, y)],
                    width=28,
                )
            )
    routes = km.network(roads, wet, spans, [], finish=None)
    roads = [
        dict(
            id=f"r{i + 1}",
            points=list(line.coords),
            width=14 * w,
            kind="secondary" if w == 2 else "tertiary",
        )
        for i, (w, line) in enumerate(routes)
    ]
    print("Routes", len(roads), flush=True)
    blocks = km.layout(roads, z, water, air, parks, urban)
    if len(blocks) < 35:
        blocks = km.blocks_for(roads, layers, wet, z, water, air, parks, urban)
    # Keep the converted residential scenery within the original engine's budget.
    if len(blocks) > 135:
        blocks = sorted(
            blocks, key=lambda b: hashlib.sha256(str(b["id"]).encode()).digest()
        )[:135]
    print("Blocks", len(blocks), flush=True)
    decks = [s[0][-1] for s in spans.values()]
    if area in ("keelung", "tamsui"):
        # Retain the ridgelines but suppress cliff noise. The adaptive ground
        # triangulator otherwise exceeds its 512 MiB mesh limit on these sites.
        weight = base.soften(dry, 15)
        relief = base.soften((z - 6) * dry, 15) / np.maximum(weight, 0.01)
        z = 6 + relief * 0.32
    z = earthworks(z, water, air, roads, [deck.coords for deck in decks], basin=False)
    detail = (noise * 7 + grain * 6 + base.soften(noise, 3) * 80).clip(-30, 35)
    tone = np.full((*z.shape, 3), [92, 98, 66], "f4")
    tone[urban] = [128, 122, 115]
    tone[trees] = [45, 80, 54]
    tone[water] = [38, 74, 100]
    tone += detail[..., None]
    Image.fromarray(np.uint8(tone.clip(0, 255))).save(out / "satellite.jpg", quality=94)
    color = km.ground_color(out, layers, z, water, air, urban, trees, tone)
    base.editor_height(z, out)
    base.LEFT_PAD = 250
    base.SCALE = 3 * base.CASE / 17600
    sx = 4 * base.CASE / 24300
    meta = base.native_textures(
        z,
        color,
        roads + [dict(points=list(d.coords), width=24) for d in decks],
        native,
        open_sea=True,
        cases=(4, 3),
    )
    if area == "tamsui":
        # Use the native pavement filler for the two dry cargo quays.
        for x, y in [(8150, 8640), (8320, 8510)]:
            quay = geo.LineString([(x, y), (x + 1940, y - 570)])
            assert quay.buffer(14).disjoint(wet)
            layers["taxiway"].append(quay)
    if area == "keelung":
        quay = geo.LineString([(13320, 9080), (13320, 10010)])
        assert quay.buffer(14).disjoint(wet)
        layers["taxiway"].append(quay)
    report, _ = base.native_items(
        roads,
        blocks,
        layers,
        trees,
        water,
        routes,
        spans,
        folder=native,
        sources=SRC / area,
        scale_x=sx,
    )
    meta["scaleX"] = sx
    report.update(meta, bridgeMetres=[d.length for d in decks])
    (native / "source.json").write_text(json.dumps(report, indent=2))
    level = dict(
        name=area.title(),
        width=W,
        height=H,
        grid=[base.GX, base.GY],
        crs=CRS,
        offshore=clear,
        origin=t * (0, 0),
        axes="map metres, right and down",
        north=144 - SITES[area][2],
        toUTM=list(t)[:6],
        realMetresPerMapMetre=SCALES[area],
        roads=roads,
        blocks=blocks,
        bridges=report["bridges"],
        native=meta,
        labels=[],
    )
    level["id"] = (
        area
        + "-"
        + hashlib.sha256(
            json.dumps(level).encode() + (out / "terrain.f32").read_bytes()
        ).hexdigest()[:16]
    )
    (out / "map.json").write_text(json.dumps(level, separators=(",", ":")))
    print(area, report["inventory"], report["districts"], flush=True)


if __name__ == "__main__":
    for area in sys.argv[1:]:
        build(area)
