"""Replay the authored map edits on top of the geographic island template."""

import json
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
    expand_okinawa(doc)
    fill_defaults(doc)
    lookup(doc, "groups")["g150"]["transport"].update(mode="air", initial="loaded", unloadAP="yes", unloadAlamo="yes")
    return check(doc)
