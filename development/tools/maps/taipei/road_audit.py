"""Check that each bridge axis is covered by the same component of the road graph."""

import json
import struct
from bake import OUT, GAME, NAME
import numpy as np
import shapely as geo
from mapinfo import chunks
from scenario_io import Edat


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
    lines = geo.linestrings(points[edges])
    tree = geo.STRtree(lines)
    metadata = json.loads((OUT / "Taipei/source.json").read_text())
    scale = metadata["worldUnitsPerMeter"]
    details = []
    for i, bridge in enumerate(metadata["bridges"]):
        p, q = (
            np.array(bridge) + [metadata["insetXMetres"], metadata["insetYMetres"]]
        ) * scale
        samples = geo.points(np.linspace(p, q, 21))
        near = tree.nearest(samples)
        error = float(geo.distance(samples, lines[near]).max() / scale)
        components = len({parent(edges[k, 0]) for k in near})
        details.append(dict(index=i, components=components, max_error_m=error))
    name = "converted" if archive else "source"
    (OUT / f"bridges-{name}.json").write_text(json.dumps(details, indent=2))
    failed = [
        row for row in details if row["components"] != 1 or row["max_error_m"] > 10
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
    return details


if __name__ == "__main__":
    import sys
    from pathlib import Path

    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
