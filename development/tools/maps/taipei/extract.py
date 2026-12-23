"""Reduce the Taiwan OSM extract to metric line and area work layers."""

import json
from workspace import SRC
import osmium
import pyproj
import shapely as geo
import shapely.affinity

WIDTH, HEIGHT = 23800, 17240
CRS = "EPSG:3826"
project = pyproj.Transformer.from_crs(4326, CRS, always_xy=True)
unproject = pyproj.Transformer.from_crs(CRS, 4326, always_xy=True)
cx, cy = project.transform(121.537, 25.029)
LEFT, TOP = round(cx - WIDTH / 2), round(cy + HEIGHT / 2)
FRAME = geo.box(0, 0, WIDTH, HEIGHT)
BOUNDS = (LEFT, TOP - HEIGHT, LEFT + WIDTH, TOP)
ROADS = {"motorway": 34, "trunk": 28, "primary": 22, "secondary": 16, "tertiary": 10}


def extract():
    data = []
    tags = {
        "highway": ROADS,
        "natural": ["water"],
        "waterway": ["riverbank"],
        "aeroway": ["runway", "taxiway", "aerodrome"],
        "leisure": ["park"],
        "landuse": ["industrial", "residential", "commercial", "retail"],
    }
    reader = (
        osmium.FileProcessor(str(SRC / "taiwan-latest.osm.pbf"))
        .with_locations()
        .with_areas()
        .with_filter(
            osmium.filter.TagFilter(*((k, v) for k, vs in tags.items() for v in vs))
        )
    )
    wkb = osmium.geom.WKBFactory()
    skipped = 0
    for o in reader:
        t = o.tags
        line = o.is_way() and (
            t.get("highway") in ROADS or t.get("aeroway") in ("runway", "taxiway")
        )
        if not line and not o.is_area():
            continue
        if line and t.get("tunnel") in ("yes", "building_passage"):
            continue
        try:
            n = (o.nodes if line else next(iter(o.outer_rings())))[0]
            if not (121.25 < n.lon < 121.83 and 24.8 < n.lat < 25.26):
                continue
            kind = next(t[k] for k, vs in tags.items() if t.get(k) in vs)
            if (kind in ROADS or kind in ("taxiway", "runway")) != line:
                continue
            g = geo.from_wkb(
                wkb.create_linestring(o) if line else wkb.create_multipolygon(o)
            )
            if not geo.intersects(g, geo.box(121.40, 24.93, 121.67, 25.12)):
                continue
            g = geo.transform(g, project.transform, interleaved=False)
            g = geo.affinity.affine_transform(g, [1, 0, 0, -1, -LEFT, TOP])
            if not g.is_valid:
                g = geo.make_valid(g)
            g = g.intersection(FRAME)
            if g.is_empty or (not line and g.area < 600):
                continue
            data.append([kind, t.get("bridge", "no") != "no", geo.to_wkb(g, hex=True)])
        except (
            osmium.InvalidLocationError,
            RuntimeError,
            geo.errors.GEOSException,
            StopIteration,
        ):
            skipped += 1
    print(len(data), "features, skipped", skipped)
    (SRC / "vectors.json").write_text(json.dumps([BOUNDS, data]))


if __name__ == "__main__":
    extract()
