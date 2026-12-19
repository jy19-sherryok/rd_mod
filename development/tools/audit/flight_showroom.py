"""Offline inspection of the five revised FBXs and the compiled SPK index data."""

from pathlib import Path
import struct
import sys
import zlib

import numpy as np

tools = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(tools / "runtime"), str(tools / "model_probe")]
from weapon_targets.build_data import Edat, STAGE
from flight_defs import M, PLANES
from flight_sources import out
from armor_depth import view


def wing_loong_axis(skeleton):
    """Check the actual spin line, not the asymmetric three-blade bounds."""
    from weapon_targets.apron import directory

    start, length = struct.unpack_from("<II", skeleton, 52)
    table, _, count, base = struct.unpack_from("<4I", skeleton, 176)
    model = np.load(out / "FWL1-air.npz")
    hub = model["v"][model["prop"]].reshape(-1, 3).mean(0, dtype=float)
    checked = []
    for path, entry in directory(skeleton, start, start + length):
        if "xju9_fwl1_chi" not in path:
            continue
        index, = struct.unpack_from("<H", skeleton, entry + 38)
        assert index < count
        offset, size = struct.unpack_from("<II", skeleton, table + index * 8)
        block = skeleton[base + offset:base + offset + size]
        _, n, matrices, _, order, names = struct.unpack_from("<6I", block)
        found = set()
        for j, size in enumerate(struct.unpack_from(f"<{n}H", block, 36)):
            label = block[names:names + size]
            names += size
            if label not in (b"prop1", b"shaft1"):
                continue
            i, = struct.unpack_from("<I", block, order + 4*j)
            at = matrices + 48*(2*n + i)
            pose = np.frombuffer(block, "<f4", 12, at).reshape(3, 4)
            assert np.allclose(pose[:, 2], [1, 0, 0], atol=.0001)
            assert np.linalg.norm(pose[1:, 3]/(100*M) - hub[1:]) < .0001
            found.add(label)
        assert found == {b"prop1", b"shaft1"}
        checked.append(path)
    assert len(checked) == 3
    print("Wing Loong I spinner concentric at all three detail levels", hub[1:])


def packed(data, key):
    """Follow the same part table as check_airframe_buffer, plus index deltas."""
    def table(offset, index, fmt):
        start, size, count = struct.unpack_from("<III", data, offset)
        stride = struct.calcsize(fmt)
        assert index < count and count * stride == size
        return struct.unpack_from(fmt, data, start + stride * index)

    name = f"zz_xju9_{key.lower()}_chi.ase2ndfbin".encode()
    at = data.index(name)
    bounds = np.array(struct.unpack_from("<6f", data, at - 33)).reshape(2, 3)
    model, = struct.unpack_from("<H", data, at - 5)
    first, count = table(112, model, "<HH")
    address, length = struct.unpack_from("<II", data, 148)
    triangles = 0
    for part in range(first, first + count):
        owner, _, ind, vert, _, _ = table(124, part, "<6H")
        assert owner == model
        off, size, total, _ = table(136, ind, "<4I")
        assert off + size <= length
        block = data[address + off:address + off + size]
        assert struct.unpack_from("<I", block)[0] == 2 * total
        raw = zlib.decompressobj().decompress(block[4:])
        idx = np.frombuffer(raw, "<u2").cumsum().astype("<u2")
        assert len(idx) == total and int(idx.max()) + 1 == table(156, vert, "<4I")[2]
        faces = np.sort(idx.reshape(-1, 3), axis=1)
        assert (np.diff(faces, axis=1) != 0).all()
        assert len(np.unique(faces, axis=0)) == len(faces)
        triangles += len(faces)
    return triangles, (bounds[1] - bounds[0]) / (100 * M)


def inspect(k, v, exported):
    a, b, c = v.transpose(1, 0, 2)
    n = np.cross(b - a, c - a)
    assert np.all(np.linalg.norm(n, axis=1) > 1e-9)
    assert (a * n).sum() > 0
    x, y, z = v.mean(1).T
    if not k.startswith("FH6"):
        lo, hi = (4.3, 7.15) if k == "F20A" else (3.2, 6.2)
        crown = (x > lo) & (x < hi) & (abs(y) < .49) & (z > .58)
        down = np.count_nonzero(n[crown, 2] < 0)
        print("crown", crown.sum(), "down", down)
        if exported:
            assert crown.any() and not down
    size = np.ptp(v, (0, 1)).max()
    samples = []
    angles = [(0, 0), (180, 0), (90, 0), (-90, 0), (0, 90), (0, -90)]
    angles.extend((yaw, pitch) for yaw in (45, 135, 225, 315) for pitch in (-28, 28))
    for yaw, pitch in angles:
        d, d2, f, _ = view(v * M + [1, 0, 3.9], yaw, pitch, 512, 512, 392 / size / M)
        samples.append((d - d2)[f >= 0])
    near = np.concatenate(samples)
    print("triangles", len(v), "near %", *[round(100 * (near < t).mean(), 5) for t in (.004, .00005)])


if __name__ == "__main__":
    path = STAGE / "c625/130278/131544/ZZ_1.dat"
    wing_loong_axis(Edat(path).get(r"pc\mesh\pack\gfxdescriptor\skeleton_all.spk"))
    spk = Edat(path).get(r"pc\mesh\pack\gfxdescriptor\mesh_all.spk")
    for k in ("F20A", "F35A", "F35N", "FH6K", "FH6J"):
        total, dimensions = packed(spk, k)
        print(k, total, dimensions.round(4))
        assert np.allclose(dimensions[:2], PLANES[k][1:], atol=.005)
        inspect(k, np.load(out / (k + "-air.npz"))["v"].astype(float), False)
        final = np.load(out / (k + "-tri.npy"))
        assert np.allclose(np.ptp(final, (0, 1)), dimensions, atol=.005)
        inspect(k, final, True)
