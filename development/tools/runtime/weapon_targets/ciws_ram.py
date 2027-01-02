"""Private launch axes for Independence and both San Antonio unit cards."""
import hashlib
import struct

import numpy as np

from weapon_targets import apron, ciws_ports
from weapon_targets.c625 import appearance, mesh


HULLS = {151871: "BULCS", 156029: "BUSAN", 170656: "BUSAN"}
PERRY = 30638
# Model metres, +X forward. Reflect Y once on entry into the skeleton.
# Each entry is (mount centre, muzzle or launch opening).
STATIONS = {
    "BULCS": {
        1: ((27.9722, .0074, 10.98), (31.5123 + .15, .0124, 12.9621)),
        2: ((-33.3257, -.0262, 10.86), (-29.7856 + .15, -.0212, 12.9909)),
        3: ((-50.122, -.0325, 11.17), (-46.23, -.0323, 13.513)),
    },
    "BUSAN": {
        1: ((70.5, -.6, 20.), (70.5, -.6, 21.9)),
        3: ((-33.23, -11.34, 21.74), (-33.23, -11.34, 24.8)),
    },
}
# All six unmodified rigs in all four banks have this same two-bone prefix.
ORIGINAL = "a7e72e8229869ec72125b73abe673e64812d3d838e7eb21331116c8c2a0092d1"


def _high(db, uid):
    modules = dict(db.read(uid)["Modules"])
    template = db.read(appearance(db, modules["ApparenceModel"]))
    high = mesh(db, template)
    name = f"ZZ_XJU9_{HULLS[uid]}_CHI"
    assert db.read(high["ref"])["FileName"].endswith(f"/{name}/{name}.Ase2NdfBin")
    return high


def apply(e):
    for uid in HULLS:
        modules = dict(e.changes.get(uid, {}).get("Modules", e.db.read(uid)["Modules"]))
        assert modules["TurretSkeleton"] == e.ref(PERRY) and "MissileCarriage" not in modules
        private = e.clone(PERRY, f"ciws/{uid}/skeleton")
        e.patch(private, MeshDescriptor=_high(e.db, uid))
        modules["TurretSkeleton"] = e.ref(private)
        e.patch(uid, Modules=list(modules.items()))


def verify(db):
    assigned = set()
    for uid in HULLS:
        modules = dict(db.read(uid)["Modules"])
        assert "MissileCarriage" not in modules
        sid = modules["TurretSkeleton"]["ref"]
        assert sid != PERRY and sid not in assigned
        assigned.add(sid)
        assert db.cls(sid) == "TTurretSkeletonModuleDescriptor"
        assert db.read(sid) == dict(db.read(PERRY), MeshDescriptor=_high(db, uid))


def _index(files):
    wanted = {f"zz_xju9_{name.lower()}_chi{lod}.ase2ndfbin": name
              for name in STATIONS for lod in ("", "_mid", "_low")}
    targets = {}
    for path, index in files.items():
        filename = path.rsplit("/", 1)[-1]
        if filename in wanted:
            assert index not in targets
            targets[index] = wanted.pop(filename)
    assert not wanted and sum(i in targets for i in files.values()) == len(targets)
    return targets


def _pack(labels, parents, matrices):
    n = len(labels)
    mat = (36 + 2*n + 3) & ~3
    p = mat + 144*n
    o = p + 4*n
    s = o + 4*n
    data = bytearray(struct.pack("<9I", 1, n, mat, p, o, s, 144*n, 4*n, 4*n))
    data.extend(struct.pack(f"<{n}H", *map(len, labels)))
    data.extend(bytes(mat - len(data)))
    data.extend(matrices.astype("<f4").tobytes())
    data.extend(struct.pack(f"<{2*n}i", *parents, *range(n)))
    data.extend(b"".join(labels))
    return bytes(data)


def _rig(raw, design):
    # All existing mesh weights refer to slots 0 and 1. Preserve these two
    # nodes and their inverse, local and world matrices byte for byte.
    version, n, mat, p, o, s = struct.unpack_from("<6I", raw)
    assert version == 1 and n in (2, 2 + 4*len(STATIONS[design]))
    sizes = struct.unpack_from(f"<{n}H", raw, 36)
    assert sizes[:2] == (7, 12) and raw[s:s+19] == b"chassischassispart1"
    assert struct.unpack_from("<2i", raw, p) == (-1, 0)
    assert struct.unpack_from(f"<{n}I", raw, o) == tuple(range(n))
    native = np.frombuffer(raw, "<f4", 36*n, mat).reshape(3, n, 3, 4)[:, :2]
    labels = [b"chassis", b"chassispart1"]
    parents = [-1, 0]
    assert hashlib.sha256(_pack(labels, parents, native)).hexdigest() == ORIGINAL
    assert np.allclose(native, np.eye(3, 4), atol=1.e-6)
    points = [(0., 0., 0.)] * 2
    for tag, (pivot, muzzle) in STATIONS[design].items():
        yaw = len(labels)
        labels.extend(name.encode("ascii") for name in (
            f"tourelle_{tag:02}", f"axe_canon_{tag:02}", f"canon_{tag:02}", f"fx_tourelle{tag}_tir_01"))
        parents.extend([0, yaw, yaw+1, yaw+2])
        # Pitch about the tube height, not the foot of the mount. In
        # particular the vertical offset must not bury a San Antonio muzzle
        # when its elevation increases.
        axis = (*pivot[:2], muzzle[2])
        points.extend([pivot, axis, axis, muzzle])
    world = np.tile(np.eye(4), (len(labels), 1, 1))
    world[:, :3, :] = native[2, 0]
    world[:, :3, 3] = [ciws_ports.point(*p) for p in points]
    inverse = np.linalg.inv(world)
    relative = inverse[parents] @ world
    matrices = np.asarray([inverse, relative, world])[:, :, :3, :]
    matrices[:, :2] = native
    encoded = _pack(labels, parents, matrices)
    if n > 2:
        assert encoded == raw
    else:
        assert hashlib.sha256(raw).hexdigest() == ORIGINAL
    return encoded


def verify_bank(spk):
    files, block = apron.skeleton_index(spk)
    for i, design in _index(files).items():
        raw = block(i)
        assert _rig(raw, design) == raw


def update_bank(spk):
    files, block = apron.skeleton_index(spk)
    targets = _index(files)
    table, _, count, base, _ = struct.unpack_from("<5I", spk, 176)
    result = bytearray(spk[:base])
    for i in range(count):
        raw = block(i)
        if i in targets:
            raw = _rig(raw, targets[i])
        struct.pack_into("<II", result, table + i*8, len(result) - base, len(raw))
        result.extend(raw)
    struct.pack_into("<I", result, 192, len(result) - base)
    result.extend(bytes(-len(result) % 4))
    for pos in (12, 36, 40, 148, 168):
        assert struct.unpack_from("<I", spk, pos)[0] == len(spk)
        struct.pack_into("<I", result, pos, len(result))
    out = bytes(result)
    after, read = apron.skeleton_index(out)
    assert files == after and all(read(i) == block(i) for i in range(count) if i not in targets)
    verify_bank(out)
    return out
