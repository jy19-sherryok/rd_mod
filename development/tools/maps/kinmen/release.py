"""Stage the two island skirmishes against the latest verified campaign installation."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time
import zlib
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "taipei"))
import deploy as d
from bake import AREA, PROJECTS, NAME, SOURCE, OUT, ROOT
from core_scenario import WEST, EAST, SEA, ZONES, HOMES
from mapinfo import chunks, path, replace_path, covers
from road_audit import verify
from scenario_io import Edat, Ndf, Scenario, read_areas
from formats import unpack_ndf, dictionary, extend_dictionary
from edat_create import create
import numpy as np

BUILD = ROOT / "map creation/build"
STAGE = BUILD / "island-release"
MOD = "rd_islands"
TOOLKIT = Path(
    os.environ.get(
        "RD_ISLAND_WORKSPACE",
        Path(os.environ["LOCALAPPDATA"]) / "rdmod-island-maps/workspace",
    )
)
DIST = TOOLKIT / "mods" / MOD / ".dist"
LIVE = d.GAME / "mods" / d.MOD
INDEX = ROOT / "compaign/build/unfinished-business/installed.json"
TITLES = {"kinmen": "Kinmen Crossing", "penghu-core": "Penghu Inner Sea"}
WORLD = "Maps/WarGame/PC"
NAV = r"output\mapinfo.win"
BUNDLE = STAGE / "merged"
# Each row pairs the FOB with the starting CV of the same allocation priority.
# Keep the deployment zones and reinforcement corridors in core_scenario intact.
PADS = {
    "kinmen": [
        [
            (8000, 9430, 7942, 9568),
            (7970, 10870, 7912, 10731),
            (7280, 10570, 7386, 10463),
        ],
        [
            (19320, 8630, 19320, 8780),
            (19100, 8650, 19100, 8800),
            (19000, 9170, 19057, 9031),
        ],
    ],
    "penghu-core": [
        [(7540, 9410, 7433, 9516), (7470, 9010, 7350, 9060), (7440, 9200, 7320, 9270)],
        [
            (16680, 8910, 16573, 9016),
            (16100, 8870, 16238, 8812),
            (16900, 8950, 16842, 9088),
        ],
    ],
}


def load(file):
    return json.loads(file.read_text(encoding="utf-8"))


def save(file, value):
    file.write_text(json.dumps(value, indent=2), encoding="utf8")


def contents(file):
    ar = Edat(file)
    return {k: ar.get(k) for k in ar.entries}


def imported():
    return next(DIST.glob("*/NDF_Win.dat")).parent


def table(data):
    return Ndf(unpack_ndf(data)[0])


def kinmen_floor_key(maps):
    stem = maps["kinmen"]["stem"]
    return rf"pc\ndf\patchable\map\{stem}\mapconstante.ndfbin"


def bridge_floor(data):
    """Include the deck in ground queries without lifting the seabed to water level."""
    n = table(data)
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
            raise ValueError(f"Unexpected {surface} floor in Kinmen")
        loader = n.read(oid)[0]["LoaderForStreamedMeshKdTree"]["ref"]
        name = n.read(loader)[0]["StreamedMeshKdTreeName"]
        if name.lower() != f"datasmap:/output/occlusioninfo_{surface}only.kdt":
            raise ValueError(f"Unexpected {surface} mesh in Kinmen: {name}")

    kernel = n.read(terrain)[0]["KernelSizeForMatrixTangent"]
    if ground != terrain:
        if n.read(ground)[0] != {
            "KernelSizeForMatrixTangent": kernel,
            "WorldFloorForBoundingBox": {"ref": terrain},
            "WorldFloorForGeometryClipping": {"ref": terrain},
            "WorldFloors": [{"ref": terrain}, {"ref": objects}],
        }:
            raise ValueError("Unexpected ground union in Kinmen")
        return data

    # The camera's existing union also includes water and has a shared proxy.
    # Give LayerGround its own two-input union. Retain all existing object IDs
    # and the full list of top-level roots from the converted map.
    b = d.Builder(n)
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
    result = d.compressed_table(b.emit())
    check = table(result)
    assert check.objects == b.objects
    assert check.read(multi)[0] == {**layers, "LayerGround": {"ref": new}}
    return result


def info(files):
    n = table(files[r"pc\ndf\nonpatchable\mapinfo.ndfbin"])
    return {
        v["Name"]: v["RootDatapackName"]
        for i in range(len(n.objects))
        if (v := n.read(i)[0]).get("Name", "").startswith("scenario_import_")
    }


def entries(data):
    m = table(data)
    return {
        v["NetworkName"].removeprefix("Conquete_"): v
        for i in range(len(m.objects))
        if m.cls(i) == d.SLOT
        and "scenario_import_" in (v := m.read(i)[0]).get("NetworkName", "")
    }


def locate():
    files = contents(imported() / "NDF_Win.dat")
    maps = info(files)
    menu = entries(files[d.MENU])
    assert len(maps) == 2 and set(maps) == set(menu)
    dm = contents(imported() / "DataMap.dat")
    result = {}
    for key, stem in maps.items():
        scene = next(k for k in dm if key in k and k.endswith("leveldesign.scenario"))
        areas = read_areas(Scenario(dm[scene]).parts[0], accept_import_marker=True)
        area = next(
            a
            for a in TITLES
            if len(areas[2])
            == load(BUILD / a / PROJECTS[a][2] / "source.json")["districts"]
        )
        assert area not in result and len(areas[1]) == 5
        result[area] = dict(
            key=key,
            stem=stem,
            scene=scene,
            network=menu[key]["NetworkName"],
            token=menu[key]["Description"],
        )
    return result


def elevation(ed):
    raw = ed.get(r"output\occlusioninfo_wateronly.kdt")
    start = struct.unpack_from("<Q", raw, 16)[0]
    p = next(
        at
        for k, at, size in struct.iter_unpack("<8sQQ", raw[start + 8 :])
        if k.rstrip(b"\0") == b"OBJE"
    )
    low, high = [struct.unpack_from("<f", raw, p + o)[0] for o in [32, 52]]
    assert low == 8525 and 0 <= high - low <= 1, (low, high)
    return low


def place_opening(area, data, world):
    """Patch only the 12 position vectors and scenario digest on the current copy."""
    scene = Scenario(data)
    n = scene.ndf
    assert data[10:26] == hashlib.md5(data[:10] + data[28:]).digest()
    raw = world.get(r"output\heightfieldhighdef.tgv_pc")
    height = np.frombuffer(zlib.decompress(raw[68:]), "<u2").reshape(2048, 3072)
    targets = {}
    for team, rows in enumerate(PADS[area]):
        for player, (x, y, u, v) in enumerate(rows):
            for kind, point in (
                ("StartingFOB", (x, y)),
                ("StartingCommandUnit", (u, v)),
            ):
                targets[f"{PROJECTS[area][0]}_{kind}_{team}_{player}"] = point
    result = bytearray(data)
    offset = 36 + 4 + len(scene.parts[0]) + 4
    assert result[offset : offset + len(scene.parts[1])] == scene.parts[1]
    for link in n.read(0)[0]["GameDesignItemList"]:
        item, spans = n.read(link["ref"])
        ref = item["AddOn"]["ref"]
        kind = n.cls(ref).split("_")[-1]
        if kind not in ("StartingFOB", "StartingCommandUnit"):
            continue
        x, y = targets.pop(n.read(ref)[0]["Name"])
        z = (
            height[int((y + 180) * 2048 / 17600), int((x + 1300) * 3072 / 26400)]
            * 3.2768
        )
        at = offset + spans["Position"][1] - 12
        assert result[at : at + 12] == struct.pack("<3f", *item["Position"])
        struct.pack_into("<3f", result, at, *d.xy(x, y), z)
    assert not targets
    result[10:26] = hashlib.md5(result[:10] + result[28:]).digest()
    return bytes(result)


def inspect_scene(data, world):
    scene = Scenario(data)
    areas = read_areas(scene.parts[0])
    n = scene.ndf
    graphs = {c.index: c.payload for c in chunks(world.get(NAV)) if c.tag == b"PATH"}
    wet = np.fromfile(OUT / "water.u8", "u1").reshape(1724, 2380)
    points = []
    counts = Counter()
    scores = []
    for link in n.read(0)[0]["GameDesignItemList"]:
        item = n.read(link["ref"])[0]
        a = item["AddOn"]["ref"]
        kind = n.cls(a).split("_")[-1]
        counts[kind] += 1
        pos = item["Position"]
        x, y = np.asarray(pos[:2]) / (1310720 / 17600) - [1300, 180]
        assert covers(graphs[0], pos), (kind, x, y)
        if kind != "CommandPoints":
            assert (
                sum(x1 < x < x2 and y1 < y < y2 for _, (x1, y1, x2, y2), _ in HOMES)
                == 1
            ), (kind, x, y)
        if kind == "CommandPoints":
            scores.append(n.read(a)[0].get("Points", 0))
        if kind == "MaritimeCorridor":
            angle = item["Rotation"]
            for dist in np.linspace(0, 262144, 45):
                p = pos[:2] - np.array([np.cos(angle), np.sin(angle)]) * dist
                xx, yy = np.int32((p / (1310720 / 17600) - [1300, 180]) / 10)
                assert (
                    0 <= xx < 2380
                    and 0 <= yy < 1724
                    and wet[yy, xx]
                    and covers(graphs[0], p)
                )
        elif kind != "AerialCorridor":
            assert not wet[int(y / 10), int(x / 10)], (kind, x, y)
            assert all(covers(graphs[j], pos) for j in (1, 2, 3)), (kind, x, y)
        points.append((kind, round(x), round(y)))
    assert counts == dict(
        StartingPoint=2,
        StartingCommandUnit=6,
        StartingFOB=6,
        CommandPoints=5,
        ReinforcementLocation=2,
        AerialCorridor=2,
        MaritimeCorridor=2,
    )
    assert sorted(scores) == sorted([0, 0] + [z[2] for z in ZONES])
    assert [len(a) for a in areas] == [
        0,
        5,
        load(SOURCE / "source.json")["districts"],
        0,
    ]
    return dict(counts=counts, positions=points, scores=sorted(scores))


def render():
    from visual import apply, minimap

    record = load(STAGE / "maps.json")[AREA]
    stem = record["stem"]
    folder = OUT / "publish"
    folder.mkdir(exist_ok=True)
    src = DIST / WORLD / (stem + ".dat")
    target = folder / src.name
    verify(src)
    road = apply(src, target)
    water = elevation(Edat(target))
    # Project naval reinforcements using the same whole-board coarse grid as
    # the game's 3x2 levels. Never change the baked land, water or road graph.
    donor = d.GAME / WORLD / "_3x2_Haenam_v11.dat"
    coarse = path(Edat(donor).get(NAV), 0)
    assert struct.unpack_from("<f", coarse.payload, 12)[0] == 1966080
    world = Edat(target)
    world.write(target, {NAV: replace_path(world.get(NAV), coarse)})
    check_world(Edat(src), Edat(target))
    verify(target)
    scenario = Edat(imported() / "DataMap.dat").get(record["scene"])
    scenario = d.add_opening(
        scenario, anchors=(WEST, EAST), prefix=NAME, sea=SEA, water_z=water
    )
    scenario = place_opening(AREA, scenario, Edat(target))
    (folder / "leveldesign.scenario").write_bytes(scenario)
    save(folder / "audit.json", inspect_scene(scenario, Edat(target)))
    raw = imported() / "ZZ_2.dat"
    piece = {k: v for k, v in contents(raw).items() if stem in k}
    create(folder / "textures.dat", piece, raw)
    minimap(folder / "textures.dat", folder / "ZZ_2.dat", road)
    print("Prepared", AREA, stem, flush=True)


def check_world(source, actual):
    """Keep the native directory tree, especially the shared .tms / .tmst keys."""

    def layout(ed):
        data = bytearray(ed.data[ed.index : ed.index + ed.index_size])
        for pos, _, _ in ed.entries.values():
            start = pos - ed.index + 8
            data[start : start + 32] = bytes(32)
        return data

    assert layout(source) == layout(actual), "Map archive directory changed"
    for mode in ["lowdef", "highdef"]:
        table = actual.get("output\\" + mode + ".tmst_pc")
        pages = actual.get("output\\" + mode + ".tmst_chunk_pc")
        size, offset, count = struct.unpack_from("<III", table, 32)
        assert len(pages) == size and pages[:4] == pages[-4:] == table[16:20]
        assert count > 8 and count % 8 == 0 and offset + count <= len(table)
        for i, (at, length) in enumerate(
            struct.iter_unpack("<II", table[offset : offset + count])
        ):
            assert 4 <= at and at + length <= size - 4
            if i:
                assert pages[at : at + 4] == b"FAT0"
                at += 16
            assert pages[at + 28 : at + 37] == b"DXT1_SRGB"


def run(area, stage):
    subprocess.run(
        [sys.executable, "-B", __file__, stage],
        env=dict(os.environ, RD_LEVEL_PROJECT=area),
        check=True,
    )


def refresh():
    d.check_order(LIVE.parent)
    old = load(INDEX)
    base = STAGE / f"before-{time.time_ns()}"
    for k, v in old.items():
        source = LIVE / k
        assert source.resolve().is_relative_to(LIVE.resolve()) and d.sha(source) == v, k
        target = base / k
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(source, target)
        assert d.sha(target) == v
    assert old == load(INDEX)
    save(base / "installed.json", old)
    save(STAGE / "snapshot.json", base.name)
    return base


def snapshot():
    return STAGE / load(STAGE / "snapshot.json")


SCENERY = r"output\save.boobspc"


def restyle_world():
    from visual import BUILDINGS, records, scenery, symbols

    if AREA == "taipei":
        source = next((d.DIST / WORLD).glob("map_*.dat"))
    else:
        source = DIST / WORLD / (load(STAGE / "maps.json")[AREA]["stem"] + ".dat")
    key = WORLD + "/" + source.name
    native = Edat(source)
    installed = Edat(snapshot() / key)
    assert installed.entries.keys() == native.entries.keys()
    before = installed.get(SCENERY)
    original = native.get(SCENERY)
    after = scenery(native)
    # Restrict the update to symbol references and their names. Do not
    # discard a parallel change to the placement geometry or other objects.
    old_names, new_names = symbols(before), symbols(after)
    assert len(before) == len(after) and len(old_names) == len(new_names)
    check = bytearray(before)
    table, length = struct.unpack_from("<II", before, 76)
    check[table : table + length] = after[table : table + length]
    counts = Counter()
    for offsets, words in records(before):
        for at, word in zip(offsets, words):
            if word & 1:
                continue
            current = old_names[word >> 13]
            new = struct.unpack_from("<I", after, at)[0]
            if current.startswith("house_type") or current in BUILDINGS:
                assert (word & 8191) == (new & 8191) == 752
                assert new_names[new >> 13] in BUILDINGS
                assert before[at + 4 : at + 52] == original[at + 4 : at + 52]
                counts[new_names[new >> 13]] += 1
                struct.pack_into("<I", check, at, new)
            else:
                assert current == new_names[new >> 13] and word == new
    assert check == after and counts == load(OUT / "residences.json")
    changes = {
        k: installed.get(k)
        for k in installed.entries
        if installed.get(k) != native.get(k)
    }
    changes[SCENERY] = after
    native.write(BUNDLE / key, changes)
    actual = Edat(BUNDLE / key)
    check_world(native, actual)
    assert actual.get(SCENERY) == after
    assert all(
        actual.get(k) == installed.get(k) for k in installed.entries if k != SCENERY
    )
    if AREA in TITLES:
        shutil.copy2(BUNDLE / key, OUT / "publish" / source.name)
        scene_key = load(STAGE / "maps.json")[AREA]["scene"]
        data = Edat(snapshot() / d.REVISION / "DataMap.dat").get(scene_key)
        updated = place_opening(AREA, data, actual)
        save(OUT / "publish/audit.json", inspect_scene(updated, actual))
        (OUT / "publish/leveldesign.scenario").write_bytes(updated)
    print(AREA, counts, flush=True)


def restyle():
    base = refresh()
    manifest = load(base / "mod.json")
    for p in manifest["packs"] + ["mod.json"]:
        (BUNDLE / p).parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(base / p, BUNDLE / p)
    for a in ["taipei", *TITLES]:
        run(a, "restyle-world")
    scenes = Edat(base / d.REVISION / "DataMap.dat")
    edits = {}
    for a, row in load(STAGE / "maps.json").items():
        new = (BUILD / a / "publish/leveldesign.scenario").read_bytes()
        if new != scenes.get(row["scene"]):
            edits[row["scene"]] = new
    if edits:
        scenes.write(BUNDLE / d.REVISION / "DataMap.dat", edits)
    name = d.REVISION + "/NDF_Win.dat"
    archive = Edat(base / name)
    key = kinmen_floor_key(load(STAGE / "maps.json"))
    before = archive.get(key)
    after = bridge_floor(before)
    if after != before:
        archive.write(BUNDLE / name, {key: after})
    audit(BUNDLE)


def merge():
    maps = load(STAGE / "maps.json")
    assert locate() == maps
    if any((LIVE / WORLD / (row["stem"] + ".dat")).exists() for row in maps.values()):
        raise RuntimeError(
            "Island maps already installed. Use restyle for scenery updates."
        )
    base = refresh()
    manifest = load(base / "mod.json")
    assert manifest["name"] == d.MOD
    current = base / d.REVISION
    final = BUNDLE / d.REVISION
    final.mkdir(exist_ok=True, parents=True)
    for p in manifest["packs"]:
        (BUNDLE / p).parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(base / p, BUNDLE / p)
    for a, row in maps.items():
        path = WORLD + "/" + row["stem"] + ".dat"
        assert path not in manifest["packs"]
        manifest["packs"].append(path)
        shutil.copy2(BUILD / a / "publish" / Path(path).name, BUNDLE / path)
    f = "NDF_Win.dat"
    new = contents(imported() / f)
    old = contents(current / f)
    new.pop(d.GFX, None)
    floor = kinmen_floor_key(maps)
    new[floor] = bridge_floor(new[floor])
    for k, raw in new.items():
        if k == d.MENU:
            for r in maps.values():
                old[k], entry = d.register(
                    old[k], raw, network=r["network"], naval=True
                )
                assert entry["IsPlayableWithNavalUnitsAndTerrestrialUnits"]
        elif k.endswith(r"\mapinfo.ndfbin"):
            old[k] = d.merge_maps(old[k], raw)
        else:
            assert k not in old and ("map" in k or "scenario" in k), k
            old[k] = raw
    create(final / f, old, current / f)
    for f in ["DataMap.dat", "ZZ_1.dat", "ZZ_2.dat"]:
        old = contents(current / f)
        add = contents(imported() / f)
        if f == "DataMap.dat":
            assert all(any(r["key"] in k for r in maps.values()) for k in add)
            for a, r in maps.items():
                add[r["scene"]] = (
                    BUILD / a / "publish/leveldesign.scenario"
                ).read_bytes()
        else:
            assert all(any(r["stem"] in k for r in maps.values()) for k in add)
            if f == "ZZ_2.dat":
                for a in maps:
                    add.update(contents(BUILD / a / "publish" / f))
        assert not old.keys() & add.keys()
        create(final / f, old | add, current / f)
    f = "ZZ_Win.dat"
    old = contents(current / f)
    for k, raw in contents(imported() / f).items():
        if not k.endswith(r"localisation\maps.dic"):
            assert k not in old and any(r["key"] in k for r in maps.values()), k
            old[k] = raw
            continue
        vals = dictionary(raw)
        base_dict = old.get(k, raw)
        before = dictionary(base_dict)
        adds = {}
        for a, r in maps.items():
            token = bytes.fromhex(r["token"])
            assert token in vals
            title = TITLES[a]
            # The toolkit's fallback token is shared with Taipei. Only the
            # unique Description is read by the new multiplayer menu rows.
            assert PROJECTS[a][1] + "_3v3" in vals[token].decode("utf-16le").lower()
            adds[token] = ("#3vs3 #land_sea " + title).encode("utf-16le")
        assert not any(
            t in before and k in old and before[t] != v for t, v in adds.items()
        )
        old[k] = extend_dictionary(
            base_dict,
            {t: v for t, v in adds.items() if t not in before},
            {t: v for t, v in adds.items() if t in before},
        )
    create(final / f, old, current / f)
    save(BUNDLE / "mod.json", manifest)
    audit(BUNDLE)


def audit(folder):
    base = snapshot()
    maps = load(STAGE / "maps.json")
    manifest = load(folder / "mod.json")
    assert manifest == load(BUNDLE / "mod.json")
    # Include every original entry in the comparison, including the latest infantry
    # records, unit dictionaries, Taipei, and any unrelated campaign content.
    changes = {}
    for name in manifest["packs"]:
        p = folder / name
        assert d.sha(p) == d.sha(BUNDLE / name), name
        if (base / name).exists() and d.sha(p) == d.sha(base / name):
            continue
        archive = Edat(p)
        assert (
            hashlib.md5(
                archive.data[archive.index : archive.index + archive.index_size]
            ).digest()
            == archive.data[49:65]
        )
        for key, (pos, _, _) in archive.entries.items():
            assert (
                hashlib.md5(archive.get(key)).digest()
                == archive.data[pos + 24 : pos + 40]
            )
        if not (base / name).exists():
            continue
        old = contents(base / name)
        diff = [k for k, v in old.items() if archive.get(k) != v]
        for k in diff:
            if name.startswith(WORLD + "/map_"):
                assert k == SCENERY
            elif name == d.REVISION + "/DataMap.dat":
                a = next(a for a, row in maps.items() if row["scene"] == k)
                world = Edat(folder / WORLD / (maps[a]["stem"] + ".dat"))
                assert archive.get(k) == place_opening(a, old[k], world)
            elif name == d.REVISION + "/NDF_Win.dat" and k == kinmen_floor_key(maps):
                assert archive.get(k) == bridge_floor(old[k])
            elif k.endswith(r"localisation\maps.dic"):
                assert dictionary(old[k]).items() <= dictionary(archive.get(k)).items()
            else:
                assert k == d.MENU or k.endswith(r"\mapinfo.ndfbin"), k
        changes[name] = diff
    rev = folder / d.REVISION
    files = contents(rev / "NDF_Win.dat")
    ground = files[kinmen_floor_key(maps)]
    assert bridge_floor(ground) == ground
    menu = entries(files[d.MENU])
    assert len(menu) == 3 and set(menu) == set(info(files))
    assert files[d.GFX] == Edat(base / d.REVISION / "NDF_Win.dat").get(d.GFX)
    labels = contents(rev / "ZZ_Win.dat")
    dm = contents(rev / "DataMap.dat")
    for a, r in maps.items():
        e = menu[r["key"]]
        assert (
            e["NbMaxPlayers"] == 6 and e["IsPlayableWithNavalUnitsAndTerrestrialUnits"]
        )
        assert info(files)[r["key"]] == r["stem"]
        assert {
            dictionary(v)[bytes.fromhex(e["Description"])].decode("utf-16le")
            for k, v in labels.items()
            if k.endswith(r"localisation\maps.dic")
        } == {"#3vs3 #land_sea " + TITLES[a]}
        assert (
            dm[r["scene"]] == (BUILD / a / "publish/leveldesign.scenario").read_bytes()
        )
        assert d.sha(folder / WORLD / (r["stem"] + ".dat")) == d.sha(
            BUILD / a / "publish" / (r["stem"] + ".dat")
        )
        world = Edat(folder / WORLD / (r["stem"] + ".dat"))
        check_world(Edat(DIST / WORLD / (r["stem"] + ".dat")), world)
        assert place_opening(a, dm[r["scene"]], world) == dm[r["scene"]]
    print(
        "Verified",
        folder,
        list(TITLES.values()),
        "and Taipei. Old entries changed:",
        changes,
        flush=True,
    )
    save(STAGE / "audit.json", dict(folder=str(folder), changes=changes, maps=maps))
    return manifest


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd not in ("render", "restyle-world") and AREA != "taipei":
        raise RuntimeError("Clear RD_LEVEL_PROJECT before running a combined release")
    if cmd in ("guard", "prepare"):
        STAGE.mkdir(parents=True, exist_ok=True)
    if cmd == "guard":
        d.guard_repack(MOD, DIST, STAGE)
    elif cmd == "prepare":
        save(STAGE / "maps.json", locate())
        for a in TITLES:
            run(a, "render")
    elif cmd == "render":
        render()
    elif cmd == "merge":
        merge()
    elif cmd == "restyle":
        restyle()
    elif cmd == "restyle-world":
        restyle_world()
    elif cmd == "install":
        d.activate(BUNDLE, audit, STAGE, expected=load(snapshot() / "installed.json"))
    elif cmd == "verify":
        d.check_order(LIVE.parent)
        audit(LIVE)
        assert all(d.sha(LIVE / k) == v for k, v in load(INDEX).items())
    else:
        raise ValueError(cmd)
