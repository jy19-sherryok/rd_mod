"""Local drivable surfaces for the three short Penghu spans missing in the bake."""

import copy
import hashlib
import struct
import zlib

import numpy as np

OBJECTS = r"output\occlusioninfo_objectsonly.kdt"
PREFIX = r"output\occlusioninfo_"
NAMES = tuple(f"deck{i}.kdt" for i in range(3))
# The coordinates, deck width and heights belong only to this particular bake.
# A new ObjectsOnly mesh needs a new coverage check before reusing the patches.
BAKE = "8c39504dad816ff31f56c0100409e61c16027f42fb7aacaab29786e4f7c590de"


def spans(source):
    def world(line):
        return (
            np.array(line) + [source["insetXMetres"], source["insetYMetres"]]
        ) * source["worldUnitsPerMeter"]

    _, south, north = source["bridges"]
    segments = [world(south[1:3]), world(north[:2]), world(north[1:3])]
    # Compare endpoints too. A shifted road can retain the same span lengths.
    expected = [
        [[1115575, 580129], [1117212, 583562]],
        [[1079326, 491875], [1080685, 494500]],
        [[1080685, 494500], [1081797, 497744]],
    ]
    if not np.allclose(segments, expected, rtol=0, atol=1):
        raise ValueError("Recheck Penghu deck geometry after source change")
    return dict(zip(NAMES, segments, strict=True))


def kddata(raw):
    if raw[40:44] != bytes(4):
        raise ValueError("Not an unpacked KDT")
    toc = struct.unpack_from("<Q", raw, 16)[0]
    tag, start, length = struct.unpack_from("<8sQQ", raw, toc + 8)
    assert tag.rstrip(b"\0") == b"OBJE" and start == 40
    return raw[start : start + length]


def vertices(raw):
    body = kddata(raw)
    low, high = (
        np.frombuffer(body, "<f4", 3, offset).astype(float) for offset in [24, 44]
    )
    size, original = struct.unpack_from("<II", body, 206)
    ar = zlib.decompressobj(-15).decompress(body[216 : 210 + size])
    count, mask = struct.unpack_from("<II", ar)
    assert len(ar) == original and mask == 32767
    deltas = np.frombuffer(ar, "<u2", 3 * count, 8).reshape(-1, 3)
    return low + (high - low) * (np.cumsum(deltas.astype(int), axis=0) & mask) / mask


def mesh(template, segment):
    """Write a 1.1.4 streamed mesh with one leaf and a pair of triangles."""
    if hashlib.sha256(template).hexdigest() != BAKE:
        raise ValueError("Recheck Penghu deck coverage after rebake")
    # Extend each end by 380 world units so that the skew edges meet at bends.
    a, b = np.array(segment)
    v = (b - a) / np.linalg.norm(b - a)
    perp = np.array([-v[1], v[0]]) * 1075
    a = a - 380 * v
    b = b + 380 * v
    verts = np.array([a - perp, b + perp, a + perp, b - perp])
    lo = np.r_[verts.min(0), 9531.0].astype("<f4")
    hi = np.r_[verts.max(0), 9532.0].astype("<f4")
    coords = np.column_stack((verts, np.full(4, lo[2])))
    p = np.rint((coords - lo) / (hi - lo) * 32767).astype("i4")
    dp = (np.diff(p, axis=0, prepend=np.zeros((1, 3), "i4")) & 32767).astype("<u2")

    def num(i):
        return struct.pack("<I", i)

    def pack(a):
        compressed = zlib.compress(a, 9)
        return num(len(compressed)) + num(len(a)) + compressed[:-4]

    # Four delta-coded positions, per-vertex flags and packed normals.
    vb = num(4) + num(32767) + dp.tobytes() + bytes(2) + b"\xff" * 22
    raw = pack(vb) + pack(bytes.fromhex("f5fffd7f") * 4)
    vi = len(raw)
    raw += num(0)
    # Two adjacent triangles (0,1,2), (1,0,3) with relative indices.
    ib = len(raw)
    raw += num(6) + pack(bytes.fromhex("101232"))
    ii = len(raw)
    raw += num(0)
    tl = len(raw)
    raw += pack(bytes.fromhex("4041"))
    ti = len(raw)
    raw += num(0)
    raw += bytes(-len(raw) % 8)
    # Six bounds, subtree reference, then one leaf covering both faces.
    mo = len(raw)
    for axis in range(3):
        raw += struct.pack("<IfIf", axis, hi[axis], 0x20000000 | axis, lo[axis])
    raw += struct.pack("<If", 0x10000002, hi[2])
    ci = len(raw)
    raw += num(0)
    cs = len(raw)
    raw += pack(b"\x81")
    # Preserve the converter's class schema and relocate the TOC.
    header = bytearray(template[:246])
    assert header[40:44] == bytes(4)
    header[64:76] = lo.tobytes()
    header[84:96] = hi.tobytes()
    for off, x in enumerate([2, mo, tl, ib, cs, ci, vi, ii, ti]):
        struct.pack_into("<I", header, 104 + off * 12, x)
    struct.pack_into("<I", header, 242, len(raw))
    old = kddata(template)
    d = len(raw) + 210 - len(old)
    body = header + raw + template[40 + len(old) - 4 :]
    off = struct.unpack_from("<Q", template, 16)[0] + d
    struct.pack_into("<Q", body, 16, off)
    struct.pack_into("<Q", body, 32, len(body))
    assert body[off : off + 4] == b"TOC0"
    for pos in range(off + 8, len(body), 24):
        idx = pos + (16 if body[pos : pos + 4] == b"OBJE" else 8)
        struct.pack_into("<Q", body, idx, struct.unpack_from("<Q", body, idx)[0] + d)
    assert np.abs(vertices(bytes(body)) - coords).max() < 0.15
    return bytes(body)


def with_decks(ed, source):
    """Preserve the imported EDAT radix tree, including the shared TMS keys."""
    patches = {name: mesh(ed.get(OBJECTS), seg) for name, seg in spans(source).items()}
    keys = {PREFIX + name for name in patches}
    if keys.intersection(ed.entries):
        if not keys.issubset(ed.entries) or any(
            ed.get(PREFIX + name) != raw for name, raw in patches.items()
        ):
            raise ValueError("Partial or changed Penghu deck overlays")
        return ed
    content = bytearray(ed.data)
    pos = ed.entries[OBJECTS][0]
    if content[pos + 40 : pos + 56] != b"objectsonly.kdt\0":
        raise ValueError("Unexpected Penghu object directory")
    out = bytearray()
    for name, m in patches.items():
        label = name.encode() + b"\0"
        label += bytes(len(label) % 2)
        out += (
            struct.pack(
                "<IIQQ16s",
                0,
                40 + len(label),
                len(content) - ed.start,
                len(m),
                hashlib.md5(m).digest(),
            )
            + label
        )
        content.extend(m)
        content.extend(bytes(-len(content) % ed.align))

    # Insert sorted siblings before objectsonly.kdt and grow non-terminal parents.
    def walk(i, end):
        while i < end:
            head, span = struct.unpack_from("<II", content, i)
            stop = i + span if span else end
            if i <= pos < stop:
                if head:
                    if span:
                        struct.pack_into("<I", content, i + 4, span + len(out))
                    walk(i + head, stop)
                else:
                    assert i == pos
                return
            i = stop

    end = ed.index + ed.index_size
    walk(ed.index, end)
    assert end + len(out) <= ed.start
    content[pos : end + len(out)] = out + content[pos:end]
    struct.pack_into("<I", content, 29, ed.index_size + len(out))
    struct.pack_into("<I", content, 37, len(content) - ed.start)
    content[49:65] = hashlib.md5(content[ed.index : end + len(out)]).digest()
    result = copy.copy(ed)
    result.data = bytes(content)
    result.index_size += len(out)
    result.entries = {}
    result.walk(result.index, end + len(out), "")
    assert result.entries.keys() == ed.entries.keys() | keys
    assert all(result.get(PREFIX + name) == raw for name, raw in patches.items())
    return result
