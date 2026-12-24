"""Build one at-grade road network for the navigation and pavement layers."""

from collections import defaultdict
from extract import WIDTH, HEIGHT
import math

import networkx as nx
import numpy as np
import shapely as geo


def approaches(spans):
    for pieces in spans.values():
        for _, _, deck in pieces:
            coords = np.array(deck.coords)
            for start, inner in ((coords[0], coords[1]), (coords[-1], coords[-2])):
                axis = (start - inner) / np.linalg.norm(start - inner)
                yield tuple(start), tuple(start + axis * 60)


def trace(graph, ends):
    """Chains between junctions, including a single pass around closed loops."""
    seen = set()
    for start in sorted(graph, key=lambda p: graph.degree(p) == 2 and p not in ends):
        for nxt in graph[start]:
            if (start, nxt) in seen:
                continue
            pts = [start]
            widths = []
            a, b = start, nxt
            while (a, b) not in seen:
                seen.update(((a, b), (b, a)))
                pts.append(b)
                widths.append(graph[a][b]["width"])
                if b in ends or graph.degree(b) != 2:
                    break
                a, b = b, next(k for k in graph[b] if k != a)
            yield pts, widths


def link(graph, a, b, width):
    if a != b:
        width = max(width, graph.get_edge_data(a, b, {}).get("width", 0))
        graph.add_edge(a, b, width=width)


def merge(graph, p, q):
    for b, edge in list(graph[q].items()):
        link(graph, p, b, edge["width"])
    graph.remove_node(q)


def skeleton(roads, decks, ramps, river):
    # Lock a straight landing beyond the guardrails. Carriageways superimposed
    # in the planar map must share an axis before drawing either pavement.
    excluded = geo.union_all(
        [river.buffer(34, quad_segs=2)] + [d.buffer(61, quad_segs=6) for d in decks]
    )
    geo.prepare(excluded)
    pts = list(ramps.values())
    owners = list(range(-len(pts), 0))
    widths = [2] * len(pts)
    strips = []
    for i, r in enumerate(
        sorted(roads, key=lambda r: (-r["width"], -geo.LineString(r["points"]).length))
    ):
        line = geo.LineString(r["points"])
        for piece in geo.get_parts(
            line.difference(excluded) if excluded.intersects(line) else line
        ):
            if piece.length < 32:
                continue
            n = len(pts)
            pts.extend(piece.segmentize(22).coords)
            widths.extend([2 if r["width"] >= 22 else 1] * (len(pts) - n))
            owners.extend([i] * (len(pts) - n))
            strips.append((n, len(pts)))
    points = geo.points(pts)
    tree = geo.STRtree(points)
    mapping = {}
    # Seed the widest through road first. Do not quantize isolated streets.
    a, b = tree.query(points, predicate="dwithin", distance=47)
    nearby = defaultdict(list)
    for i, j in zip(a, b):
        if i < j and owners[j] >= 0 and owners[i] != owners[j]:
            nearby[j].append(i)
    for j, candidates in sorted(nearby.items()):
        best = min(
            (i for i in candidates if i not in mapping),
            key=lambda i: math.dist(pts[i], pts[j]) - 15 * (owners[i] < 0),
            default=None,
        )
        if best is None:
            continue
        limit = 46 if owners[best] < 0 else 21 + 8 * (widths[best] + widths[j] - 2)
        if math.dist(pts[best], pts[j]) < limit:
            mapping[j] = best
    graph = nx.Graph()
    for start, end in strips:
        for i in range(start, end - 1):
            link(
                graph, pts[mapping.get(i, i)], pts[mapping.get(i + 1, i + 1)], widths[i]
            )
    graph.add_nodes_from(ramps.values())
    return graph


def node(graph):
    edges = list(graph.edges(data="width"))
    lines = geo.linestrings([(p, q) for p, q, _ in edges])
    a, b = geo.STRtree(lines).query(lines, predicate="crosses")
    splits = defaultdict(list)
    for i, j in zip(a, b):
        if j <= i:
            continue
        p = tuple(lines[i].intersection(lines[j]).coords[0])
        splits[i].append(p)
        splits[j].append(p)
    for i, points in splits.items():
        a, b, width = edges[i]
        graph.remove_edge(a, b)
        chain = [a, *sorted(points, key=lambda c: math.dist(a, c)), b]
        for p, q in zip(chain, chain[1:]):
            link(graph, p, q, width)


def condense(graph, fixed):
    # Remove redundant triangles from snapped lanes and coalesce adjacent
    # intersection nodes without pulling a landing out of line.
    for _ in range(5):
        changed = False
        for p in list(graph):
            if p not in graph or graph.degree(p) < 3 or p in fixed:
                continue
            for q in list(graph[p]):
                if q in fixed or q not in graph:
                    continue
                if math.dist(p, q) < (31 if graph.degree(q) > 2 else 11):
                    merge(graph, p, q)
                    changed = True
        for p in list(graph):
            if p not in graph or graph.degree(p) < 2:
                continue
            for q in list(graph[p]):
                if not graph.has_edge(p, q):
                    continue
                for r in set(graph[p]) & set(graph[q]):
                    s, t = max([(p, q), (p, r), (q, r)], key=lambda e: math.dist(*e))
                    if graph.has_edge(s, t):
                        graph.remove_edge(s, t)
                        changed = True
        if not changed:
            break


def reconnect(graph, fixed, banned):
    # A road may end a little short of the nearest road after clipping or
    # filtering. Prefer the forward half-plane and never cut through a river.
    pts = list(graph)
    xy = geo.points(pts)
    tree = geo.STRtree(xy)
    for i, p in enumerate(pts):
        if p not in graph:
            continue
        landing = p in fixed
        if graph.degree(p) > (0 if landing else 1):
            continue
        if not graph.degree(p) and not landing:
            continue
        prev = fixed[p] if landing else next(iter(graph[p]))
        delta = np.subtract(p, prev)
        length = math.dist(p, prev)
        options = []
        for j in tree.query(
            xy[i], predicate="dwithin", distance=215 if landing else 67
        ):
            q = pts[j]
            if q == p or q not in graph or q in graph[p]:
                continue
            distance = math.dist(p, q)
            cosine = delta @ np.subtract(q, p) / (distance * length)
            if cosine < (-0.48 if landing else -0.15):
                continue
            if q in fixed and np.subtract(p, q) @ np.subtract(q, fixed[q]) < 0:
                continue
            if banned.intersects(geo.LineString([p, q])):
                continue
            options.append((distance * (1.5 - 0.5 * cosine), q))
        if options:
            q = min(options)[1]
            link(graph, p, q, 2 if landing else graph[p][prev]["width"])


def trim(graph, fixed, shore, bounds):
    for _ in range(8):
        remove = set()
        for path, _ in trace(graph, fixed):
            p, q = path[0], path[-1]
            if q not in fixed and graph.degree(q) == 1:
                path = path[::-1]
                p, q = q, p
            if p in fixed or graph.degree(p) != 1:
                continue
            if q in fixed and graph.degree(q) == 1:
                continue
            if bounds.distance(geo.Point(p)) < 25:
                continue
            near = shore.contains(geo.Point(p))
            if geo.LineString(path).length < (680 if near else 165):
                remove.update(path[:-1])
        if not remove:
            break
        graph.remove_nodes_from(remove)
    for group in list(nx.connected_components(graph)):
        if (
            not fixed.keys() & group
            and sum(math.dist(p, q) for p, q in graph.subgraph(group).edges) < 340
        ):
            graph.remove_nodes_from(group)


def close_gaps(graph, fixed, banned, shore):
    # At a clipped river crossing turn the surviving road back inland if there
    # is a dry connector to another street. Never bridge the gap with a ford.
    pts = list(graph)
    xy = geo.points(pts)
    tree = geo.STRtree(xy)
    for i, p in enumerate(pts):
        if graph.degree(p) != 1 or p in fixed:
            continue
        limit = 280 if shore.contains(xy[i]) else 115
        near = tree.query(xy[i], predicate="dwithin", distance=limit)
        if not len(near):
            continue
        local = nx.single_source_shortest_path_length(graph, p, cutoff=28)
        options = []
        for j in near:
            q = pts[j]
            if q in local or q in fixed:
                continue
            chord = geo.LineString([p, q])
            if not banned.intersects(chord):
                options.append(
                    (chord.length * (1 if graph.degree(q) == 1 else 1.25), q)
                )
        if options:
            q = min(options)[1]
            link(graph, p, q, 1)


def finish_approaches(graph, fixed, forbidden):
    """Hand-finish the four bridge exits too far from an automatic snap.

    Coordinates are control points in the Taipei draft, not native object
    numbers. Reject a stale edit rather than attaching it to the wrong road.
    """

    def anchor(x, y, terminal=True):
        p = min(graph, key=lambda v: math.dist(v, (x, y)))
        if math.dist(p, (x, y)) > 2 or (terminal and graph.degree(p) != 1):
            raise ValueError(f"Review the Taipei road endpoint near {x}, {y}")
        return p

    def extend(*points):
        line = geo.LineString(points)
        if forbidden.intersects(line):
            raise ValueError(f"Road enters water, a bridge or a block: {line}")
        for p, q in zip(points, points[1:]):
            link(graph, p, q, 2)

    # Complete the westbound arm of the double crossing at the river bend.
    extend(anchor(10510, 3999), anchor(10468, 4252, terminal=False))
    # Collect both approaches on the western floodplain into one T junction.
    junction = (2827, 11409)
    extend(anchor(2257, 11302), (2250, 11409), (2350, 11409), junction)
    extend(anchor(2853, 11281), junction, anchor(2791, 11549))
    # The last clipped hillside road points into a ridge. Turn the exit up
    # the dry valley instead, preserving the bridge and its fixed straight.
    tip = anchor(9409, 14315)
    while tip not in fixed:
        if graph.degree(tip) != 1:
            raise ValueError("Unexpected junction before the valley bridge")
        nxt = next(iter(graph[tip]))
        graph.remove_node(tip)
        tip = nxt
    extend(
        tip,
        (9541, 14311),
        (9560, 14212),
        (9605, 14116),
        (9650, 14050),
        (9750, 14043),
        (9850, 14038),
        (9910, 13970),
        anchor(9953, 13897),
    )


def relax(path, steps):
    # Low-pass the lateral jumps where two carriageways collapse into one.
    points = np.asarray(path, dtype=float)
    for _ in range(steps):
        points[1:-1] += (points[:-2] + points[2:] - 2 * points[1:-1]) * 0.32
    return geo.LineString(points).simplify(2.0 if steps else 0.3)


def curve(path, steps=6):
    """Replace polyline kinks by tangent quadratic fillets with shared endpoints."""
    points = np.asarray(relax(path, steps).coords)
    result = [points[0]]
    for a, b, c in zip(points, points[1:], points[2:]):
        left, right = a - b, c - b
        u, v = np.linalg.norm(left), np.linalg.norm(right)
        reach = min(55, 0.45 * u, 0.45 * v) if steps else 0
        if reach == 0:
            result.append(b)
            continue
        start, end = b + left * (reach / u), b + right * (reach / v)
        samples = max(2, math.ceil(reach / 10))
        result.extend(
            (1 - t) ** 2 * start + 2 * (1 - t) * t * b + t * t * end
            for t in np.linspace(0, 1, samples + 1)
        )
    result.append(points[-1])
    return geo.LineString(result).simplify(0.32)


def network(roads, river, spans, blocks, *, finish=finish_approaches):
    decks = [d for pieces in spans.values() for _, _, d in pieces]
    ramps = dict(approaches(spans))
    fixed = {v: k for k, v in ramps.items()}
    graph = skeleton(roads, decks, ramps, river)
    forbidden = geo.union_all(
        [
            river.buffer(12),
            *[d.buffer(44) for d in decks],
            *[geo.Polygon(b["points"]) for b in blocks],
        ]
    )
    geo.prepare(forbidden)
    shore = river.buffer(100)
    geo.prepare(shore)
    bounds = geo.box(0, 0, WIDTH, HEIGHT).boundary
    node(graph)
    condense(graph, fixed)
    reconnect(graph, fixed, forbidden)
    node(graph)
    condense(graph, fixed)
    close_gaps(graph, fixed, forbidden, shore)
    node(graph)
    condense(graph, fixed)
    # Remove lanes folding back into their own intersection after snapping.
    for _ in range(6):
        trim(graph, fixed, shore, bounds)
        seen = defaultdict(list)
        remove = set()
        for path, _ in trace(graph, fixed):
            if path[0] == path[-1]:
                if not set(path) & fixed.keys():
                    remove.update(path[1:-1])
                continue
            seen[frozenset((path[0], path[-1]))].append(path)
        for paths in seen.values():
            if len(paths) < 2:
                continue
            keep = []
            for path in sorted(paths, key=lambda p: geo.LineString(p).length):
                line = geo.LineString(path)
                if len(path) > 2 and any(
                    line.hausdorff_distance(other) < 50 for other in keep
                ):
                    remove.update(path[1:-1])
                else:
                    keep.append(line)
        if not remove:
            break
        graph.remove_nodes_from(remove)
    for p in list(graph):
        if p not in fixed and graph.degree(p) == 0:
            graph.remove_node(p)
    if finish:
        finish(graph, fixed, forbidden)
    for p, q in ramps.items():
        assert graph.degree(q) > 0, ("disconnected ramp", p, q)
        link(graph, p, q, 2)
    plots = geo.STRtree([geo.Polygon(b["points"]) for b in blocks])
    result = []
    for path, widths in trace(graph, ramps):
        start = int(path[0] in ramps)
        end = len(path) - int(path[-1] in ramps)
        if end - start < 2:
            line = geo.LineString(path)
        else:
            for steps in [6, 2, 0]:
                run = curve(path[start:end], steps)
                line = geo.LineString(path[:start] + list(run.coords) + path[end:])
                if start or end < len(path):
                    # Reserve the first 38 m on the bridge axis for the rails.
                    pts = list(line.coords)
                    for j, k in [(0, 1), (-1, -2)]:
                        if pts[j] not in ramps:
                            continue
                        a, b, c = map(np.array, (pts[j], pts[k], pts[2 * k - j]))
                        reach = min(21, 0.43 * np.linalg.norm(c - b))
                        if reach < 3:
                            continue
                        left = b + (a - b) * (reach / 60)
                        right = b + (c - b) * (reach / np.linalg.norm(c - b))
                        fillet = [
                            (1 - t) ** 2 * left + 2 * (1 - t) * t * b + t * t * right
                            for t in np.linspace(0, 1, 7)
                        ]
                        if k == 1:
                            pts[1:2] = fillet
                        else:
                            pts[-2:-1] = fillet[::-1]
                    line = geo.LineString(pts)
                if not len(plots.query(line, predicate="intersects")):
                    break
        result.append((int(sum(widths) / len(widths) >= 1.5) + 1, line))
    # Filleting can pull one arm just across another. Split the receiving
    # street and snap the entire adjoining junction, including every branch.
    ls = np.array([line for _, line in result])
    repairs = {}
    cuts = defaultdict(list)
    for i, j in zip(*geo.STRtree(ls).query(ls, predicate="crosses")):
        if i >= j:
            continue
        for pt in geo.get_parts(ls[i].intersection(ls[j])):
            assert pt.geom_type == "Point"
            for k in [i, j]:
                end = min(
                    [ls[k].coords[0], ls[k].coords[-1]],
                    key=lambda a: geo.Point(a).distance(pt),
                )
                if geo.Point(end).distance(pt) < 8:
                    assert end not in ramps
                    repairs[end] = pt.coords[0]
                else:
                    cuts[k].append(ls[k].project(pt))
    from shapely.ops import substring

    final = {}
    for k, (width, line) in enumerate(result):
        limits = sorted({0, *cuts[k], line.length})
        for a, b in zip(limits, limits[1:]):
            coords = list((substring(line, a, b) if k in cuts else line).coords)
            for i in [0, -1]:
                coords[i] = repairs.get(coords[i], coords[i])
            # Quantize consistently before the native single precision export.
            arm = geo.LineString(np.round(coords, 5))
            key = arm.normalize().wkb
            # Two previously distinct branches can coincide after snapping.
            if key not in final or width > final[key][0]:
                final[key] = width, arm
    return list(final.values())
