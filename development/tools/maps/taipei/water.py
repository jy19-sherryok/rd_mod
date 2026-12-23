"""Weld sub-grid edges and remove collapsed XY faces in the water import copy."""

import struct
import numpy as np
from ndf_source import unpack


def cleaned_water(raw, expected_height=None):
    data = unpack(raw)
    toc = struct.unpack_from("<Q", data, 16)[0]
    sections = {
        name.rstrip(b"\0"): data[o : o + size]
        for name, o, size in struct.iter_unpack("<8sQQ", data[toc + 8 :])
    }
    o = sections[b"OBJE"]

    def u(p):
        return struct.unpack_from("<I", o, p)[0]

    objects = []
    p = 0
    while p < len(o):
        cls = u(p)
        p += 4
        fields = {}
        while u(p) != 0xABABABAB:
            idx, ty = u(p), u(p + 4)
            p += 8
            start = p
            if ty == 17:
                p += 4 + 16 * u(p)
            elif ty == 20:
                p += 4 + u(p)
            else:
                p += {9: 12, 11: 12, 3: 4, 7: 4, 2: 4, 1: 1}[ty]
            fields[idx] = (start, p)
        p += 4
        objects.append((cls, fields))
    assert p == len(o) and objects[0][0] == 0
    changes = []
    # Only the first array contains horizontal sheets. Do not alter vertical skirts.
    start, end = objects[0][1][0]
    refs = []
    dropped = 0
    for j in range(u(start)):
        pos = start + 4 + 16 * j
        surface = objects[u(pos + 8)][1]
        vb = objects[u(surface[2][0] + 4)][1]
        ib = objects[u(surface[3][0] + 4)][1]
        v = (
            np.frombuffer(o, dtype="<f4", count=u(vb[6][0]) * 3, offset=vb[7][0] + 4)
            .reshape(-1, 3)
            .astype("f8")
        )
        if expected_height is not None:
            assert np.allclose(v[:, 2], expected_height, atol=1), (
                j,
                v[:, 2].min(),
                v[:, 2].max(),
            )
        stride = u(ib[11][0])
        n = u(ib[9][0])
        assert stride in (2, 4) and u(ib[10][0]) == stride * n
        tri = np.frombuffer(
            o, dtype="<u" + str(stride), count=n, offset=ib[10][0] + 4
        ).reshape(-1, 3)
        # Two distinct source coordinates can quantize to one native vertex.
        # Weld the whole edge (at most 0.22 m), including neighbouring faces.
        for left, right in zip(tri.T, np.roll(tri, 1, axis=1).T):
            tiny = np.linalg.norm(v[left] - v[right], axis=1) <= 16
            if tiny.any():
                tri = tri.copy()
                for a, b in zip(left[tiny], right[tiny]):
                    tri[tri == max(a, b)] = min(a, b)
        a, b, c = v[tri].transpose(1, 0, 2)
        valid = np.cross(b - a, c - a)[:, 2] != 0
        dropped += int((~valid).sum())
        if valid.any():
            refs.append(o[pos : pos + 16])
        if valid.all() or not valid.any():
            continue
        fixed = tri[valid]
        changes.extend(
            [
                (*ib[9], struct.pack("<I", fixed.size)),
                (*ib[10], struct.pack("<I", fixed.nbytes) + fixed.tobytes()),
            ]
        )
    if dropped == 0:
        return raw, 0
    if len(refs) < u(start):
        changes.append((start, end, struct.pack("<I", len(refs)) + b"".join(refs)))
    for a, b, value in sorted(changes, reverse=True):
        o = o[:a] + value + o[b:]
    sections[b"OBJE"] = o
    result = bytearray(data[:40])
    table = []
    for name, section in sections.items():
        table.append(struct.pack("<8sQQ", name, len(result), len(section)))
        result.extend(section)
    struct.pack_into("<Q", result, 16, len(result))
    result.extend(b"TOC0" + struct.pack("<I", len(table)) + b"".join(table))
    struct.pack_into("<Q", result, 32, len(result))
    return bytes(result), dropped
