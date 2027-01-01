"""Ship movement footprints, independent of the projectile contact registry.

The recipe stores packed length, packed beam and measured waterline beam in
scene units. Normal builds need only the packed assets. Recheck the local
triangle exports with python -B -m weapon_targets.ship_movement when refitting.
"""
import json
from pathlib import Path
import re
import struct

from awacs.build_data import body
from weapon_targets import apron

ROOT = Path(__file__).resolve().parents[4]
CONFIG = ROOT / "development/mod/ship_movement.json"
HEADER = "ship_movement_data.h"
NATIVE = {"JARI", "BUTUO", "BUKUANG", "ZUBR"}
AIR_OPTIONS = {"ORCAVT", "Z10H"}


def measure(key, packed):
    """Intersect exported triangles at Z=20, just above the water surface."""
    import numpy as np

    locations = [ROOT / "development/build" / folder / key / "export.npz"
                 for folder in ("china-next", "landing26", "ustw", "chi47")]
    source, = [p for p in locations if p.is_file()]
    scale = 337.2578125 * 130 / 210
    with np.load(source, allow_pickle=False) as archive:
        tri = archive["v"].astype(float).reshape(-1, 3, 3) * [scale, -scale, scale]
    a = tri.reshape(-1, 3)
    b = np.roll(tri, -1, axis=1).reshape(-1, 3)
    assert np.max(np.abs(np.r_[a.min(axis=0), a.max(axis=0)] - packed)) < .12, key
    cut = (a[:, 2] > 20) != (b[:, 2] > 20)
    a, b = a[cut], b[cut]
    t = (20 - a[:, 2]) / (b[:, 2] - a[:, 2])
    return round(float(np.ptp(a[:, 1] + t * (b[:, 1] - a[:, 1]))))


def profiles(db, assets, check_triangles=False):
    from fpv.build_data import Edat

    if not __debug__:
        raise RuntimeError("Ship dimensions require archive validation")
    spec = json.loads(CONFIG.read_bytes())
    spk = Edat(assets).get(r"pc\mesh\pack\gfxdescriptor\mesh_all.spk")
    assert spk[:8] == b"MESHPCPC"
    start, size, count = struct.unpack_from("<3I", spk, 52)
    files = dict(apron.directory(spk, start, start + size))
    assert len(files) == count

    def table(offset, fmt):
        pos, length, n = struct.unpack_from("<3I", spk, offset)
        assert length == n * struct.calcsize(fmt)
        return struct.iter_unpack(fmt, spk[pos:pos + length])

    bones = list(table(196, "<6fI"))
    parts = {model: (first, n) for first, n, model in table(208, "<3I")}
    result, checked = {}, set()
    for uid in range(len(db.o)):
        if db.cls(uid) != "TUniteAuSolDescriptor":
            continue
        unit = db.read(uid)
        if unit.get("Factory") != 12 or unit.get("UnitMovingType") not in (8, 9):
            continue
        modules = dict(unit["Modules"])
        art = modules["ApparenceModel"]
        template = db.read(apron.appearance(db, art))
        path = db.read(apron.mesh(db, template)["ref"])["FileName"].lower()
        match = re.search(r"/zz_xju9_(\w+)_chi\.ase2ndfbin$", path)
        if not match:
            continue  # retail hull or an ordinary aircraft option
        key = match[1].upper()
        if key in AIR_OPTIONS:
            assert unit["ClassNameForDebug"].endswith("_Option")
            continue
        assert db.read(body(db, art))["GameplayBBoxBoneName"] == "Chassis"
        # The root Chassis is bone zero in these rigid hulls. Reject a
        # changed mesh or a repaired root box until it has been measured.
        pos = files[path]
        full = struct.unpack_from("<6f", spk, pos + 8)
        length, width = (round(full[i + 3] - full[i]) for i in (0, 1))
        first, n = parts[struct.unpack_from("<H", spk, pos + 36)[0]]
        root, = [v for v in bones[first:first+n] if v[6] == 0]
        short = root[3] - root[0] < length * .95
        assert short == (key in spec), (uid, key, root, full)
        if not short:
            assert key in NATIVE
            continue
        assert unit["UnitMovingType"] == 9
        assert db.read(body(db, modules["MouvementHandler"]))["VehicleSubType"] == 4
        beam = spec[key][2]
        assert spec[key][:2] == [length, width] and 0 < beam <= width < length
        if check_triangles and key not in checked:
            assert measure(key, full) == beam, key
        checked.add(key)
        guid = bytes.fromhex(unit["DescriptorId"])
        assert len(guid) == 16 and guid not in result
        result[guid] = (key, length, beam)
    assert checked == spec.keys() and len(result) == 34
    return result


def header(db, assets, check_triangles=False):
    rows = profiles(db, assets, check_triangles)
    result = ["inline constexpr Footprint hulls[]={"]
    for guid, (key, length, beam) in sorted(rows.items()):
        identity = ",".join(map(str, guid))
        result.append(f"    {{{{{identity}}},{{0,0,0,{length},{beam},0}}}}, // {key}")
    return "\n".join(result + ["};", ""])


if __name__ == "__main__":
    from weapon_targets.balance_overlay import ACTIVE, NDF, MEMBER, Edat
    from weapon_targets.aps import APSEditor
    current = APSEditor(Edat(NDF).get(MEMBER)).db
    ships = profiles(current, ACTIVE / "130278/131544/ZZ_1.dat", True)
    print("PASS packed hulls and waterline beams", len(set(ships.values())), "models,", len(ships), "units")
