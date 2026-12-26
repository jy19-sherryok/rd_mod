"""Check every bridge axis against the largest connected road network."""

from collections import Counter
import json
import struct
from bake import OUT, GAME, NAME, SOURCE, LARGE
import numpy as np
import shapely as geo
from mapinfo import chunks
from scenario_io import Edat, Ndf


def source_roads():
    ndf = Ndf((SOURCE / "Items.sav").read_bytes())
    roads = []
    for item in ndf.read(0)[0]["Items"]:
        if ndf.cls(item["ref"]) != "TSaveDescriptorItemPath":
            continue
        path = ndf.read(item["ref"])[0]
        if path.get("SegmentSceneryDescriptors", [None])[0] == "Road":
            roads.append(geo.LineString(np.asarray(path["Positions"])[:, :2]))
    return geo.STRtree(roads)


def verify(archive=None):
    if archive is None:
        raw = (GAME / "Gen/DatasMap" / NAME / "Navigation.iff").read_bytes()
        at = raw.index(b"R0AD")
        data = raw[at + 8 : at + 8 + struct.unpack_from("<I", raw, at + 4)[0]]
        vertex, edge = 16, 12
    else:
        raw = Edat(archive).get(r"output\mapinfo.win")
        data = next(c.payload for c in chunks(raw) if c.tag == b"R0AD")
        vertex, edge = 12, 6
    n, m, a, b, c, _ = struct.unpack_from("<2H4I", data)
    assert b == a + vertex * n and c == b + edge * m
    points = np.array(
        [struct.unpack_from("<ff", data, a + i * vertex + 4) for i in range(n)]
    )
    edges = np.array([struct.unpack_from("<HH", data, b + i * edge) for i in range(m)])
    roots = list(range(n))

    def parent(idx):
        while roots[idx] != idx:
            idx = roots[idx]
        return idx

    for x, y in edges:
        roots[parent(y)] = parent(x)
    main, connected = Counter(parent(i) for i in range(n)).most_common(1)[0]
    lines = geo.linestrings(points[edges])
    tree = geo.STRtree(lines)
    roads = source_roads()
    metadata = json.loads((SOURCE / "source.json").read_text())
    scale = metadata["worldUnitsPerMeter"]
    details = []
    for i, bridge in enumerate(metadata["bridges"]):
        axis = (
            np.array(bridge) + [metadata["insetXMetres"], metadata["insetYMetres"]]
        ) * [metadata.get("scaleX", scale), scale]
        p, q = axis[0], axis[-1]
        # Check the entire exit to its first junction, not just the span.
        # Otherwise an older bake with identical bridge axes can pass.
        arms = []
        for end in (p, q):
            matches = roads.query(geo.Point(end), predicate="dwithin", distance=1)
            if len(matches) != 1:
                raise ValueError(
                    f"Bridge {i} has {len(matches)} approach roads at {end}"
                )
            arm = roads.geometries[matches[0]]
            arms.append(geo.get_coordinates(arm.segmentize(10 * scale)))
        deck = geo.get_coordinates(geo.LineString(axis).segmentize(10 * scale))
        samples = geo.points(np.vstack([deck, *arms]))
        near = tree.nearest(samples)
        errors = geo.distance(samples, lines[near]) / scale
        components = {parent(edges[k, 0]) for k in near}
        details.append(
            dict(
                index=i,
                components=len(components),
                on_main=components == {main},
                max_error_m=float(errors[: len(deck)].max()),
                approach_error_m=float(errors[len(deck) :].max()),
            )
        )
    name = "converted" if archive else "source"
    (OUT / f"bridges-{name}.json").write_text(json.dumps(details, indent=2))
    failed = [
        row
        for row in details
        if not row["on_main"] or max(row["max_error_m"], row["approach_error_m"]) >= 10
    ]
    print(
        name,
        n,
        m,
        len(details),
        "bridges",
        len(failed),
        "outside tolerance",
        failed[:2],
    )
    if LARGE:
        print("Main component", connected, "of", n)
        assert n and m and connected >= 0.90 * n
        if not metadata["bridges"]:
            return []
    if not details or failed:
        raise ValueError(f"{name}: bridge or approach outside primary road network")
    return details


if __name__ == "__main__":
    import sys
    from pathlib import Path

    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
