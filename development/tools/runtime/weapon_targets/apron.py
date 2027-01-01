"""Parking registry from the final descriptors, including retail air forces."""

import math
import struct

from weapon_targets.aps import APSEditor
from weapon_targets.c625 import appearance, mesh
from fpv.build_data import Edat

FILE = "GameData:/Assets/3D/Units/ZZ_XJU9_APRON_CHI/ZZ_XJU9_APRON_CHI.Ase2NdfBin"


def directory(spk, pos, end, prefix=b""):
    while pos < end:
        skip, length = struct.unpack_from("<II", spk, pos)
        stop = pos + length if length else end
        assert pos < stop <= end
        if skip:
            yield from directory(
                spk,
                pos + skip,
                stop,
                prefix + spk[pos + 8 : pos + skip].split(b"\0")[0],
            )
        else:
            path = (prefix + spk[pos + 40 : stop].split(b"\0")[0]).decode("latin1")
            yield "gamedata:/" + path.replace("\\", "/").lower(), pos
        pos = stop


def gear_file(d, t):
    child = d.read(d.read(t)["SubDepictions"][0]["ref"])
    assert child["IdName"] == "Landing Gear"
    return d.read(mesh(d, d.read(child["Depiction"]["ref"]))["ref"])["FileName"].lower()


def stands(d):
    pairs = {t: gear_file(d, t) for t in {t for _, t in planes(d)}}
    # Late campaign cards have independent gear. Leave earlier socket names stable.
    from weapon_targets.landing import mesh_path
    sockets = {mesh_path("LG"+k).lower(): "Runway_"+k for k in ("F47", "B21")}
    sockets.update({gear: f"Runway_{i:03}" for i, gear in enumerate(sorted(set(pairs.values()) - sockets.keys()))})
    return {t: sockets[gear] for t, gear in pairs.items()}


def skeleton_index(spk):
    """Return path-to-rig indices and the original per-rig block reader."""
    table, size, count, base, total = struct.unpack_from("<5I", spk, 176)
    assert size == 8 * count and 0 <= len(spk) - base - total < 4
    start, length, items = struct.unpack_from("<III", spk, 52)
    files = dict(directory(spk, start, start + length))
    assert len(files) == items

    indices = {k: struct.unpack_from("<H", spk, p + 38)[0] for k, p in files.items()}

    def block(i):
        off, l = struct.unpack_from("<II", spk, table + 8 * i)
        assert i < count and off + l <= total
        return spk[base + off : base + off + l]

    return indices, block


def matrices(b):
    _, n, m, p, o, s = struct.unpack_from("<6I", b)
    sizes = struct.unpack_from(f"<{n}H", b, 36)
    labels = [b[s + sum(sizes[:i]) : s + sum(sizes[: i + 1])] for i in range(n)]
    order = struct.unpack_from(f"<{n}I", b, o)
    assert sorted(order) == list(range(n))
    return {
        label: struct.unpack_from("<12f", b, m + 48 * (2 * n + i))
        for label, i in zip(labels, order)
    }


def append_roots(b, add, verify=False):
    version, n, m, p, o, s, ms, ps, os = struct.unpack_from("<9I", b)
    assert version == 1 and (ms, ps, os) == (144 * n, 4 * n, 4 * n)
    names = sorted(add)
    old = matrices(b)
    if verify:
        for name in names:
            assert math.dist(old[name], add[name][2]) < 0.001
        return b
    assert not old.keys() & add.keys()
    sizes = struct.unpack_from(f"<{n}H", b, 36)
    k = len(names)
    N = n + k
    M = (36 + 2 * N + 3) & ~3
    P = M + 144 * N
    O = P + 4 * N
    S = O + 4 * N
    data = bytearray(struct.pack("<9I", 1, N, M, P, O, S, 144 * N, 4 * N, 4 * N))
    data.extend(struct.pack(f"<{N}H", *sizes, *map(len, names)))
    data.extend(bytes(M - len(data)))
    for j in range(3):
        data.extend(b[m + 48 * n * j : m + 48 * n * (j + 1)])
        for name in names:
            data.extend(struct.pack("<12f", *add[name][j]))
    data.extend(b[p:o] + struct.pack("<i", -1) * k)
    data.extend(b[o:s] + struct.pack(f"<{k}I", *range(n, N)))
    data.extend(b[s : s + sum(sizes)] + b"".join(names))
    data.extend(bytes((-len(data)) % 4))
    assert matrices(bytes(data)).items() >= old.items()
    return data


def append_locators(spk, edits, verify=False):
    """Append unweighted roots without renumbering existing animation or mesh bones."""
    table, size, count, base, total = struct.unpack_from("<5I", spk, 176)
    _, block = skeleton_index(spk)
    assert set(edits) <= set(range(count))

    out = bytearray(spk[:base])
    for i in range(count):
        b = block(i)
        if i in edits:
            b = append_roots(b, edits[i], verify)
        struct.pack_into("<2I", out, table + i * 8, len(out) - base, len(b))
        out.extend(b)
    struct.pack_into("<I", out, 192, len(out) - base)
    out.extend(bytes((-len(out)) % 4))
    for pos in (12, 36, 40, 148, 168):
        assert struct.unpack_from("<I", spk, pos)[0] == len(spk)
        struct.pack_into("<I", out, pos, len(out))
    if verify:
        assert out == spk
    return bytes(out)


def skeletons(spk, d, verify=False):
    """Fit the runway to the wheel contact line. Only add unweighted root locators."""
    from collections import defaultdict

    files, block = skeleton_index(spk)
    edits = defaultdict(dict)
    for t, socket in stands(d).items():
        gear = gear_file(d, t)
        if gear not in files:
            continue
        g = matrices(block(files[gear]))
        x, _, z = g[b"train_arriere"][3::4]
        u, _, w = g[b"train_avant"][3::4]
        slope = (w - z) / (u - x)
        c = 1 / math.hypot(1, slope)
        s = c * slope
        # The local asphalt surface is 2.6 m below the exported Chassis.
        # Leave a small depth bias over the flat terrain.
        h = c * z - s * x + 2.6 * 217.3985 + 8
        mat = (c, 0, -s, -s * h, 0, 1, 0, 0, s, 0, c, c * h)
        inv = (c, 0, s, 0, 0, 1, 0, 0, -s, 0, c, -h)
        for alt in d.read(t)["DepictionAlternatives"]:
            resource = d.read(alt["ref"]).get("MeshDescriptor")
            if not resource:
                continue
            path = d.read(resource["ref"])["FileName"].lower()
            if path not in files:
                assert len(files) < 6000
                continue
            edits[files[path]][socket.lower().encode()] = (inv, mat, mat)
    assert edits

    return append_locators(spk, edits, verify)


def bounds(stage):
    spk = Edat(stage / "c625/130278/131544/ZZ_1.dat").get(
        r"pc\mesh\pack\gfxdescriptor\mesh_all.spk"
    )
    return mesh_bounds(spk)


def mesh_bounds(spk):
    assert spk[:8] == b"MESHPCPC"

    start, size, count = struct.unpack_from("<III", spk, 52)
    b = {
        k: struct.unpack_from("<6f", spk, p + 8)
        for k, p in directory(spk, start, start + size)
    }
    assert len(b) == count
    return b


def planes(db):
    for i in range(len(db.o)):
        if db.cls(i) != "TUniteAuSolDescriptor":
            continue
        unit = db.read(i)
        modules = dict(unit["Modules"])
        if unit.get("UnitMovingType") == 6 and "AttacheAeroport" in modules:
            yield i, appearance(db, modules["ApparenceModel"])


def install(packed):
    e = APSEditor(packed)
    d = e.db

    def own(i, key, **edits):
        return e.ref(e.patch(e.clone(i, "showroom/apron/" + key), **edits))

    resource = own(126581, "mesh", FileName=FILE)
    present = own(126580, "visible", MeshDescriptor=resource)
    selector = own(126579, "condition", DepictionAlternatives=[present, e.ref(100742)])
    children = {}
    for t, socket in sorted(stands(d).items()):
        if socket not in children:
            children[socket] = own(59727, socket, Depiction=selector, Anchor=socket)
        child = children[socket]
        parts = d.read(t)["SubDepictions"]
        assert d.read(parts[0]["ref"])["IdName"] == "Landing Gear"
        e.patch(t, SubDepictions=parts + [child])
    return e.finish()


def registry(d, stage):
    boxes = bounds(stage)
    rows = {}
    for uid, t in planes(d):
        path = d.read(mesh(d, d.read(t))["ref"])["FileName"].lower()
        box = boxes[path]
        span = round(max(box[3] - box[0], box[4] - box[1]))
        # Small UAVs still share the runway. Validate them against their
        # own wingspan so a broken scale elsewhere cannot go unnoticed.
        compact = {"busb3": 150, "busb6": 341, "bucard": 457}
        expected = next((value for key, value in compact.items()
                         if f"/zz_xju9_{key}_chi/" in path), None)
        if expected is not None:
            assert abs(span - expected) <= 2, (uid, path, span)
        else:
            assert 500 < span < 30000, (uid, path, span)
        assert all(box[i] < box[i + 3] for i in range(3))
        # Only used if the background gets included in the runtime bounds.
        # The aircraft may be off centre, so preserve both endpoints.
        rows[uid] = (span, *map(math.floor, box[:3]), *map(math.ceil, box[3:]))
    return rows


def ships(d, stage):
    # Use the complete packed hull, not one of the engine's individual
    # tracking boxes. Keep retail ships and small boats on native tracking.
    boxes = bounds(stage)
    rows = {}
    for uid in range(len(d.o)):
        if d.cls(uid) != "TUniteAuSolDescriptor":
            continue
        u = d.read(uid)
        if u.get("UnitMovingType") != 9:
            continue
        t = appearance(d, dict(u["Modules"])["ApparenceModel"])
        path = d.read(mesh(d, d.read(t))["ref"])["FileName"].lower()
        if "/zz_xju9_" not in path:
            continue
        box = boxes[path]
        length = math.ceil(box[3] - box[0])
        if length < 16000:
            continue
        assert all(box[i] < box[i+3] for i in range(3)) and box[5] > 0, (uid, path, box)
        rows[uid] = (length, *map(math.floor, box[:3]), *map(math.ceil, box[3:]))
    return rows


def header(d, stage):
    return display_header(d, registry(d, stage), "apronUnits")


def ship_header(d, stage):
    return display_header(d, ships(d, stage), "shipUnits")


def display_header(d, records, variable):
    rows = []
    for uid, (span, *box) in records.items():
        guid = ",".join(map(str, bytes.fromhex(d.read(uid)["DescriptorId"])))
        coords = ",".join(map(str, box))
        rows.append("{{{" + guid + "}}," + str(span) + ",{" + coords + "}}")
    return (
        f"constexpr std::array<DisplayUnit,{len(rows)}> {variable}"
        + "{{\n" + ",\n".join(rows) + "\n}};\n"
    )


def verify(before, packed, stage):
    from weapon_targets.wz8 import check_airframe_buffer

    old = APSEditor(before).db
    d = APSEditor(packed).db
    templates = {t for _, t in planes(old)}
    assert {i for i, v in enumerate(old.o) if d.o[i] != v} == templates
    anchors = stands(d)
    assets = Edat(stage / "c625/130278/131544/ZZ_1.dat")
    for path in assets.entries:
        if path.endswith(("skeleton_all.spk", "skeleton_us.spk")):
            skeletons(assets.get(path), d, True)
    for t in templates:
        parts = d.read(t)["SubDepictions"]
        assert d.read(t) == dict(
            old.read(t), SubDepictions=old.read(t)["SubDepictions"] + [parts[-1]]
        )
        child = d.read(parts[-1]["ref"])
        assert child["Anchor"] == anchors[t]
        layer = d.read(child["Depiction"]["ref"])
        assert d.read(layer["Selector"]["ref"])["PhysicalProperty"] == "InShowRoom"
        show, hide = [d.read(a["ref"]) for a in layer["DepictionAlternatives"]]
        assert hide == dict(SelectorId="none") and show["SelectorId"] == "high"
        assert d.read(show["MeshDescriptor"]["ref"])["FileName"] == FILE
    check_airframe_buffer(
        Edat(stage / "c625/130278/131544/ZZ_1.dat").get(
            r"pc\mesh\pack\gfxdescriptor\mesh_all.spk"
        ),
        b"apron",
    )
    return templates, {
        bytes.fromhex(d.read(i)["DescriptorId"]): bounds_row
        for i, bounds_row in registry(d, stage).items()
    }
