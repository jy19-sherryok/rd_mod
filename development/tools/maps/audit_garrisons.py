"""Read-only garrison audit of every mounted Unfinished Business scenario."""

import argparse
from collections import Counter
from functools import lru_cache
import json
import os
from pathlib import Path
import sys
from uuid import UUID

import numpy as np
import shapely as sh

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "campaign/tools"))
import business as ub  # noqa: E402
import battle_export as ex  # noqa: E402
import tactical as t  # noqa: E402
from scenario_io import Scenario, read_areas, verify_scenario  # noqa: E402

SCENE = "leveldesign.scenario"
DISTRICT = r"districtzone\leveldesign.kdt"
BOARD = r"map\scenario\campdyn_ub\leveldesign.scenario"


def toolkit_sources():
    """The imported skirmishes must be compared to pre-merge data, not themselves."""
    island = Path(os.environ.get("RD_ISLAND_WORKSPACE",
                                 Path(os.environ["LOCALAPPDATA"]) / "rdmod-island-maps/workspace"))
    sources = {}
    for mod in (ROOT / "development/build/modeling/toolkit-workspace/mods/taipei_core",
                island / "mods/rd_islands", island / "mods/rd_coasts"):
        for file in (mod / ".dist").glob("*/DataMap.dat"):
            archive = ub.Edat(file)
            for key in archive.entries:
                if key.endswith("\\" + SCENE):
                    if key in sources:
                        raise ValueError(f"Duplicate Toolkit scenario {key}")
                    sources[key] = archive
    return sources


def payload(archive, key, *, toolkit=False):
    raw = archive.get(key)
    if not toolkit:
        verify_scenario(raw)
    area, _, gdp = Scenario(raw).parts
    districts = read_areas(area, accept_import_marker=toolkit)[2]
    return districts, gdp, archive.get(key.replace(SCENE, DISTRICT))


def check_import(root, districts, gdp):
    """Match import XY values and their owning polygons. GDP0 stores relative Z."""
    world = ub.Edat(t.world_file(root))
    rows = json.loads(world.get(r"import\districts.json"))["districts"]
    xy = np.frombuffer(gdp, dtype="<f4", offset=20, count=(len(gdp) - 24) // 4).reshape(-1, 4)[:, :2]
    expected, outlines = [], []
    for i, (row, area) in enumerate(zip(rows, districts, strict=True)):
        start, count = area["border_vertices"]
        border = np.array(area["vertices"][start:start + count])[:, :2]
        if area["id"] != i or not np.array_equal(border, np.array(row["outline"], dtype="<f4")):
            raise ValueError(f"{root} district {i}: different boundary")
        outline = sh.Polygon(border)
        if not outline.is_valid or not row["shootingPositions"]:
            raise ValueError(f"{root} district {i}: invalid polygon or missing positions")
        outlines.append(outline)
        positions = np.asarray(row["shootingPositions"], dtype="<f4")[:, :2]
        offset = len(expected)
        if not np.array_equal(positions, xy[offset:offset + len(positions)]):
            raise ValueError(f"{root} district {i}: different shooting positions")
        expected.extend([i] * len(positions))
    point_ids, areas = sh.STRtree(outlines).query(sh.points(xy), predicate="covered_by")
    if (len(xy) != len(expected) or not np.array_equal(np.sort(point_ids), np.arange(len(xy)))
            or not np.array_equal(areas[point_ids.argsort()], expected)):
        raise ValueError(f"{root}: ambiguous or missing GDP0 district")


def audit(plan):
    installed = ub.Edat(t.OVERLAY / "DataMap.dat")
    info = ub.editor(ub.Edat(t.OVERLAY / "NDF_Win.dat").get(r"pc\ndf\patchable\mapinfo.ndfbin")).template
    registry = {row["Path"].lower(): row for i in range(len(info.objects))
                if info.cls(i) == "TMapLoadInfo" and (row := info.read(i)[0]).get("Path")}
    catalog = t.maps()
    roots = {m["path"].lower(): m for m in catalog.values() if m["path"].lower().startswith("scenario_import_")}
    toolkit = toolkit_sources()
    summary = Counter()
    visited = set()

    @lru_cache(None)
    def source(path):
        archive, key = t.scenarios()[path]
        if path in roots:
            if key not in toolkit:
                raise FileNotFoundError(f"No independent Toolkit .dist for {path}")
            return payload(toolkit[key], key, toolkit=True)
        return payload(archive, key)

    def report(kind, name, path, donor):
        key = f"map\\scenario\\{path}\\{SCENE}"
        district, gdp, index = payload(installed, key)
        count = (len(gdp) - 24) // 16
        if donor:
            original = source(donor["path"].lower())
            for field, mounted, reference in zip(("AREA[2]", "GDP0", "KDT"), (district, gdp, index), original):
                if mounted != reference:
                    raise ValueError(f"{name}: {field} differs from {donor['path']}")
            if registry[path]["RootDatapackName"] != donor["root"]:
                raise ValueError(f"{name}: mounted map differs from built project")
            if district and not index:
                raise ValueError(f"{name}: missing district KDT")
            if path in roots:
                check_import(donor["root"], district, gdp)
        elif district or count or index:
            raise ValueError("Unexpected districts on strategic board")
        if key in visited:
            raise ValueError(f"Duplicate: {key}")
        visited.add(key)
        summary[kind] += 1
        print(kind, name, donor["path"] if donor else "-", len(district), count,
              "MATCH" if donor else "N/A", sep="\t")

    print("mode", "name", "source", "districts", "GDP0", "source_check", sep="\t")
    for key in sorted(roots):
        report("skirmish", roots[key]["title"], key, roots[key])
    board = Scenario(installed.get(BOARD)).ndf
    sectors = [board.read(i)[0] for i in range(len(board.objects)) if "SectorName" in board.read(i)[0]]
    for sector, zone in zip(sectors, plan["zones"], strict=True):
        if not zone.get("battle"):
            continue
        path = ex.path(zone).lower()
        if not UUID(sector["MapGUID"]) == ex.guid(zone) == UUID(registry[path]["GUID"]):
            raise ValueError(f"Incorrect scenario binding: {zone['name']}")
        report(zone["terrain"], zone["name"], path, catalog[zone["battle"]["map"]])
    report("strategy", "campdyn_ub", "campdyn_ub", None)
    extra = {key for key in installed.entries if key.endswith("\\" + SCENE)} - visited
    if extra:
        raise ValueError(f"Unverified scenarios: {sorted(extra)}")
    print("Verified", len(visited), dict(summary))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, default=ub.WORK / "built-project.json")
    audit(json.loads(parser.parse_args().plan.read_bytes()))
