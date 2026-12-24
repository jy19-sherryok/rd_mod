"""Cache public geography for the island maps in projected metres."""

import json
from pathlib import Path
import shutil
import sys
from urllib.request import urlopen

WORK = Path(__file__).resolve().parents[4] / "map creation"
sys.path.insert(0, str(WORK / "lib"))
import osmium  # noqa: E402
import pyproj  # noqa: E402
import shapely as geo  # noqa: E402

SRC = WORK / "sources/kinmen"
OUT = WORK / "build/kinmen"
CRS = "EPSG:32650"
WIDTH, HEIGHT = 23800, 17240
PROJECT = pyproj.Transformer.from_crs(4326, CRS, always_xy=True)
DEM = "Copernicus_DSM_COG_10_N24_00_E118_00_DEM"
IMAGE = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/50/R/PN/2026/9/S2C_50RPN_20260919_0_L2A/TCI.tif"
OSM = "https://download.geofabrik.de/asia/taiwan-latest.osm.pbf"
TILES = {
    "kinmen": [("TCI", IMAGE)],
    "penghu": [
        (
            f"S2A_50QQ{zone}_20261001_1_L2A",
            f"https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/50/Q/Q{zone}/2026/10/S2A_50QQ{zone}_20261001_1_L2A/TCI.tif",
        )
        for zone in "ML"
    ],
}


def fetch(file, url):
    if file.exists():
        return
    tmp = file.with_suffix(".part")
    with urlopen(url, timeout=180) as response, tmp.open("wb") as stream:
        shutil.copyfileobj(response, stream)
        if response.length:
            raise OSError("Incomplete download")
    tmp.rename(file)


def extract():
    tags = {
        "highway": (
            "trunk",
            "primary",
            "secondary",
            "tertiary",
            "residential",
            "unclassified",
        ),
        "natural": ("water", "coastline", "wood", "beach", "wetland"),
        "landuse": (
            "residential",
            "industrial",
            "commercial",
            "retail",
            "forest",
            "farmland",
        ),
        "aeroway": ("runway", "taxiway", "aerodrome"),
        "leisure": ("park",),
    }
    wkb = osmium.geom.WKBFactory()
    reader = (
        osmium.FileProcessor(str(SRC.parent / "taiwan-latest.osm.pbf"))
        .with_locations()
        .with_areas()
        .with_filter(
            osmium.filter.TagFilter(*((k, v) for k, vs in tags.items() for v in vs))
        )
    )
    rows = {"kinmen": [], "penghu": []}
    for obj in reader:
        tags_obj = obj.tags
        if not (obj.is_way() or obj.is_area()):
            continue
        try:
            n = (obj.nodes if obj.is_way() else next(iter(obj.outer_rings())))[0]
            if 118.06 < n.lon < 118.60 and 24.26 < n.lat < 24.68:
                area = "kinmen"
            elif 119.28 < n.lon < 119.90 and 23.10 < n.lat < 23.90:
                area = "penghu"
            else:
                continue
            key = next(k for k, vs in tags.items() if tags_obj.get(k) in vs)
            value = tags_obj[key]
            is_line = key == "highway" or value in ("coastline", "runway", "taxiway")
            if is_line != obj.is_way() or tags_obj.get("tunnel") == "yes":
                continue
            geometry = geo.from_wkb(
                wkb.create_linestring(obj) if is_line else wkb.create_multipolygon(obj)
            )
            geom = geo.transform(geometry, PROJECT.transform, interleaved=False)
            if not geom.is_valid:
                geom = geo.make_valid(geom)
            for part in geo.get_parts(geom):
                if part.is_empty or part.geom_type != (
                    "LineString" if is_line else "Polygon"
                ):
                    continue
                rows[area].append(
                    [key, value, tags_obj.get("name", ""), geo.to_wkb(part, hex=True)]
                )
        except (osmium.InvalidLocationError, StopIteration):
            continue
    if not any(name == "金門大橋" for _, _, name, _ in rows["kinmen"]):
        raise ValueError("Missing Kinmen bridge")
    for area, features in rows.items():
        folder = SRC.parent / area
        folder.mkdir(exist_ok=True, parents=True)
        (folder / "utm.json").write_text(
            json.dumps(features, ensure_ascii=False), encoding="utf-8"
        )
        print(len(features), area, "map features")


def dem_name(area):
    return DEM if area == "kinmen" else "Copernicus_DSM_COG_10_N23_00_E119_00_DEM"


if __name__ == "__main__":
    for name, tiles in TILES.items():
        folder = SRC.parent / name
        folder.mkdir(exist_ok=True, parents=True)
        for stem, url in tiles:
            fetch(folder / (stem + ".tif"), url)
        dem = dem_name(name)
        cached = OUT.parent / "terrain-study" / (dem + ".tif")
        if cached.exists() and not (folder / cached.name).exists():
            shutil.copyfile(cached, folder / cached.name)
        fetch(
            folder / (dem + ".tif"),
            f"https://copernicus-dem-30m.s3.amazonaws.com/{dem}/{dem}.tif",
        )
    fetch(SRC.parent / "taiwan-latest.osm.pbf", OSM)
    extract()
