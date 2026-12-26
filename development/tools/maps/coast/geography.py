"""Cache projected coast, road and land use geometry for the five 3v3 maps."""

import json
import sys
from pathlib import Path

WORK = Path(__file__).resolve().parents[4] / "map creation"
SRC = WORK / "sources"
sys.path.insert(0, str(WORK / "lib"))
import osmium  # noqa: E402
import pyproj  # noqa: E402
import shapely as geo  # noqa: E402

# Long/lat centres and clockwise direction of the inland normal from north.
SITES = {
    "tamsui": (121.397, 25.168, 136),
    "keelung": (121.746, 25.151, 202),
    "tainan": (120.154, 22.966, 82),
    "kaohsiung": (120.275, 22.595, 61),
    "okinawa": (127.675, 26.245, 136),
}
CRS = "EPSG:32651"
project = pyproj.Transformer.from_crs(4326, CRS, always_xy=True)


def cache(japan):
    areas = [k for k in SITES if (k == "okinawa") == japan]
    file = SRC / ("kyushu.osm.pbf" if japan else "taiwan-latest.osm.pbf")
    types = {
        "highway": "motorway trunk primary secondary tertiary".split(),
        "natural": "water coastline wood beach".split(),
        "landuse": "residential industrial commercial retail forest farmland".split(),
        "aeroway": "runway taxiway aerodrome".split(),
        "leisure": ["park"],
    }
    wkb = osmium.geom.WKBFactory()
    rows = {k: [] for k in areas}
    reader = (
        osmium.FileProcessor(str(file))
        .with_locations()
        .with_areas()
        .with_filter(
            osmium.filter.TagFilter(*((k, v) for k, vs in types.items() for v in vs))
        )
    )
    for obj in reader:
        if not (obj.is_way() or obj.is_area()):
            continue
        try:
            n = (obj.nodes if obj.is_way() else next(iter(obj.outer_rings())))[0]
            matches = [
                k
                for k in areas
                if abs(n.lon - SITES[k][0]) < 0.29 and abs(n.lat - SITES[k][1]) < 0.26
            ]
            if not matches:
                continue
            tag = next(k for k, vs in types.items() if obj.tags.get(k) in vs)
            v = obj.tags[tag]
            line = tag == "highway" or v in ("coastline", "runway", "taxiway")
            if line != obj.is_way():
                continue
            g = geo.from_wkb(
                wkb.create_linestring(obj) if line else wkb.create_multipolygon(obj)
            )
            g = geo.transform(g, project.transform, interleaved=False)
            if not g.is_valid:
                g = geo.make_valid(g)
            for p in geo.get_parts(g):
                if p.geom_type != ("LineString" if line else "Polygon"):
                    continue
                for k in matches:
                    rows[k].append((v, geo.to_wkb(p, hex=True)))
        except (osmium.InvalidLocationError, StopIteration, RuntimeError):
            continue
    for k, parts in rows.items():
        folder = SRC / k
        folder.mkdir(exist_ok=True)
        (folder / "vectors.json").write_text(json.dumps(parts))
        print(k, len(parts), sum(t == "coastline" for t, _ in parts), flush=True)


if __name__ == "__main__":
    cache(sys.argv[1] == "jp")
