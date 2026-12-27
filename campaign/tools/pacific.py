"""Replay the authored map edits on top of the geographic island template."""

import json
import math
from pathlib import Path

from project import add_link, check, fill_defaults, lookup, mapping, shape, sh


def vertices(doc):
    # Coastlines are supplied by the geographic build. Only the new junctions
    # and sequences of shared vertex indices belong to the map recipe.
    return sorted({tuple(p) for z in doc["zones"] for p in sh.get_coordinates(shape(z["geometry"]))})


def expand_okinawa(doc):
    """Apply the same offshore buffer after replaying the original coast cuts."""
    from eastern import WIDTH, WORLD, coastlines, envelope, world

    zones = lookup(doc, "zones")
    raw = coastlines()[0]["z20"]
    expanded = world(envelope(raw)) & sh.box(0, 0, WIDTH, WORLD)
    island = zones["z20"]
    coast = shape(island["geometry"])
    island["geometry"] = mapping(expanded)
    doc["islandWater"] = mapping(shape(doc["islandWater"]) | (expanded - coast))
    for z in zones.values():
        poly = shape(z["geometry"])
        if z["terrain"] == "sea" and poly.intersects(expanded):
            z["geometry"] = mapping(poly - expanded)
    for link in list(doc["links"]):
        if "z20" in (link["a"], link["b"]):
            add_link(doc, link["a"], link["b"], link["xy"])
            moved = doc["links"].pop()
            link.update(xy=moved["xy"], angle=moved["angle"])


def round_hawaii(doc):
    """Keep the isolated base's footprint and airport, flush with the east frame."""
    zones = lookup(doc, "zones")
    base, ocean = zones["z56"], zones["zb914ec2c75"]
    old = shape(base["geometry"])
    _, top, east, bottom = old.bounds
    cy = (top + bottom) / 2
    radius = math.sqrt(2 * old.area / math.pi)
    arc = [(east - radius * math.sin(i * math.pi / 64),
            cy - radius * math.cos(i * math.pi / 64)) for i in range(65)]
    arc[-1] = (east, cy + radius)
    island = sh.Polygon(arc)
    ocean["geometry"] = mapping((shape(ocean["geometry"]) | old) - island)
    base["geometry"] = mapping(island)


def guam_airfield(doc):
    """Carve a land airfield out of the corner, leaving the sea base in place."""
    zones = lookup(doc, "zones")
    if "zGuam" in zones:
        return
    approach = zones["z0d0ea9c646"]
    ocean = shape(approach["geometry"])
    east, south = doc["worldWidth"], doc["world"]
    # Give the quarter circle the same usable area as Hawaii's semicircle.
    radius = math.sqrt(4 * shape(zones["z56"]["geometry"]).area / math.pi)
    arc = [(east - radius * math.cos(i * math.pi / 64),
            south - radius * math.sin(i * math.pi / 64)) for i in range(33)]
    arc[-1] = east, south - radius
    base = sh.Polygon([(east, south), *arc])
    if approach["terrain"] != "sea" or not ocean.covers(base):
        raise ValueError("关岛方向不再覆盖右下角，请核对区界")
    approach["geometry"] = mapping(ocean - base)
    doc["zones"].append(dict(
        id="zGuam", name="关岛", source="Guam", side="blue", terrain="land",
        score=0, access="redBlocked", geometry=mapping(base),
        center=[east - radius * .43, south - radius * .38],
    ))
    doc["sites"].append(dict(id="sGuamAirfield", zone="zGuam", kind="airport",
                             xy=[east - radius * .19, south - radius * .58]))


def apply_plan(doc):
    plan = json.loads(Path(__file__).with_name("pacific.json").read_bytes())
    points = vertices(doc) + plan["junctions"]
    doc["title"] = plan["title"]
    for kind in ("zones", "links", "sites"):
        base = lookup(doc, kind)
        doc[kind] = []
        for patch in plan[kind]:
            key = patch["id"]
            row = {**base.get(key, {}), **patch}
            if "rings" in row:
                parts = [[[points[i] for i in ring] for ring in part] for part in row.pop("rings")]
                if len(parts) == 1:
                    row["geometry"] = dict(type="Polygon", coordinates=parts[0])
                else:
                    row["geometry"] = dict(type="MultiPolygon", coordinates=parts)
            doc[kind].append(row)
    for group, zone, label, category, ap in [
        ("132", "z56", "夏威夷 · 美军航空队", "air", 5),
        ("150", "z0d0ea9c646", "关岛 · 美军空运编制", "transportPlane", 10),
    ]:
        doc["groups"].append(dict(
            id="g" + group, template=group, zone=zone, name=label, side="blue",
            category=category, arrival="start", units=[], notes="", ap=ap, maxAP=ap,
        ))
    # Keep the geographic input vertices stable until the indexed cuts have
    # been replayed. The 2C/2D boundary now continues through the old sandbar.
    chiayi = lookup(doc, "zones")["z10"]
    chiayi["geometry"] = mapping(max(sh.get_parts(shape(chiayi["geometry"])), key=lambda p: p.area))
    expand_okinawa(doc)
    round_hawaii(doc)
    # The legacy template had its repair buoy in the new corner. The saved
    # project already moved it north. Leave authored site positions alone.
    lookup(doc, "sites")["s68f98f82-9f1"]["xy"] = [10144269, 6045086]
    guam_airfield(doc)
    fill_defaults(doc)
    lookup(doc, "groups")["g150"]["transport"].update(mode="air", initial="loaded", unloadAP="yes", unloadAlamo="yes")
    return check(doc)
