"""Unweighted ship effect origins, measured on the RD0566 hulls."""
import math
import struct

from weapon_targets import amphibious_fx as fx, apron


SCALE = 337.2578125 * 130 / 210
LODS = ("", "_mid", "_low")


def point(x, y, z):
    # Finished model metres -> skeleton bind space, X forward.
    return x * SCALE, -y * SCALE, z * SCALE


def battery(bow, stern=None):
    # These Jianghu-derived managers have four independently firing sectors.
    # Match the forward pair (6,7) and aft pair (5,8) to *visible* mounts.
    return {5: stern or bow, 6: bow, 7: bow, 8: stern or bow}


# Terminal barrel face + 15 cm on the china-next hulls. On 056A the
# negative-Y sectors are 4 and 7. The fourth through seventh stock slots
# are not in turret order. Never infer the side from the ammunition index.
STARBOARD = (9.772, 3.264, 6.522)
PORT = (9.772, -3.264, 6.522)
FIXED = {
    "d055": battery((36.818, -.050, 12.989)),
    "d052d": battery((31.130, .007, 12.577)),
    "d052dl": battery((33.151, .007, 12.572)),
    "d052c": battery((29.801, -.292, 11.119), (-50.554, -.292, 12.093)),
    "f054b": battery((32.197, -.009, 10.570)),
    "f054a": battery((29.363, -.008, 8.768)),
    "c056a": {4: STARBOARD, 5: PORT, 6: PORT, 7: STARBOARD},
    # DDG has one active channel and two modelled mounts. Clear the aft cap.
    "buddg": {3: (-32.46305 - .15, -.03078, 13.13614)},
    # The simplified models below use deck / pedestal clearances, not a
    # claim of movable barrels. Keep one point per installed channel.
    "bucg": {3: (-37, 0, 13.05)},
    "buzum": {1: (-43.5, 6.32, 15.8)},
    "bulegend": {2: (-27.9006, 0, 14.47), 3: (-20, 3.5, 12.15)},
    "bucheng": {2: (-30.2439, 0, 14.16)},
    "butuo": {3: (-19.2, 0, 5.60)},
    "bukuang": {2: (10.8, 0, 4.05)},
    "buyushan": {3: (-30, 0, 18.50)},
    "bupan": {1: (-34.5, 0, 28.15), 2: (-40, 9.5, 27.50)},
    "bulcac": {1: (6.7, -5.45, 7.02), 2: (6.7, 5.45, 7.02)},
}


def socket(hull, number):
    if hull in FIXED or hull == "lcu_1610":
        return f"Fx_RD_CIWS_{number}"
    if hull == "combat_boat_90":
        # Original number 1 is the Hellfire rack. 2 and 5 are the actual
        # Browning and grenade launcher in all three detail levels.
        number = {1: 2, 2: 5}[number]
    return f"Fx_tourelle{number}_tir_01"


def design(path):
    stem = path.rsplit("/", 1)[-1].lower().split(".")[0]
    return stem.removesuffix("_mid").removesuffix("_low").removeprefix("zz_xju9_").removesuffix("_chi")


def additions(archive):
    files, read = apron.skeleton_index(archive.get(fx.SKELETONS))
    boxes = apron.mesh_bounds(archive.get(fx.SKELETONS.replace("skeleton", "mesh")))
    by_name = {p.rsplit("/", 1)[-1]: p for p in files}
    result = {}
    for hull, coords in FIXED.items():
        for suffix in LODS:
            path = by_name[f"zz_xju9_{hull}_chi{suffix}.ase2ndfbin"]
            bounds = boxes[path]
            for number, xyz in coords.items():
                pos = point(*xyz)
                assert all(lo < x < hi for lo, x, hi in zip(bounds[:3], pos, bounds[3:])), path
                key = socket(hull, number).lower().encode()
                result.setdefault(path, {})[key] = fx.point(*pos)
    # Only the modern copies' private actions request these names. Retail
    # LCU has no gun bones. Use two roof points above the stress locators.
    for suffix in LODS:
        path = by_name[f"lcu_1610{suffix}.ase2ndfbin"]
        markers = fx.positions(read(files[path]))
        for i in (1, 2):
            x, y, z = markers[f"fx_stress_{i:02}"]
            assert x < 0 < y and z > 700
            key = socket("lcu_1610", i).lower().encode()
            result.setdefault(path, {})[key] = fx.point(x, y, z + 1.1 * SCALE)
    return result


def hhq10(spk, verify=False):
    """Rebase the empty 056A launcher axis at the aft box, retaining indices."""
    import numpy as np
    files, read = apron.skeleton_index(spk)
    targets = {index for path, index in files.items() if design(path) == "c056a"}
    assert len(targets) == 3
    table, _, _, base = struct.unpack_from("<4I", spk, 176)
    buf = bytearray(spk)
    for index in targets:
        block = read(index)
        _, n, mat, parents = struct.unpack_from("<4I", block)
        keys = list(fx.positions(block))
        first = keys.index("tourelle_08")
        assert keys[first:first+7] == ["tourelle_08", "axe_canon_08", "canon_08",
                                       *(f"fx_tourelle8_tir_{i:02}" for i in range(1, 5))]
        tree = np.frombuffer(block, "<i4", n, parents)
        assert list(tree[first:first+7]) == [0, first] + [first+1] * 5
        assert not any(first <= p < first+7 for p in tree[first+7:])
        offset = base + struct.unpack_from("<I", spk, table + 8*index)[0]
        data = np.frombuffer(buf, "<f4", 36*n, offset+mat).reshape(3, n, 3, 4)
        pose = np.tile(np.eye(4), (n, 1, 1))
        pose[:, :3] = data[2]
        # Original launcher has four dummy FX nodes, only 01 is used.
        # The rest stay together with it. No mesh draw uses these nodes.
        group = slice(first, first+7)
        assert np.allclose(pose[group, :3, :3], np.eye(3), atol=1e-5)
        if not verify:
            assert math.dist(pose[first, :3, 3], (-3159, 636, 1654)) < 2
        pose[first, :3, 3] = point(-20.139, .012, 7.802)
        pose[first+1:first+3, :3, 3] = point(-20.090, .039, 9.492)
        pose[first+3:first+7, :3, 3] = point(-18.562, .039, 9.492)
        for array, expected in zip(data, (np.linalg.inv(pose[group]),
                                          np.linalg.inv(pose[tree[group]]) @ pose[group], pose[group])):
            array[group] = expected[:, :3]
    if verify:
        assert buf == spk
    return bytes(buf)
