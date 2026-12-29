"""Upgrade the land-only amphibious graph of our five imported coast maps."""

from collections import Counter
import struct
import numpy as np
from scipy.spatial import cKDTree
from scipy import ndimage
import networkx as nx

import tactical as t
import battle_export as ex
import mapinfo

NAV = r"output\mapinfo.win"


def tree(points):
    # Native GRA3 alternates X/Y and stores each child's outer extent.
    def split(ids, axis):
        if len(ids) <= 7:
            data = struct.pack("<H", 2 * len(ids)) + ids.astype("<u2").tobytes()
            return data + bytes(-len(data) % 4)
        ids = ids[np.argsort(points[ids, axis], kind="stable")]
        left, right = np.array_split(ids, 2)
        a = split(left, 1 - axis)
        high = max(points[left, axis] + points[left, 2])
        low = min(points[right, axis] - points[right, 2])
        return (
            struct.pack("<HHff", 1, 1 + len(a) // 2, high, low) + a + split(right, 1 - axis)
        )

    return split(np.arange(len(points)), 0)


def unpack(raw):
    rows = mapinfo.nodes(raw)
    n, cutoff, start, a, b, c, d = struct.unpack_from("<HH5I", raw, 16)
    assert n == len(rows) and start == 52 and a == 52 + 24 * n and d + 4 == len(raw)
    assert rows[cutoff - 1][2] == rows[-1][2] == -1

    def lists(start, end, col):
        data = np.frombuffer(raw[4 + start : 4 + end], "<u2")
        return [list(map(int, data[r[col] : s[col]])) for r, s in zip(rows, rows[1:])]

    links = lists(a, b, 3)
    roads = lists(b, c, 4)[: cutoff - 1]
    assert all(i in links[j] for i, adj in enumerate(links) for j in adj)
    assert sorted(k for adj in roads for k in adj) == list(range(cutoff, n - 1))
    assert all(rows[k][4] == i for i, adj in enumerate(roads) for k in adj)
    return rows, cutoff, links, roads


def patch_graph(raw, root):
    rows, cut, edges, roads = unpack(raw)
    assert all(not (n[5] & 15) for n in rows[: cut - 1])
    size = np.array(t.dimensions(root))
    old = np.array(rows[: cut - 1])
    # Actual shoreline is at 8525 world units. Fill open water only and
    # connect to original dry nodes across a single coast transition.
    h = ex.terrain(root)

    def sample(points):
        return ndimage.map_coordinates(
            h,
            np.moveaxis((points / size * h.shape[::-1])[..., ::-1], -1, 0),
            order=1,
            mode="nearest",
        )

    step = 20000
    xx, yy = np.meshgrid(*[np.arange(step / 2, s, step) for s in size])
    grid = np.c_[xx.ravel(), yy.ravel()]
    wet = grid[sample(grid) < 2598]
    dist, near = cKDTree(old[:, :2]).query(wet)
    wet = wet[dist > 4000]
    n = cut - 1
    add = len(wet)
    assert 0 < add < 12000 and len(rows) + add < 65535
    points = np.vstack((old[:, :3], np.c_[wet, np.full(add, step)]))
    graph = nx.Graph()
    graph.add_nodes_from(range(n + add))
    graph.add_edges_from((i, j) for i, adj in enumerate(edges[:n]) for j in adj)
    ix, iy = cKDTree(wet).query_pairs(step * 1.43, output_type="ndarray").T
    dry = cKDTree(old[:, :2])
    lengths, indices = dry.query(wet, k=4, distance_upper_bound=62000)
    j, k = np.where(np.isfinite(lengths))
    pairs = np.vstack([np.c_[ix + n, iy + n], np.c_[j + n, indices[j, k]]])
    start, end = points[pairs, :2].transpose(1, 0, 2)
    levels = sample(
        start[:, None, :]
        + (end - start)[:, None, :] * np.linspace(0, 1, 13)[None, :, None]
    )
    # Avoid shortcuts over a headland or through a second channel.
    land = levels >= 2598
    keep = (np.diff(land.astype(int), axis=1) >= 0).all(axis=1) & (
        land[:, -1] == (pairs[:, 1] < n)
    )
    for i, j in pairs[keep]:
        if j < n and (graph.degree(i) >= 13 or graph.degree(j) >= 18):
            continue
        graph.add_edge(int(i), int(j))
    groups = sorted(nx.connected_components(graph), key=len, reverse=True)
    assert len(groups) < rows[n][5] // 16 + add
    # Component labels are shared by connected land and sea sectors.
    flags = {
        i: 16 * (k + 1) | (8 if i >= n else 0) for k, g in enumerate(groups) for i in g
    }
    newcut = cut + add
    links, refs, body = [], [], bytearray()

    def write(pos, neighbors, offset, flag):
        body.extend(struct.pack("<fffIII", *pos, len(links), offset, flag))
        links.extend(neighbors)

    for i, pt in enumerate(points):
        write(pt, sorted(graph[i]), len(refs), flags[i])
        if i < n:
            refs.extend(j + add for j in roads[i])
    # Keep the two end markers, all road coordinates, direction tables
    # and terrain-to-road/road-to-terrain associations.
    shift = 16 * (len(groups) + 1) - rows[n][5]
    for i in range(n, len(rows)):
        row = rows[i]
        write(
            row[:3],
            [j + add for j in edges[i]] if i < len(edges) else [],
            row[4],
            row[5] + shift if row[5] else 0,
        )
    out = bytearray(raw[:56]) + body
    offsets = []
    for block in [
        np.asarray(links, "<u2").tobytes(),
        np.asarray(refs, "<u2").tobytes(),
        tree(points),
    ]:
        offsets.append(len(out) - 4)
        out += block + bytes(-len(block) % 4)
    struct.pack_into(
        "<HH5I", out, 16, len(rows) + add, newcut, 52, *offsets, len(out) - 4
    )
    result = bytes(out)
    rr, cc, adj, roads2 = unpack(result)
    assert (
        cc == newcut
        and [[j - add for j in a] for a in roads2[:n]] == roads
        and not any(roads2[n:])
    )
    assert [[j - add for j in a] for a in adj[cc:]] == edges[cut:]
    assert all(
        tuple(a[:3]) == tuple(b[:3]) for a, b in zip(rows[cut:], rr[cc:], strict=True)
    )
    assert all(set(adj[i]) == set(graph[i]) for i in graph)
    assert sum(i >= n for i in groups[0]) > add * 0.9 and len(groups[0]) > 0.94 * (
        n + add
    )
    return result


def verify(raw, root, plan):
    rows, cut, links, roads = unpack(raw)
    pts = np.array(rows[: cut - 1])
    size = np.array(t.dimensions(root))
    graph = nx.Graph()
    graph.add_nodes_from(range(cut - 1))
    graph.add_edges_from((i, k) for i in graph for k in links[i])
    main = max(nx.connected_components(graph), key=len)
    assert any(roads[i] for i in main if i < len(roads))

    def nearest(xy, sea):
        ds = (
            np.linalg.norm(pts[:, :2] - np.array(xy) * size / 10000, axis=1) - pts[:, 2]
        )
        ids = np.flatnonzero(((pts[:, 5].astype(int) & 8) > 0) == sea)
        i = int(ids[np.argmin(ds[ids])])
        return i, ds[i]

    stats = Counter()
    for zone in plan["zones"]:
        b = zone["battle"]
        if t.maps()[b["map"]]["root"] != root:
            continue
        for s in b["spawns"]:
            if s["kind"] not in ("sea", "command", "ground"):
                continue
            # A single port may own both land and sea corridors.
            sea = s["kind"] == "sea" or (s["kind"] == "command" and
                  ex.sample(root, np.asarray(s["xy"]) * size / 10000)[0] < 2601 * 215000 / 65535)
            i, d = nearest(s["xy"], sea)
            assert i in main and d <= 0, (zone["name"], s, i, d)
            stats[("sea-" if sea else "land-") + s["kind"]] += 1
            if zone["id"] == "z03" and sea:
                a, _ = nearest([3891, 4171], False)
                assert nx.has_path(graph, i, a)
    return stats


def build(source, dest, root, plan):
    import business as ub

    original = ub.Edat(source)
    before = original.get(NAV)
    upgraded = patch_graph(mapinfo.path(before, 1).payload, root)
    new = mapinfo.replace_path(before, mapinfo.Chunk(b"PATH", 1, upgraded))
    original.write(dest, {NAV: new})
    actual = ub.Edat(dest)
    assert actual.get(NAV) == new
    assert original.entries.keys() == actual.entries.keys()
    assert all(actual.get(k) == original.get(k) for k in original.entries if k != NAV)
    print(root, verify(upgraded, root, plan), flush=True)
