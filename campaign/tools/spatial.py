"""Write a campaign picking mesh with the area number encoded in Z."""

import struct
import zlib

import numpy as np

from formats import u32
from scenario_io import Scenario, read_areas
from regions import sh
from terrain import OFFSET


def uint(n):
    return struct.pack("<I", n)


def compress(data):
    c = zlib.compressobj(9)
    raw = c.compress(data) + c.flush(zlib.Z_SYNC_FLUSH)
    return uint(len(raw) + 4) + uint(len(data)) + raw


def spatial_index(template, scenario, zones):
    areas = read_areas(Scenario(scenario).parts[0])[3]
    triangles = []
    # Slot zero is the stock off-map sentinel. Visible areas have a gap,
    # but the picking mesh must continue to meet at each link.
    assert len(areas) == len(zones) + 1
    sentinel = areas[0]
    v = np.array(sentinel["vertices"])[:, :3]
    v[:, 2] = 0
    triangles.extend(v[np.array(sentinel["triangles"])[:sentinel["border_triangles"][0]]])
    for area, poly in zip(areas[1:], zones.values(), strict=True):
        # Long fans on circular coastlines can overlap more than 32
        # bounding boxes in one leaf. Split before triangulating.
        x0, y0, x1, y1 = poly.bounds
        step = 150000
        x, y = np.meshgrid(np.arange(x0, x1, step), np.arange(y0, y1, step))
        boxes = sh.box(x.ravel(), y.ravel(), x.ravel() + step, y.ravel() + step)
        pieces = sh.intersection(poly, boxes)
        cells = sh.get_parts(sh.constrained_delaunay_triangles(pieces))
        points = sh.get_coordinates(cells).reshape(-1, 4, 2)[:, :3, :]
        faces = np.empty((*points.shape[:2], 3))
        faces[:, :, :2] = points + OFFSET
        faces[:, :, 2] = 1000 * area["id"]
        triangles.extend(faces)
    return encode_triangles(template, triangles)


def encode_triangles(template, triangles):
    tris = np.array(triangles)
    lo = tris.min(axis=(0, 1))
    hi = tris.max(axis=(0, 1))
    q = np.rint((tris - lo) / (hi - lo) * 32767).astype(int)
    # Very short coastal edges can collapse under 15-bit quantization.
    # A zero-area triangle has no pickable surface.
    q = q[np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])[:, 2] != 0]
    tris = q / 32767 * (hi - lo) + lo
    lower, upper = tris.min(axis=1), tris.max(axis=1)
    buffers = [[], [], [], []]
    nodes = []
    for axis in range(3):
        nodes.extend(
            [struct.pack("<If", axis, hi[axis]), struct.pack("<If", 0x20000000 | axis, lo[axis])]
        )

    def partition(ids):
        count = len(ids)
        if count > 14:
            best = None
            for axis in (2, 0, 1):
                a, b = lower[ids, axis], upper[ids, axis]
                if min(a) == max(b):
                    continue
                edges = np.unique(np.concatenate([a, b]))
                pts = (edges[:-1] + edges[1:]) / 2
                left = np.searchsorted(np.sort(a), pts)
                right = count - np.searchsorted(np.sort(b), pts)
                costs = np.maximum(left, right) + 0.4 * (left + right - count)
                costs[np.maximum(left, right) == count] = count * 2
                ix = np.argmin(costs)
                if best is None or best[0] > costs[ix]:
                    best = (costs[ix], axis, pts[ix])
                if axis == 2 and costs[ix] < 0.9 * count:
                    break
            if best and best[0] < count * 2:
                _, axis, pos = best
                index = len(nodes)
                nodes.append(None)
                partition(ids[upper[ids, axis] > pos])
                jump = (len(nodes) - index) * 8
                nodes[index] = struct.pack("<If", 0x40000000 | jump | axis, pos)
                partition(ids[lower[ids, axis] < pos])
                return
        assert 1 <= count <= 32, count
        # Each small packed subtree has just one leaf. The main tree branches
        # high side first, with an 8-byte aligned jump to the low side.
        nodes.append(struct.pack("<II", 0x90000000 | (len(buffers[0]) << 2), count))
        points = q[ids].reshape(-1, 3)
        n = len(points)
        delta = np.diff(points, axis=0, prepend=np.zeros((1, 3), int)) % 32768
        # Always delta-code from the previous vertex. Zeroes cover the
        # predictor stream and pad to the game's 12-byte vertex allocation.
        vertices = uint(n) + uint(32767) + delta.astype("<u2").tobytes() + bytes(6 * n)
        buffers[0].append(compress(vertices) + compress(bytes.fromhex("f5fffd7f") * n))
        codes = list(range(min(n, 8))) + [9] * max(0, n - 8) + [0]
        indices = bytes(a + 16 * b for a, b in zip(codes[::2], codes[1::2]))
        buffers[1].append(uint(n) + compress(indices))
        buffers[2].append(compress(bytes([64]) + bytes([65]) * (count - 1)))
        buffers[3].append(compress(bytes([128 + count - 1])))

    partition(np.arange(len(q)))
    header = bytearray(template[:246])
    assert header[8:12] == b"CNDF" and header[212] == header[221] == 1
    struct.pack_into("<fff", header, 64, *lo)
    struct.pack_into("<fff", header, 84, *hi)
    struct.pack_into("<I", header, 104, len(q))
    struct.pack_into("<I", header, 230, len(buffers[0]))
    storage = bytearray()

    def offset(p):
        struct.pack_into("<I", header, p, len(storage))

    for i, buf in enumerate(buffers):
        table = np.cumsum([0] + list(map(len, buf[:-1]))).astype("<u4").tobytes()
        if i == 3:
            storage.extend(bytes(-len(storage) % 8))
            offset(116)
            storage.extend(b"".join(nodes))
            offset(164)
            storage.extend(table)
        if i:
            offset({1: 140, 2: 128, 3: 152}[i])
        storage.extend(b"".join(buf))
        if i < 3:
            offset(176 + 12 * i)
            storage.extend(table)
    offset(242)
    # Storage is embedded in the only OBJE. Its size and all following
    # section offsets move together in this uncompressed CNDF.
    tail = template[246 + u32(template, 242) :]
    result = header + storage + tail
    change = len(result) - len(template)
    toc = u32(template, 16) + change
    assert result[toc : toc + 4] == b"TOC0"
    struct.pack_into("<I", result, 16, toc)
    struct.pack_into("<I", result, 32, len(result))
    for i in range(u32(result, toc + 4)):
        p = toc + 8 + i * 24 + (16 if i == 0 else 8)
        struct.pack_into("<I", result, p, u32(result, p) + change)
    return bytes(result)
