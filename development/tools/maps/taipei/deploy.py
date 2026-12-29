"""Stage the skirmish and campaign in the same Red Dragon append tier."""

import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from bake import IMPORT, OUT
from edat_create import create
from ndf_source import Builder
from scenario_io import Edat, Ndf, Scenario, read_areas, align_scenario, verify_scenario
from formats import unpack_ndf, pack_ndf, dictionary, extend_dictionary
from shoreline_deploy import GAME, sha, GFX
from shoreline_verify import refs
from core_scenario import WEST, EAST, xy

MOD = "unfinished_business"
DIST = IMPORT.parents[1] / "mods/taipei_core/.dist"
BUNDLE = OUT / "combined"
CAMPAIGN = OUT.parents[1] / "campaign/build/unfinished-business"
UB = CAMPAIGN / MOD / "131547"
MENU = r"pc\ndf\patchable\misc\globals.ndfbin"
LABEL = "#3vs3 Taipei Core"
SLOT = "TModernWarfareMultiMapInfo"
REVISION = "131547"
RAW = "taipei_core"


def check_order(mods):
    active = (mods / "load_order.txt").read_text(encoding="utf-8-sig").splitlines()
    if RAW in active and MOD in active:
        raise RuntimeError(
            "Both Taipei Core and the campaign are active. Close the game and run "
            "deploy.py guard-repack to isolate the Toolkit output."
        )
    if active != ["ztz85iia_model_probe", MOD]:
        raise RuntimeError(f"Unexpected load order: {active!r}")


def isolate_repack(mods, dist, output, raw_name=RAW):
    """Remove only the known Toolkit append, preserving the original prefix bytes."""
    order = mods / "load_order.txt"
    data = order.read_bytes()
    active = data.decode("utf-8-sig").splitlines()
    if active == ["ztz85iia_model_probe", MOD]:
        return None
    if raw_name not in (RAW, "rd_islands", "rd_coasts") or active != [
        "ztz85iia_model_probe",
        MOD,
        raw_name,
    ]:
        raise RuntimeError(f"Unexpected load order, left intact: {active!r}")
    raw = mods / raw_name
    if raw.resolve() != mods.resolve() / raw_name:
        raise RuntimeError("Refusing to move a redirected mod directory")
    manifest = (raw / "mod.json").read_bytes()
    meta = json.loads(manifest)
    if (
        manifest != (dist / "mod.json").read_bytes()
        or meta.get("name") != raw_name
        or meta.get("delivery") != "append"
    ):
        raise RuntimeError("Unexpected standalone map package, left intact")
    folder = output / f"isolated-map-{time.time_ns()}"
    folder.mkdir()
    (folder / order.name).write_bytes(data)
    prefix = b"".join(data.splitlines(keepends=True)[:-1])
    with tempfile.NamedTemporaryFile(dir=mods, delete=False) as staged:
        staged.write(prefix)
    try:
        if order.read_bytes() != data:
            raise RuntimeError("Load order changed during repack")
        os.replace(staged.name, order)
    finally:
        Path(staged.name).unlink(missing_ok=True)
    check_order(mods)
    raw.rename(folder / raw_name)
    return folder


def guard_repack(raw_name=RAW, dist=DIST, output=OUT):
    """One-shot guard for the explicit Toolkit Repack step, never run by tests."""
    if (
        "wargame3.exe"
        in subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq WarGame3.exe"], text=True
        ).lower()
    ):
        raise RuntimeError("Exit Red Dragon before repacking")
    print(f"Waiting for one {raw_name} Repack. Keep this window open.", flush=True)
    deadline = time.monotonic() + 900
    while time.monotonic() < deadline:
        # The Toolkit writes the package and its registration in separate steps.
        if (
            not (GAME / "mods" / raw_name / "mod.json").is_file()
            or not (dist / "mod.json").is_file()
        ):
            time.sleep(0.25)
            continue
        time.sleep(0.5)
        folder = isolate_repack(GAME / "mods", dist, output, raw_name)
        if folder:
            print("Standalone map isolated:", folder)
            return
        time.sleep(0.25)
    raise TimeoutError("No Taipei Core Repack detected within 15 minutes")


def compressed_table(data):
    # Builder emits an uncompressed CNDF. pack_ndf preserves header flags.
    header = bytearray(data)
    struct.pack_into("<I", header, 12, 0x80)
    packed = pack_ndf(header)
    assert unpack_ndf(packed)[0] == header
    return packed


def floor_key(stem):
    return rf"pc\ndf\patchable\map\{stem}\mapconstante.ndfbin"


def bridge_floor(data):
    """Include the deck in ground queries without lifting the seabed to water level."""
    n = Ndf(unpack_ndf(data)[0])
    (multi,) = (
        i for i in range(len(n.objects)) if n.cls(i) == "TMultiLayeredWorldFloor"
    )
    layers, spans = n.read(multi)
    ground, objects, water = (
        layers[k]["ref"] for k in ("LayerGround", "LayerObject", "LayerWater")
    )
    union = "TWorldFloorUnion"
    terrain = ground
    if n.cls(ground) == union:
        terrain = n.read(ground)[0]["WorldFloorForBoundingBox"]["ref"]

    for oid, surface in [(terrain, "terrain"), (objects, "objects"), (water, "water")]:
        if n.cls(oid) != "TWorldFloorStreamedMeshKdTree":
            raise ValueError(f"Unexpected {surface} floor")
        loader = n.read(oid)[0]["LoaderForStreamedMeshKdTree"]["ref"]
        name = n.read(loader)[0]["StreamedMeshKdTreeName"]
        if name.lower() != f"datasmap:/output/occlusioninfo_{surface}only.kdt":
            raise ValueError(f"Unexpected {surface} mesh: {name}")

    kernel = n.read(terrain)[0]["KernelSizeForMatrixTangent"]
    if ground != terrain:
        if n.read(ground)[0] != {
            "KernelSizeForMatrixTangent": kernel,
            "WorldFloorForBoundingBox": {"ref": terrain},
            "WorldFloorForGeometryClipping": {"ref": terrain},
            "WorldFloors": [{"ref": terrain}, {"ref": objects}],
        }:
            raise ValueError("Unexpected ground union")
        return data

    # The camera's existing union also includes water and has a shared proxy.
    # Give LayerGround its own two-input union. Retain all existing object IDs
    # and the full list of top-level roots from the converted map.
    b = Builder(n)
    b.objects = list(n.objects)
    offset, size = n.sections["TOPO"]
    b.topos = [i for (i,) in struct.iter_unpack("<I", n.data[offset : offset + size])]
    floor = b.ref(terrain, n.cls(terrain))
    deck = b.ref(objects, n.cls(objects))
    new = b.add(
        union,
        {
            "KernelSizeForMatrixTangent": (5, kernel),
            "WorldFloorForBoundingBox": floor,
            "WorldFloorForGeometryClipping": floor,
            "WorldFloors": (17, [floor, deck]),
        },
    )
    start, end = (pos - n.object_offsets[multi] for pos in spans["LayerGround"])
    raw = b.objects[multi]
    assert raw[start:end] == b.encode(floor)
    b.objects[multi] = raw[:start] + b.encode(b.ref(new, union)) + raw[end:]
    result = compressed_table(b.emit())
    check = Ndf(unpack_ndf(result)[0])
    assert check.objects == b.objects
    assert check.read(multi)[0] == {**layers, "LayerGround": {"ref": new}}
    return result


def merge_maps(current, converted):
    base = Ndf(unpack_ndf(current)[0])
    source = Ndf(unpack_ndf(converted)[0])
    assert source.properties == base.properties and source.classes == base.classes
    start = next(
        i for i, (a, b) in enumerate(zip(source.objects, base.objects)) if a != b
    )
    assert "CampDyn_UB" in base.strings
    delta = len(base.objects) - start
    b = Builder(base)
    b.objects = list(base.objects)

    def roots(ndf):
        pos, size = ndf.sections["TOPO"]
        return list(struct.unpack_from(f"<{size // 4}I", ndf.data, pos))

    new = [i for i in roots(source) if i >= start]
    assert new and len(source.objects) - start == 10 * len(new)
    assert all(
        source.read(i)[0]["Name"].startswith("scenario_import_")
        and source.read(i)[0]["Name"] not in base.strings
        for i in new
    )
    b.topos = roots(base) + [i + delta for i in new]

    def remap(raw, pos):
        typ = struct.unpack_from("<I", raw, pos)[0]
        if typ in (7, 28):
            ix = struct.unpack_from("<I", raw, pos + 4)[0]
            struct.pack_into("<I", raw, pos + 4, b.string(source.strings[ix])[1])
            return pos + 8
        if typ == 9:
            marker, ix = struct.unpack_from("<2I", raw, pos + 4)
            assert marker == 0xBBBBBBBB and start <= ix < len(source.objects)
            struct.pack_into("<I", raw, pos + 8, ix + delta)
            return pos + 16
        if typ in (17, 18):
            count = struct.unpack_from("<I", raw, pos + 4)[0]
            pos += 8
            for _ in range(count * (2 if typ == 18 else 1)):
                pos = remap(raw, pos)
            return pos
        return pos + {3: 8, 0: 5, 26: 20}[typ]

    for i in range(start, len(source.objects)):
        raw = bytearray(source.objects[i])
        offset = source.object_offsets[i]
        for a, z in source.read(i)[1].values():
            end = remap(raw, a - offset)
            assert end == z - offset
        b.objects.append(bytes(raw))
    result = b.emit()
    check = Ndf(result)
    assert (
        check.objects[: len(base.objects)] == base.objects
        and check.strings[: len(base.strings)] == base.strings
    )
    for i in new:
        assert check.read(i + delta)[0]["Name"] == source.read(i)[0]["Name"]
    for i in range(len(base.objects), len(check.objects)):
        assert all(
            len(base.objects) <= j < len(check.objects) for j in refs(check.read(i)[0])
        )
    return compressed_table(result)


def register(base, converted, *, network=None, naval=False):
    # Keep the full active campaign graph. Copy just the new skirmish registration,
    # remapping its name and field numbers into the target table.
    n = Ndf(unpack_ndf(base)[0])
    src = Ndf(unpack_ndf(converted)[0])
    new = [
        i
        for i in range(len(src.objects))
        if src.cls(i) == SLOT
        and "scenario_import_" in src.read(i)[0].get("NetworkName", "")
        and (network is None or src.read(i)[0]["NetworkName"] == network)
    ]
    assert len(new) == 1, new
    item = new[0]
    meta, spans = src.read(item)
    assert not list(refs(meta)) and meta["GameModeAvailability"] == [4]
    assert meta["NetworkName"] not in n.strings
    b = Builder(n)
    b.objects = list(n.objects)
    off, size = n.sections["TOPO"]
    b.topos = list(struct.unpack_from(f"<{size // 4}I", n.data, off))
    oid = len(n.objects)
    parent = next(
        i
        for i in range(len(n.objects))
        if n.cls(i) == "TMultiPack"
        and any(
            n.read(j)[0].get("NetworkName") == "Conquete_3x2_Sangju"
            for j in refs(n.read(i)[0].get("MultiList", []))
        )
    )
    link = struct.pack("<4I", 9, 0xBBBBBBBB, oid, n.classes.index(SLOT))
    a, e = n.read(parent)[1]["MultiList"]
    assert struct.unpack_from("<I", n.data, a)[0] == 17
    head = struct.pack("<II", 17, struct.unpack_from("<I", n.data, a + 4)[0] + 1)
    offset = n.object_offsets[parent]
    b.objects[parent] = (
        n.objects[parent][: a - offset]
        + head
        + n.data[a + 8 : e]
        + link
        + n.objects[parent][e - offset :]
    )
    raw = bytearray(struct.pack("<I", n.classes.index(SLOT)))
    donor = next(
        i
        for i in range(len(n.objects))
        if n.cls(i) == SLOT and n.read(i)[0].get("NetworkName") == "Conquete_3x2_Sangju"
    )
    defaults = n.read(donor)[1]
    for key, (a, e) in spans.items():
        prop = struct.unpack_from("<I", src.data, a - 4)[0]
        name, owner = src.properties[prop]
        prop2 = n.properties.index((name, n.classes.index(src.classes[owner])))
        raw.extend(struct.pack("<I", prop2))
        val = src.data[a:e]
        kind = struct.unpack_from("<I", val)[0]
        if kind in (7, 28):
            val = struct.pack("<II", kind, b.string(meta[key])[1])
        elif key == "NbMaxPlayers":
            val = struct.pack("<II", 3, 6)
        elif naval and key == "IsPlayableWithNavalUnitsAndTerrestrialUnits":
            val = struct.pack("<IB", 0, 1)
        elif key in [
            "DefaultArgentInitial",
            "DefaultArgentInitialForIASkirmish",
            "ArgentInitialTable",
            "DefaultDestructionScoreToReach",
            "DefaultDestructionScoreToReachForIASkirmish",
        ]:
            a2, e2 = defaults[key]
            val = n.data[a2:e2]
        raw.extend(val)
    b.topos.append(oid)
    b.objects.append(bytes(raw))
    out = b.emit()
    check = Ndf(out)
    assert all(n.objects[i] == check.objects[i] for i in range(oid) if i != parent)
    assert oid in refs(check.read(parent)[0])
    entry = check.read(oid)[0]
    assert entry["NetworkName"] == meta["NetworkName"] and entry["NbMaxPlayers"] == 6
    assert "unfinished business" in check.strings
    return compressed_table(out), entry


def add_opening(data, *, anchors=(WEST, EAST), prefix="Taipei", sea=(), water_z=None):
    from shoreline_naval import DATAMAP

    native = Scenario(
        Edat(DATAMAP).get(r"map\scenario\_3x3_asgard\leveldesign.scenario")
    ).ndf
    scene = Scenario(data)
    n = scene.ndf
    b = Builder(n)
    b.objects = list(n.objects)
    b.ensure_class("TGameDesignItem", ["Position", "Rotation", "Scale", "AddOn"])
    entries = [
        b.ref(o["ref"], n.cls(o["ref"])) for o in n.read(0)[0]["GameDesignItemList"]
    ]
    starting = []
    for o in n.read(0)[0]["GameDesignItemList"]:
        item = n.read(o["ref"])[0]
        addon = item["AddOn"]["ref"]
        if n.cls(addon) == "TGameDesignAddOn_StartingPoint":
            starting.append(item["Position"])
    starting.sort()
    assert len(starting) == 2
    for suffix in ["StartingCommandUnit", "StartingFOB"]:
        cls = "TGameDesignAddOn_" + suffix
        donor = next(
            native.read(i)[0]
            for i in range(len(native.objects))
            if native.cls(i) == cls
        )
        b.ensure_class(cls, [*donor, "AllocationPriority"])
        for team, (x, y) in enumerate(anchors):
            for player in range(3):
                # Stagger the three CV/FOB pairs within each team's home sector.
                sx = x + (player - 1) * 170
                sy = y + (100 if suffix == "StartingFOB" else -35)
                pos = xy(sx, sy) + [starting[team][2]]
                name = f"{prefix}_{suffix}_{team}_{player}"
                idx = len(b.objects)
                b.add(
                    "TGameDesignItem",
                    {
                        "Position": (11, pos),
                        "Rotation": (5, 0),
                        "Scale": (11, [1, 1, 1]),
                        "AddOn": b.ref(idx + 1, cls),
                    },
                )
                b.add(
                    cls,
                    {
                        "Name": b.string(name),
                        "Ranking": b.string(donor["Ranking"]),
                        "GUID": (26, uuid.uuid5(uuid.NAMESPACE_URL, name).bytes),
                        "AllocationPriority": (2, player),
                    },
                )
                entries.append(b.ref(idx, "TGameDesignItem"))
    if sea:
        from shoreline_naval import ADDON

        assert len(sea) == 2 and water_z is not None
        stock = Scenario(
            Edat(DATAMAP).get(r"map\scenario\_2x2_port_wonsan\leveldesign.scenario")
        ).ndf
        donor = next(
            stock.read(i)[0] for i in range(len(stock.objects)) if stock.cls(i) == ADDON
        )
        b.ensure_class(ADDON, donor)
        for team, (x, y, angle) in enumerate(sea):
            name = f"{prefix}_Sea_{team}"
            idx = len(b.objects)
            b.add(
                "TGameDesignItem",
                {
                    "Position": (11, xy(x, y) + [water_z]),
                    "Rotation": (5, angle),
                    "Scale": (11, [1, 1, 1]),
                    "AddOn": b.ref(idx + 1, ADDON),
                },
            )
            b.add(
                ADDON,
                {
                    "Name": b.string(name),
                    "Ranking": b.string(donor["Ranking"]),
                    "GUID": (26, uuid.uuid5(uuid.NAMESPACE_URL, name).bytes),
                    "NumAlliance": (2, donor["NumAlliance"]),
                },
            )
            entries.append(b.ref(idx, "TGameDesignItem"))
    cls = b.classes.index("TGameDesignItemList")
    prop = b.props[("TGameDesignItemList", "GameDesignItemList")]
    b.objects[0] = struct.pack("<II", cls, prop) + b.encode((17, entries))
    parts = list(scene.parts)
    parts[1] = b.emit()
    ends = []
    geom = read_areas(parts[0], accept_import_marker=True, end_offsets=ends)
    part = bytearray(parts[0])
    for pos in ends:
        if part[pos : pos + 4] == b"EUG0":
            part[pos : pos + 4] = b"END0"
    parts[0] = bytes(part)
    assert read_areas(parts[0]) == geom
    result = bytearray(
        data[:36] + b"".join(struct.pack("<I", len(p)) + p for p in parts)
    )
    result[10:26] = hashlib.md5(result[:10] + result[28:]).digest()
    return align_scenario(bytes(result))


def assemble():
    folder = BUNDLE / REVISION
    folder.mkdir(parents=True, exist_ok=True)
    dist = next(DIST.glob("*/NDF_Win.dat")).parent
    campaign = json.loads((CAMPAIGN / "build.json").read_text())
    for name, h in campaign.items():
        assert sha(UB.parent / name) == h
        path = BUNDLE / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(UB.parent / name, path)
    p = dist / "NDF_Win.dat"

    def contents(path):
        ar = Edat(path)
        return {k: ar.get(k) for k in ar.entries}

    (world_file,) = (DIST / "Maps/WarGame/PC").glob("map_*.dat")
    files = contents(p)
    floor = floor_key(world_file.stem)
    files[floor] = bridge_floor(files[floor])
    files.pop(GFX, None)
    assert all("map" in k or "scenario" in k or k == MENU for k in files)
    active = Edat(UB / "NDF_Win.dat")
    files[MENU], entry = register(active.get(MENU), files[MENU])
    for key in files:
        if key.endswith(r"\mapinfo.ndfbin"):
            files[key] = merge_maps(active.get(key), files[key])
    create(folder / p.name, contents(UB / p.name) | files, p)
    p = dist / "DataMap.dat"
    files = contents(p)
    key = next(k for k in files if k.endswith("leveldesign.scenario"))
    files[key] = add_opening(files[key])
    assert all("scenario_import_" in k for k in files)
    create(folder / p.name, contents(UB / p.name) | files, p)
    p = dist / "ZZ_Win.dat"
    files = contents(p)
    lang = Edat(UB / "ZZ_Win.dat")
    count = 0
    for k, data in list(files.items()):
        if not k.endswith("localisation\\maps.dic"):
            continue
        src = dictionary(data)
        additions = {
            t: LABEL.encode("utf-16-le")
            for t, v in src.items()
            if v.decode("utf-16-le")
            .lower()
            .strip()
            .endswith(("taipei_core_3v3", "taipei core"))
        }
        assert bytes.fromhex(entry["Description"]) in additions, (k, additions)
        base = lang.get(k) if k in lang.entries else data
        old = dictionary(base)
        files[k] = extend_dictionary(
            base,
            {t: v for t, v in additions.items() if t not in old},
            {t: v for t, v in additions.items() if t in old},
        )
        count += len(additions)
    assert count
    create(folder / p.name, contents(UB / p.name) | files, p)
    world = world_file.relative_to(DIST)
    (BUNDLE / world).parent.mkdir(exist_ok=True, parents=True)
    from visual import apply, minimap

    road = apply(world_file, BUNDLE / world)
    for file in ["ZZ_1.dat", "ZZ_2.dat"]:
        archive = Edat(dist / file)
        assert archive.entries and all(world_file.stem in k for k in archive.entries)
        if file == "ZZ_2.dat":
            minimap(dist / file, folder / file, road)
        else:
            shutil.copy2(dist / file, folder / file)
    manifest = json.loads((UB.parent / "mod.json").read_text())
    assert manifest["name"] == MOD and world.as_posix() not in manifest["packs"]
    manifest["packs"].append(world.as_posix())
    (BUNDLE / "mod.json").write_text(json.dumps(manifest, indent=2))
    print("Menu", entry["NetworkName"], "translated entries", count)
    return check(BUNDLE)


def check(folder):
    from collections import Counter
    from mapinfo import chunks, covers
    from road_audit import verify

    manifest = json.loads((folder / "mod.json").read_text())
    for name in manifest["packs"]:
        ar = Edat(folder / name)
        assert (
            hashlib.md5(ar.data[ar.index : ar.index + ar.index_size]).digest()
            == ar.data[49:65]
        )
        for key, (i, _, _) in ar.entries.items():
            assert hashlib.md5(ar.get(key)).digest() == ar.data[i + 24 : i + 40]
    a = Edat(folder / REVISION / "NDF_Win.dat")
    assert a.get(GFX) == Edat(UB / "NDF_Win.dat").get(GFX)
    maps = [k for k in a.entries if k.endswith(r"\mapinfo.ndfbin")]
    assert len(maps) == 2
    for key in maps:
        assert struct.unpack_from("<I", a.get(key), 12)[0] == 128
        index = Ndf(unpack_ndf(a.get(key))[0])
        assert "CampDyn_UB" in index.strings
        assert sum(s.startswith("scenario_import_") for s in index.strings) == 1
    assert struct.unpack_from("<I", a.get(MENU), 12)[0] == 128
    m = Ndf(unpack_ndf(a.get(MENU))[0])
    items = [
        m.read(i)[0]
        for i in range(len(m.objects))
        if m.cls(i) == SLOT
        and "scenario_import_" in m.read(i)[0].get("NetworkName", "")
    ]
    assert (
        len(items) == 1
        and items[0]["NbMaxPlayers"] == 6
        and "unfinished business" in m.strings
    )
    dm = Edat(folder / REVISION / "DataMap.dat")
    labels = Edat(folder / REVISION / "ZZ_Win.dat")
    tokens = [
        dictionary(labels.get(k))[bytes.fromhex(items[0]["Description"])].decode(
            "utf-16-le"
        )
        for k in labels.entries
        if k.endswith(r"localisation\maps.dic")
    ]
    assert tokens and set(tokens) == {LABEL}
    s = Scenario(
        dm.get(
            next(
                k
                for k in dm.entries
                if "scenario_import_" in k and k.endswith("leveldesign.scenario")
            )
        )
    )
    verify_scenario(s.data)
    areas = read_areas(s.parts[0])
    n = s.ndf
    active = n.read(0)[0]["GameDesignItemList"]
    counts = Counter()
    markers = {}
    command = {}
    for link in active:
        item = n.read(link["ref"])[0]
        obj = item["AddOn"]["ref"]
        data = n.read(obj)[0]
        counts[n.cls(obj).split("_")[-1]] += 1
        name = data.get("Name", str(obj))
        if n.cls(obj).endswith("_CommandPoints"):
            command[name] = data.get("Points", 0)
        markers[name if name not in markers else f"{name}_{obj}"] = item["Position"]
    assert (
        counts["StartingPoint"]
        == counts["ReinforcementLocation"]
        == counts["AerialCorridor"]
        == 2
    )
    assert counts["StartingCommandUnit"] == counts["StartingFOB"] == 6
    assert (
        len(areas[1]) == 3
        and len(areas[2])
        == json.loads((OUT / "Taipei/source.json").read_text())["districts"]
    )
    assert command["Songshan"] == 2 and sorted(command.values()) == [0, 0, 2]
    path = folder / next(
        k for k in manifest["packs"] if k.startswith("Maps/WarGame/PC/map_")
    )
    floor = a.get(floor_key(path.stem))
    assert bridge_floor(floor) == floor
    world = Edat(path)
    raw = world.get(r"output\occlusioninfo_wateronly.kdt")
    table = struct.unpack_from("<Q", raw, 16)[0]
    pos = next(
        at
        for k, at, size in struct.iter_unpack("<8sQQ", raw[table + 8 :])
        if k.rstrip(b"\0") == b"OBJE"
    )
    z0, z1 = [struct.unpack_from("<f", raw, pos + offset)[0] for offset in (32, 52)]
    # A planar sheet has a one-unit enclosing KDT box after conversion.
    assert z0 == 8525 and 0 <= z1 - z0 <= 1, (z0, z1)
    assert all(p[2] > z1 for p in markers.values())
    graphs = [c for c in chunks(world.get(r"output\mapinfo.win")) if c.tag == b"PATH"]
    coverage = {
        str(c.index): [name for name, p in markers.items() if not covers(c.payload, p)]
        for c in graphs
    }
    print("Markers outside graph circles", {i: len(k) for i, k in coverage.items()})
    assert not coverage["0"]
    for i in ["1", "2", "3"]:
        assert all("AerialCorridor" in key for key in coverage[i])
    bridges = verify(path)
    report = dict(
        slots=items[0]["NbMaxPlayers"],
        label=LABEL,
        counts=counts,
        areas=[len(a) for a in areas],
        positions=markers,
        command=command,
        water=[z0, z1],
        outside_coverage=coverage,
        bridges=len(bridges),
    )
    (OUT / "audit.json").write_text(json.dumps(report, indent=2))
    print("Checked", folder, counts, report["areas"])
    return manifest


def activate(bundle=BUNDLE, audit=check, receipts=OUT, *, expected=None):
    manifest = audit(bundle)
    assert (
        "wargame3.exe"
        not in subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq WarGame3.exe"], text=True
        ).lower()
    )
    check_order(GAME / "mods")
    dest = GAME / "mods" / MOD
    record = CAMPAIGN / "installed.json"
    record_before = sha(record)
    hashes = json.loads(record.read_text())
    lost_maps = {k for k in hashes if k.startswith("Maps/WarGame/PC/map_")} - set(
        manifest["packs"]
    )
    if lost_maps:
        raise RuntimeError(f"Refusing to drop registered skirmish maps: {lost_maps}")
    if expected is not None and expected != hashes:
        raise RuntimeError("The installed package changed. Refresh and merge again.")
    original = hashes.copy()
    steps = {}
    for key in manifest["packs"] + ["mod.json"]:
        path = dest / key
        source = bundle / key
        if path.exists():
            assert sha(path) == hashes[key], key
            if sha(path) == sha(source):
                continue
        else:
            assert key.startswith("Maps/WarGame/PC/map_") or key == "Briefing/SC.dat"
        steps[path] = source
        hashes[key] = sha(source)
    receipt = receipts / f"install-{time.time_ns()}"
    receipt.mkdir()
    saved = receipt / "next-installed.json"
    saved.write_text(json.dumps(hashes, indent=2))
    steps[record] = saved
    prior = {}
    for i, path in enumerate(steps):
        assert path == record or path.resolve().is_relative_to(dest.resolve())
        if path.exists():
            bak = receipt / f"{i}-{path.name}"
            shutil.copy2(path, bak)
            prior[path] = bak
    changed = []
    try:
        for path, source in steps.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_name(path.name + ".taipei-stage")
            shutil.copy2(source, temp)
            assert sha(source) == sha(temp)
            # A parallel unit build can replace a shared archive independently.
            # Never stage a stale copy on top of that publication.
            if sha(record) != record_before:
                raise RuntimeError("Installation record changed during publication")
            if path != record:
                key = path.relative_to(dest).as_posix()
                if (sha(path) if path.exists() else None) != original.get(key):
                    raise RuntimeError(f"Archive changed during publication: {path}")
            os.replace(temp, path)
            changed.append(path)
        audit(dest)
        assert all(sha(p) == sha(f) for p, f in steps.items())
    except BaseException:
        for path in reversed(changed):
            if not path.exists() or sha(path) != sha(steps[path]):
                continue
            if path in prior:
                shutil.copy2(prior[path], path)
            else:
                path.unlink()
        raise
    (receipt / "receipt.json").write_text(
        json.dumps(
            {str(p): dict(sha256=sha(p), backup=str(prior.get(p, ""))) for p in steps},
            indent=2,
        )
    )
    print(receipt)


if __name__ == "__main__":
    if sys.argv[1] == "guard-repack":
        guard_repack()
    elif sys.argv[1] == "assemble":
        assemble()
    elif sys.argv[1] == "enable":
        activate()
    elif sys.argv[1] == "verify":
        check_order(GAME / "mods")
        check(GAME / "mods" / MOD)
