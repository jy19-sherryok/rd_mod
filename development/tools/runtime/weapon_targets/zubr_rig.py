"""Rigidly skin the two existing Zubr mounts. No geometry or texture conversion."""

from hashlib import sha256
from pathlib import Path
import struct
import sys
import zlib

import numpy as np

from weapon_targets.apron import directory


# Observed in landing26 ZUBR, in SPK units (+X ahead, Y negated from the
# right-handed model). Ring centre, exposed barrel root, muzzle cap centre.
# Pivoting each short external tube around the dome centre would detach it.
MOUNTS = (
    ((2432.106, -1172.395, 1441.291), (2597.184, -1171.569, 1617.749), (2899.353, -1168.918, 1616.064)),
    ((2436.650, 1253.885, 1427.382), (2594.032, 1254.367, 1618.038), (2896.201, 1257.034, 1616.354)),
)
# One draw per rigid child, in YEMA726 skeleton order. Bounds measured in
# mesh space from the corresponding original triangles, before pivot offsets.
BONES = (4, 6, 9, 11)
BOXES = (
    (2597.040, -1198.868, 1588.735, 2899.540, -1141.211, 1643.392),
    (2220.383, -1384.696, 1439.823, 2643.829, -960.096, 1685.552),
    (2593.888, 1227.082, 1589.025, 2896.385, 1284.741, 1643.682),
    (2224.926, 1041.585, 1425.914, 2648.372, 1466.185, 1671.643),
)
# Exact face IDs from the round-trip first submesh, checked against both
# packed buffers. Indices preserve the original winding. The two separate
# muzzle quads are included with the barrels. Refuse a changed mesh.
FACE_IDS = (
    (1552, 1553, 1554, 1555, 1556, 1557, 1690, 1691, 1692, 1693, 1694, 1695, 1719, 1720),
    (1176, 1177, 1184, 1195, 1197, 1199, 1202, 1203, 1214, 1215, 1217, 1218, 1220, 1222,
     1234, 1242, 1243, 1244, 1245, 1252, 1253, 1256, 1261, 1262, 1270, 1272, 1277, 1287,
     1288, 1289, 1298, 1300, 1305, 1313, 1315, 1316, 1318, 1322, 1328, 1332, 1333, 1334,
     1335, 1336, 1337, 1350, 1355, 1358, 1359, 1360, 1365, 1366, 1376, 1378, 1398, 1400,
     1401, 1402, 1407, 1410, 1411, 1417, 1418, 1421, 1422, 1428, 1429, 1431, 1432, 1444,
     1451, 1452, 1453, 1454, 1455, 1458, 1469, 1470, 1471, 1472, 1477, 1484, 1487, 1488),
    (1540, 1541, 1542, 1543, 1544, 1545, 1684, 1685, 1686, 1687, 1688, 1689, 1717, 1718),
    (1179, 1180, 1185, 1201, 1204, 1205, 1208, 1209, 1223, 1225, 1226, 1227, 1230, 1232,
     1241, 1247, 1248, 1249, 1250, 1257, 1258, 1259, 1266, 1267, 1274, 1275, 1282, 1292,
     1293, 1294, 1302, 1306, 1311, 1317, 1319, 1320, 1321, 1325, 1329, 1342, 1343, 1344,
     1345, 1346, 1347, 1351, 1357, 1367, 1368, 1369, 1370, 1371, 1386, 1388, 1403, 1404,
     1405, 1406, 1409, 1413, 1414, 1419, 1420, 1423, 1424, 1437, 1438, 1439, 1440, 1446,
     1459, 1460, 1461, 1462, 1463, 1466, 1474, 1475, 1478, 1479, 1482, 1485, 1489, 1490),
)
IB_HASH = ("c77941b9bce86a5a0642543fde53047fb30baed044555dd4deca2f29496ce54d",
           "380a429aa9eb979a161b72a614efa0435c75234b45120dc463c29e03c9ade196")
VB_HASH = ("c79ee5b0c7633be8d2f18b4c0525d7f33a8c109abcd6b96611a658662553294a",
           "86e4b4ab2f1c1d438309e94f2ba3ae8a88bfc5c886257818c4c2ad7afa0594f7")


def _indices(spk, word):
    assert spk[:8] == b"MESHPCPC" and struct.unpack_from("<II", spk, 8) == (7, len(spk))
    start, size, count = struct.unpack_from("<III", spk, 52)
    entries = {name: struct.unpack_from("<H", spk, off + word)[0]
               for name, off in directory(spk, start, start + size)}
    ids = {i for name, i in entries.items() if "/zz_xju9_zubr_chi" in name}
    assert len(entries) == count and len(ids) == 3
    assert sum(i in ids for i in entries.values()) == 3, "Zubr shares a model with another unit"
    return ids


def _bones():
    for number, (ring, axis, tip) in enumerate(MOUNTS, 1):
        yaw = 2 + 5 * (number - 1)
        yield f"tourelle_{number:02}", 0, ring
        yield f"axe_canon_{number:02}", yaw, axis
        yield f"axe_canon_{number:02}_geometry", yaw + 1, axis
        yield f"fx_tourelle{number}_tir_01", yaw + 1, tip
        yield f"tourelle_{number:02}_geometry", yaw, ring


def _rig(block):
    _, n, mat, parents, order, names = struct.unpack_from("<6I", block)
    assert n in (2, 12, 13) and struct.unpack_from("<2H", block, 36) == (7, 5)
    assert block[names:names+12] == b"chassisframe"
    assert struct.unpack_from("<ii", block, parents) == (-1, 0)
    assert struct.unpack_from("<2I", block, order) == (0, 1)
    transforms = np.frombuffer(block, "<f4", 36*n, mat).reshape(3, n, 3, 4)
    assert np.allclose(transforms[:, :2], np.eye(3, 4), atol=1.e-6)
    extra = list(_bones())
    labels = [b"chassis", b"frame"] + [label.encode() for label, _, _ in extra]
    coords = np.asarray([(0., 0., 0.)] * 2 + [pos for _, _, pos in extra])
    tree = [-1, 0] + [parent for _, parent, _ in extra]
    num = len(labels)
    m = (36 + 2 * num + 3) & ~3
    p = m + 144 * num
    o = p + 4 * num
    s = o + 4 * num
    data = bytearray(struct.pack("<9I", 1, num, m, p, o, s, 144*num, 4*num, 4*num))
    data.extend(struct.pack(f"<{num}H", *map(len, labels)))
    data.extend(bytes(m - len(data)))
    # Inverse bind, parent-relative pose, absolute bind. Preserve the existing
    # basis (including the exporter's tiny numerical rotation) on both roots.
    pose = np.zeros((num, 4, 4))
    pose[:, 3, 3] = 1
    pose[:, :3, :] = transforms[2, 0]
    pose[:, :3, 3] = coords
    local = np.linalg.inv(pose[tree]) @ pose
    for j, values in enumerate((np.linalg.inv(pose), local, pose)):
        values[:2, :3, :] = transforms[j, :2]
        data.extend(values[:, :3, :].astype("<f4").tobytes())
    data.extend(struct.pack(f"<{2*num}i", *tree, *range(num)))
    data.extend(b"".join(labels))
    data.extend(bytes(-len(data) % 4))
    if n == 13:
        # The later amphibious stage adds one unweighted bow locator. Keep
        # checking both original mounts and all 12 old bones byte for byte.
        from weapon_targets.amphibious_fx import point
        from weapon_targets.apron import append_roots
        x, y, z = transforms[2, 12, :, 3]
        assert x > 0 and y == 0 and z > 0
        data = append_roots(bytes(data), {b"fx_eau": point(x, 0, z)})
    return bytes(data)


def skeletons(spk, verify=False):
    """Update only the three private Zubr skeletons, one archive at a time."""
    ids = _indices(spk, 38)
    table, size, count, base, total = struct.unpack_from("<5I", spk, 176)
    assert size == 8 * count and 0 <= len(spk) - base - total < 4
    out = bytearray(spk[:base])
    for i in range(count):
        offset, length = struct.unpack_from("<II", spk, table + i * 8)
        block = spk[base + offset:base + offset + length]
        if i in ids:
            updated = _rig(block)
            if verify or struct.unpack_from("<I", block, 4)[0] >= 12:
                assert updated == block
            block = updated
        struct.pack_into("<II", out, table + i * 8, len(out) - base, len(block))
        out.extend(block)
    struct.pack_into("<I", out, 192, len(out) - base)
    out.extend(bytes(-len(out) % 4))
    for pos in (12, 36, 40, 148, 168):
        assert struct.unpack_from("<I", spk, pos)[0] == len(spk)
        struct.pack_into("<I", out, pos, len(out))
    if verify:
        assert spk == out
        return spk
    result = bytes(out)
    return skeletons(result, True)


def _table(data, offset, fmt):
    start, size, count = struct.unpack_from("<3I", data, offset)
    assert struct.calcsize(fmt) * count == size
    return list(struct.iter_unpack(fmt, data[start:start+size]))


def _buffer(data, offset, index):
    table = struct.unpack_from("<I", data, offset)[0]
    start, size, count, flag = struct.unpack_from("<4I", data, table + index*16)
    base, length = struct.unpack_from("<II", data, offset + 12)
    assert start + size <= length and flag == 0xC0000001
    return data[base+start:base+start+size], count


def _faces(spk, index):
    blob, count = _buffer(spk, 136, index)
    raw = zlib.decompress(blob[4:])
    assert len(raw) == count*2 == struct.unpack_from("<I", blob)[0]
    return np.frombuffer(raw, "<u2").cumsum().astype("<u2").reshape(-1, 3)


def _encode(faces):
    raw = np.diff(faces.ravel(), prepend=np.uint16(0)).astype("<u2").tobytes()
    return struct.pack("<I", len(raw)) + zlib.compress(raw, 9)


def _boxes():
    for bone, box in zip(BONES, BOXES, strict=True):
        center = MOUNTS[(bone-2)//5][int(bone in (4, 9))]
        yield (*[q - center[j % 3] for j, q in enumerate(box)], bone)


def _materials(spk, models, verify):
    """Clone only the rigid skin palette. Each LOD retains its own texture."""
    original_path = sys.path[:]
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "maps"))
    try:
        from scenario_io import Ndf
        from formats import replace_sections
    finally:
        sys.path[:] = original_path
    start, size, count = struct.unpack_from("<III", spk, 76)
    original = spk[start:start+size]
    nd = Ndf(original)
    ids = nd.read(0)[0]["Value"]
    assert len(ids) == count
    objs = list(nd.objects)
    extra = {}
    top = bytearray(objs[0])
    assert struct.unpack_from("<4I", top) == (0, 0, 17, count)
    textures = set()
    for model, parts in models.items():
        primary = ids[parts[0][1]]["ref"]
        row, spans = nd.read(primary)
        assert row["SkinningRemapping"] == [0] and "ZUBR" in row["MaterialName"].upper()
        texture = row["Textures"][0][1][0]
        textures.add(texture)
        second = nd.read(ids[parts[1][1]]["ref"])[0]
        assert second["SkinningRemapping"] == [1] and second["Textures"] == row["Textures"]
        offset, stop = spans["SkinningRemapping"]
        assert nd.data[offset:stop] == struct.pack("<4I", 17, 1, 2, 0)
        extra[model] = []
        for j, bone in enumerate(BONES):
            if verify:
                actual = nd.read(ids[parts[2+j][1]]["ref"])[0]
                assert actual == dict(row, SkinningRemapping=[bone])
            else:
                clone = bytearray(objs[primary])
                struct.pack_into("<I", clone, stop - nd.object_offsets[primary] - 4, bone)
                extra[model].append(count + len(objs) - len(nd.objects))
                top.extend(struct.pack("<4I", 9, 0xbbbbbbbb, len(objs), nd.classes.index("TMeshMaterial")))
                objs.append(clone)
    assert len(textures) == 3
    if verify:
        return
    total = len(objs) - len(nd.objects)
    struct.pack_into("<I", top, 12, count + total)
    objs[0] = top
    ob, length = nd.sections["OBJE"]
    assert b"".join(obj + b"\xab" * 4 for obj in nd.objects) == original[ob:ob+length]
    raw = b"".join(obj + b"\xab" * 4 for obj in objs)
    assert struct.unpack_from("<2I", nd.data, nd.sections["CHNK"][0]) == (0, len(nd.objects))
    return replace_sections(original, nd.sections, {
        "OBJE": raw, "CHNK": struct.pack("<2I", 0, len(objs))}), count + total, extra


def _verify_lod(spk, parts, boxes, split):
    assert len(parts) == len(boxes) == (6 if split else 2)
    assert [r[-1] for r in boxes] == [0, 1] + (list(BONES) if split else [])
    if split:
        assert np.allclose(boxes[2:], list(_boxes()), rtol=0, atol=.001)
    main, frame = parts[:2]
    for j, row in enumerate(parts[:2]):
        vertices, size = _buffer(spk, 156, row[3])
        assert sha256(vertices).hexdigest() == VB_HASH[j], "Zubr vertex buffer changed"
        actual = _faces(spk, row[2])
        if split and j == 0:
            restored = np.empty((2755, 3), dtype="<u2")
            keep = np.ones(2755, dtype=bool)
            for ids, child in zip(FACE_IDS, parts[2:], strict=True):
                assert child[3:] == main[3:]
                assert keep[list(ids)].all()
                keep[list(ids)] = False
                restored[list(ids)] = _faces(spk, child[2])
            assert len(actual) == 2559
            restored[keep] = actual
            actual = restored
        assert actual.max() + 1 == size and len(actual) == 2755
        assert sha256(actual.tobytes()).hexdigest() == IB_HASH[j], "Changed Zubr faces"
    assert main[3] != frame[3]


def meshes(spk, verify=False):
    """Split Zubr's first draw by index only. Keep all shared VBUFs verbatim."""
    ids = _indices(spk, 36)
    models = _table(spk, 112, "<2H")
    draws = _table(spk, 124, "<6H")
    boxes = _table(spk, 196, "<6fI")
    spans = _table(spk, 208, "<3I")
    indexes = _table(spk, 136, "<4I")
    targets = {i: draws[start:start+n] for i, (start, n) in enumerate(models) if i in ids}
    bounds = {i: boxes[start:start+n] for start, n, i in spans if i in ids}
    assert ids == targets.keys() == bounds.keys()
    first = next(iter(targets.values()))
    split = len(first) == 6
    original_ib, vb = first[0][2:4]
    used = {r[2] for r in first}
    for i, rows in targets.items():
        assert all(r[0] == i for r in rows)
        assert [r[2:] for r in rows] == [r[2:] for r in first]
        _verify_lod(spk, rows, bounds[i], split)
    assert not any(row[2] in used and row[0] not in ids for row in draws)
    if verify or split:
        assert split
        _materials(spk, targets, True)
        return spk

    materials, total, added = _materials(spk, targets, False)
    faces = _faces(spk, original_ib)
    keep = np.ones(len(faces), dtype=bool)
    keep[np.concatenate(FACE_IDS)] = False
    slices = [faces[keep], *(faces[list(group)] for group in FACE_IDS)]
    assert [len(x) for x in slices] == [2559, 14, 84, 14, 84]
    index_base, index_size = struct.unpack_from("<II", spk, 148)
    vertex_base, vertex_size = struct.unpack_from("<II", spk, 168)
    assert index_base + index_size == vertex_base and vertex_base + vertex_size == len(spk)
    idx = bytearray()
    more = list(range(len(indexes), len(indexes) + 4))
    changed = dict(zip([original_ib, *more], slices, strict=True))
    for i, (pos, length, count, flags) in enumerate(indexes + [(0, 0, 0, 0xC0000001)] * 4):
        if i in changed:
            raw = _encode(changed[i])
            count = changed[i].size
        else:
            raw = spk[index_base+pos:index_base+pos+length]
        record = (len(idx), len(raw), count, flags)
        if i in more:
            indexes.append(record)
        else:
            indexes[i] = record
        idx.extend(raw)
    idx.extend(bytes(-len(idx) % 4))

    new_draws = bytearray()
    for i, (start, n) in enumerate(models):
        assert start == len(new_draws)//12 - 4 * sum(t < i for t in ids)
        rows = draws[start:start+n]
        if i in ids:
            rows += [(i, material, ib, vb, *first[0][4:])
                     for ib, material in zip(more, added[i], strict=True)]
        models[i] = len(new_draws)//12, len(rows)
        for row in rows:
            new_draws.extend(struct.pack("<6H", *row))
    new_boxes = bytearray()
    box_base = struct.unpack_from("<I", spk, 196)[0]
    for j, (start, n, model) in enumerate(spans):
        assert start == len(new_boxes)//28 - 4 * sum(t < model for t in ids)
        spans[j] = len(new_boxes)//28, n + (4 if model in ids else 0), model
        new_boxes.extend(spk[box_base + 28*start:box_base + 28*(start+n)])
        if model in ids:
            for box in _boxes():
                new_boxes.extend(struct.pack("<6fI", *box))

    changes = {
        76: (materials, total),
        112: (b"".join(struct.pack("<2H", *r) for r in models), len(models)),
        124: (new_draws, len(draws)+12),
        196: (new_boxes, len(boxes)+12),
        208: (b"".join(struct.pack("<3I", *r) for r in spans), len(spans)),
        136: (b"".join(struct.pack("<4I", *r) for r in indexes), len(indexes)),
    }
    cursor = struct.unpack_from("<I", spk, 76)[0]
    out = bytearray(spk[:cursor])
    for section in (76, 88, 100, 112, 124, 196, 208, 136, 156, 176, 188):
        pos, length = struct.unpack_from("<II", spk, section)
        assert pos == cursor
        cursor += length
        body, count = changes.get(section, (spk[pos:cursor], None))
        struct.pack_into("<II", out, section, len(out), len(body))
        if count is not None:
            struct.pack_into("<I", out, section+8, count)
        out.extend(body)
    assert 0 <= index_base - cursor < 4
    out.extend(bytes(-len(out) % 4))
    size = len(out) + len(idx) + vertex_size
    struct.pack_into("<I", out, 12, size)
    struct.pack_into("<III", out, 36, len(out), len(out), size - len(out))
    struct.pack_into("<II", out, 148, len(out), len(idx))
    struct.pack_into("<I", out, 168, len(out) + len(idx))
    result = b"".join((out, idx, memoryview(spk)[vertex_base:]))
    return meshes(result, True)
