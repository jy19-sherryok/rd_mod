"""Road-edge blocks and river crossings for the Taipei Core tactical map."""

import math
import cv2
import numpy as np
import shapely as geo
from shapely import affinity
from shapely.ops import substring, split
from extract import WIDTH as W, HEIGHT as H


def rings(poly):
    return [list(p) for p in list(poly.exterior.coords)[:-1]]


def frame(poly):
    a = np.asarray(poly.minimum_rotated_rectangle.exterior.coords)
    edges = np.diff(a, axis=0)
    x, y = edges[np.argmax(np.linalg.norm(edges, axis=1))]
    return math.degrees(math.atan2(y, x)) % 180


def partition(p, depth=0):
    # Cut perpendicular to the longer street frontage. Keep adjoining cells co-terminal.
    if p.area < 34300 or depth >= 5:
        return [p]
    angle = math.radians(frame(p))
    along = np.array([math.cos(angle), math.sin(angle)])
    cross = np.array([-along[1], along[0]])
    xy = np.asarray(p.exterior.coords)
    uv = xy @ along
    for ratio in [0.5, 0.43, 0.57, 0.37, 0.63]:
        mid = along * (uv.min() + ratio * np.ptp(uv)) + cross * np.mean(xy @ cross)
        pieces = list(
            split(p, geo.LineString([mid - cross * 3000, mid + cross * 3000])).geoms
        )
        if len(pieces) != 2 or min(c.area for c in pieces) < 8200:
            continue
        if any(
            c.area / c.convex_hull.area < 0.79 or c.buffer(-29).is_empty for c in pieces
        ):
            continue
        return [part for piece in pieces for part in partition(piece, depth + 1)]
    return [p]


def layout(roads, z, water, air, parks, urban):
    shapes = [geo.LineString(r["points"]) for r in roads]
    edge = [max(r["width"] / 2 + 4, 26 if r["width"] >= 22 else 19) for r in roads]
    street = geo.union_all(
        geo.buffer(shapes, edge, quad_segs=2, join_style="mitre", mitre_limit=2)
    )
    road_index = geo.STRtree(shapes)
    avoid = water | air
    plots = []
    for network in geo.get_parts(street):
        for ring in network.interiors:
            p = geo.Polygon(ring)
            if not 10000 <= p.area <= 530000:
                continue
            if p.area / p.convex_hull.area < 0.82:
                continue
            p = p.simplify(2.6)
            if len(p.exterior.coords) > 30 or p.buffer(-38).is_empty:
                continue
            idx = road_index.query(p, predicate="dwithin", distance=24)
            if any(geo.distance(p, shapes[i]) < edge[i] - 3 for i in idx):
                continue
            x, y, r, b = np.array(p.bounds) // 10
            x, y, r, b = map(int, (x, y, r, b))
            sel = np.zeros((b - y + 1, r - x + 1), "u1")
            cv2.fillPoly(
                sel,
                [
                    np.int32(np.asarray(p.exterior.coords) / 10)
                    - [np.int32(x), np.int32(y)]
                ],
                1,
            )
            ys, xs = np.where(sel)
            ys += y
            xs += x
            if avoid[ys, xs].any() or parks[ys, xs].mean() > 0.22:
                continue
            if urban[ys, xs].mean() < 0.23 or np.ptp(z[ys, xs]) > 60:
                continue
            # No isolated footprint islands. Use the full polygon bounded by the street kerbs.
            parts = partition(p)
            if max(c.area for c in parts) > 70000:
                continue
            if any(len(c.exterior.coords) > 18 for c in parts):
                continue
            plots.append((p, parts))
    plots.sort(key=lambda a: (round(a[0].centroid.y, 2), round(a[0].centroid.x, 2)))
    zones = []
    for p, parts in plots:
        zones.append(
            {
                "id": f"b{len(zones) + 1}",
                "points": rings(p),
                "cells": [rings(c) for c in parts],
            }
        )
    return zones


def thin_roads(roads, blocks):
    """Preserve street frontages and remove redundant carriageways and minor stubs."""
    plots = geo.STRtree([geo.Polygon(b["points"]) for b in blocks])
    shapes = [geo.LineString(r["points"]) for r in roads]
    idx = geo.STRtree(shapes)
    keep = {int(i) for i in plots.query(shapes, predicate="dwithin", distance=30)[0]}
    for i in sorted(
        range(len(roads)), key=lambda i: (-roads[i]["width"], -shapes[i].length)
    ):
        if i in keep:
            continue
        r = roads[i]
        line = shapes[i]
        if line.length < {"tertiary": 950, "secondary": 310}.get(r["kind"], 80):
            continue
        sample = geo.line_interpolate_point(
            line,
            np.linspace(0.05, 0.95, max(6, round(line.length / 40))),
            normalized=True,
        )
        a, b = idx.query(sample, predicate="dwithin", distance=32)
        near = {
            x for x, y in zip(a, b) if y in keep and roads[y]["width"] >= r["width"]
        }
        if len(near) < 0.76 * len(sample):
            keep.add(i)
    return [roads[i] for i in sorted(keep)]


def housing(items, world, blocks):
    stock = ["Habitation_German_01_A", "Habitation_German_01_D"]
    for i, b in enumerate(blocks):
        angle = frame(geo.Polygon(b["points"]))
        for j, pts in enumerate(b["cells"]):
            # The editor's source uses clockwise Selection_Zone contours.
            p = geo.orient_polygons(geo.Polygon(pts), exterior_cw=True)
            local = affinity.rotate(p, -angle, origin=(0, 0))
            xmin, ymin, xmax, ymax = local.bounds
            nx, ny = [max(1, int(t / 53)) for t in (xmax - xmin, ymax - ymin)]
            positions = []
            inset = local.buffer(-22)
            for col in range(nx):
                for row in range(ny):
                    q = geo.Point(
                        xmin + (col + 0.5) * (xmax - xmin) / nx,
                        ymin + (row + 0.5) * (ymax - ymin) / ny,
                    )
                    if inset.contains(q):
                        positions.append(affinity.rotate(q, angle, origin=(0, 0)))
            if not positions:
                positions = [
                    geo.maximum_inscribed_circle(p, tolerance=2).interpolate(0)
                ]
            items.path("Selection_Zone", world(rings(p)), surface=True)
            mid = p.centroid if p.contains(p.centroid) else p.representative_point()
            items.point("tag_Mid_District", *world(mid.coords)[0])
            for k, q in enumerate(positions):
                desc = stock[(k + i + j) % 2]
                items.point(
                    desc, *world(q.coords)[0], angle=angle + 180 * ((k + j) % 2)
                )


def crossings(roads, water):
    # Continue both road ends to the bridge endpoints. Geometry under the deck is not a ford.
    bridges = []
    by_id = {}
    for r in sorted(roads, key=lambda road: -road["width"]):
        line = geo.LineString(r["points"])
        intervals = []
        for sub in geo.get_parts(line.intersection(water)):
            if sub.geom_type != "LineString" or sub.length < 30:
                continue
            a, b = sorted(
                line.project(geo.Point(v)) for v in [sub.coords[0], sub.coords[-1]]
            )
            a = max(0, a - 42)
            b = min(line.length, b + 42)
            if intervals and a <= intervals[-1][1] + 140:
                intervals[-1][1] = max(intervals[-1][1], b)
            else:
                intervals.append([a, b])
        spans = []
        for a, b in intervals:
            deck = geo.LineString([line.interpolate(a), line.interpolate(b)])
            if deck.length < 110 or deck.length > 1300 or deck.length < (b - a) * 0.90:
                continue
            if min([geo.Point(q).distance(water) for q in deck.coords]) < 28:
                continue
            if any(deck.distance(d) < 125 for d in bridges):
                continue
            if min(deck.bounds) < 1 or deck.bounds[2] > W - 1 or deck.bounds[3] > H - 1:
                continue
            bridges.append(deck)
            spans.append((a, b, deck))
        by_id[r["id"]] = spans
    return by_id


def cut_spurs(segments, ramps, water):
    """Stop redundant parallel carriageways at the last junction before water."""
    lines = [line for desc, line in segments] + ramps
    tree = geo.STRtree(lines)
    shores = water.buffer(50, quad_segs=2)
    geo.prepare(shores)
    for i, (desc, line) in enumerate(segments):
        limits = [0, line.length]
        for j, coord in enumerate((line.coords[0], line.coords[-1])):
            tip = geo.Point(coord)
            if not shores.contains(tip):
                continue
            nearby = tree.query(tip, predicate="dwithin", distance=16)
            if any(k != i for k in nearby):
                continue
            points = []
            for k in tree.query(tip, predicate="dwithin", distance=300):
                if k != i:
                    points.extend(geo.get_parts(line.intersection(lines[k])))
            junctions = [line.project(p) for p in points if p.geom_type == "Point"]
            if junctions:
                t = max(junctions) if j else min(junctions)
                if abs(t - limits[j]) < 300:
                    limits[j] = t
        if limits[1] - limits[0] >= 2:
            yield desc, substring(line, *limits)


def roads_and_bridges(items, world, roads, water, spans):
    preview = []
    segments, ramps = [], []
    exclusion = geo.union_all(
        [water.buffer(36, quad_segs=2)]
        + [
            deck.buffer(52, quad_segs=8)
            for segments in spans.values()
            for a, b, deck in segments
        ]
    )
    geo.prepare(exclusion)

    def land(desc, part):
        pieces = (
            geo.get_parts(part.difference(exclusion))
            if exclusion.intersects(part)
            else [part]
        )
        for piece in pieces:
            if piece.geom_type == "LineString" and piece.length >= 25:
                segments.append((desc, piece))

    for road in roads:
        line = geo.LineString(road["points"])
        desc = "Bezier_Road_Asphalt_Gravel_Mixed_" + (
            "360cm" if road["width"] < 22 else "720cm"
        )
        at = 0
        for a, b, deck in spans[road["id"]]:
            if a - at > 4:
                land(desc, substring(line, at, a))
            # Each stock bridge includes two 2300-unit barriers extending beyond the deck.
            # Give the ramps a straight tangent before joining the curving surface roads.
            items.path("Multiline_BridgeAsphaltRoad", world(deck.coords))
            start, end = np.array(deck.coords)
            tangent = (end - start) / deck.length
            for t, origin, sign in [(a, start, -1), (b, end, 1)]:
                axis = origin + sign * tangent * 48
                path = [origin, axis]
                join = line.interpolate(max(0, min(line.length, t + sign * 68)))
                if (
                    2 < geo.Point(axis).distance(join) < 50
                    and (np.array(join.coords[0]) - origin) @ (sign * tangent) > 52
                ):
                    path.append(join.coords[0])
                if min(axis) > 0 and axis[0] < W and axis[1] < H:
                    ramps.append(geo.LineString(path))
                    items.path(desc, world(path))
                    items.path("Road", world(path))
            preview.append([list(p) for p in deck.coords])
            at = b
        if line.length - at > 4:
            land(desc, substring(line, at, line.length))
    for desc, part in cut_spurs(segments, ramps, water):
        geometry = world(part.coords)
        items.path("Road", geometry)
        items.path(desc, geometry)
    return preview
