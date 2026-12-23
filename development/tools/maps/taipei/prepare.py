"""Fetch missing public data for the local build. Never overwrite an existing source."""

import shutil
from urllib.request import urlopen
from workspace import SRC

TCI = (
    "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/"
    "51/R/UH/2025/1/S2A_51RUH_20250114_0_L2A/TCI.tif"
)
THREE = "https://cdn.jsdelivr.net/npm/three@0.180.0/"


def obtain(name, url):
    target = SRC / name
    if target.exists():
        return
    print("Downloading", name, flush=True)
    tmp = target.with_suffix(target.suffix + ".part")
    with urlopen(url, timeout=180) as src, tmp.open("wb") as stream:
        shutil.copyfileobj(src, stream)
        n = src.headers.get("Content-Length")
        if n and stream.tell() != int(n):
            raise OSError("Incomplete download: " + name)
    tmp.rename(target)


if __name__ == "__main__":
    SRC.mkdir(parents=True, exist_ok=True)
    obtain("TCI.tif", TCI)
    for tile in (24, 25):
        key = f"Copernicus_DSM_COG_10_N{tile}_00_E121_00_DEM"
        obtain(
            key + ".tif", f"https://copernicus-dem-30m.s3.amazonaws.com/{key}/{key}.tif"
        )
    obtain(
        "taiwan-latest.osm.pbf",
        "https://download.geofabrik.de/asia/taiwan-latest.osm.pbf",
    )
    for name in ["three.core.js", "three.module.js"]:
        obtain(name, THREE + "build/" + name)
    obtain("LICENSE", THREE + "LICENSE")
