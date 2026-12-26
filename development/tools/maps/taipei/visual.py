"""Map-local road, vegetation and building references for tactical maps."""

import hashlib
from collections import Counter
import json
import struct
from bake import LARGE, OUT, SOURCE, NAME
from ndf_source import Builder
from scenario_io import Edat, Ndf
from formats import unpack_ndf, pack_ndf
from edat_create import create
from surface import build_pages, tgv, bc1
from PIL import Image
import numpy as np
import shapely as geo


# Symmetric half-extents, rounded out across all three intact mesh LODs in
# the stock Asian scenery packs. No resizing of the built-in models.
BUILDINGS = {
    "bureau_02": (1301, 3121),
    "bureau_01": (1073, 1405),
    "industry_batf": (1448, 1383),
    "house_typec": (1303, 811),
    "house_typef": (1476, 908),
    "house_typeg": (1484, 908),
    "industry_bati_04": (908, 566),
}


def city_buildings(raw, offsets):
    """Match placements to full world coordinates and fit offices to their cells."""
    scene = Ndf((SOURCE / "Items.sav").read_bytes())
    positions = {}
    cells = []
    for link in scene.read(0)[0]["Items"]:
        item = scene.read(link["ref"])[0]
        if item.get("SurfaceSceneryDescriptor") == "Selection_Zone":
            cells.append(geo.Polygon(np.asarray(item["Positions"])[:, :2]))
        if item.get("SceneryDescriptor", "").startswith("Habitation_German_"):
            # LBH translations are relative to page origins on a 20480-unit grid.
            xy = np.array(item["AxeT"][:2])
            key = tuple(xy % 20480)
            assert key not in positions
            positions[key] = (xy, item["AxeX"][:2])
    centers = []
    rotations = []
    for at in offsets:
        matrix = np.frombuffer(raw, "<f4", 12, at + 4).reshape(3, 4)
        xy, axis = positions.pop(tuple(matrix[:2, 3].astype(float) % 20480))
        assert np.allclose(axis, matrix[:2, 0])
        centers.append(xy)
        rotations.append(matrix[:2, :2])
    assert not positions
    xy = np.array(centers)
    tree = geo.STRtree(cells)
    own = tree.geometries[tree.nearest(geo.points(xy))]
    assert geo.contains(own, geo.points(xy)).all()
    choices = list(BUILDINGS)
    sizes = np.array(list(BUILDINGS.values())) + 32
    corners = sizes[:, None, :] * np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])
    footprints = geo.polygons(
        corners[None] @ np.array(rotations)[:, None].transpose(0, 1, 3, 2)
        + xy[:, None, None, :]
    )
    fits = geo.contains(own[:, None], footprints)
    # Reserve small buildings before placing long offices. A corner may lie
    # inside the cell but still overlap a neighbour in that same cell.
    neighbours = geo.STRtree(geo.points(xy))
    nearby = neighbours.query(geo.points(xy), predicate="dwithin", distance=7000)
    adj = [[] for _ in xy]
    for i, j in nearby.T:
        if i != j:
            adj[i].append(j)
    selected = np.full(len(xy), choices.index("industry_bati_04"))
    assert fits[:, selected[0]].all()
    for i, at in enumerate(offsets):
        key = hashlib.sha256(raw[at + 4 : at + 52]).digest()
        # Most sites use the two office sizes. Retain some smaller flat-roof
        # buildings and homes, with a stable mix across repeated exports.
        order = [1, 2, 3, 4, 5]
        if key[0] < 46:
            order.insert(0, order.pop(1))
        elif key[0] < 82:
            order.insert(0, order.pop(2 + key[1] % 3))
        else:
            order.insert(0, 0)
        near = adj[i]
        taken = footprints[near, selected[near]]
        for slot in order:
            if fits[i, slot] and not geo.intersects(footprints[i, slot], taken).any():
                selected[i] = slot
                break
    final = footprints[np.arange(len(xy)), selected]
    assert geo.STRtree(final).query(final, predicate="intersects").shape[1] == len(xy)
    return [choices[i] for i in selected]


def ground_material(b, n, folder, ground):
    """Clone only the overlay shader. The airfield still needs the asphalt palette."""
    fields, spans = n.read(ground)
    assert fields["AutoSubstitutions"] == [
        ["GENFS_UseDetail", "GENFS_UseDetailOverlay"]
    ]
    base = folder + "Stickers_Fillers/"
    # The normal and colour details use matched pairs from Marine_3. Our own
    # selector spans the full map width once (source UV = world XY / 86016).
    # Bright selector texels pick the FIRST detail in Red Dragon. Keep the
    # normal pairs in the same order so gravel does not light like grass.
    textures = {
        "DetailSelector": folder + f"Stickers/{NAME}_Soil.png",
        "DiffuseDetail1": base + "Herbe_Details_2.png",
        "DiffuseDetail2": base + "TerreSable_Details4.png",
        "NormalMap": base + "light_noise_NM.png",
        "NormalMapDetail1": base + "Herbe_Details_2_NM.png",
        "NormalMapDetail2": base + "TerreSable_Details4_NM.png",
        "OARTexture0": folder + f"Stickers/{NAME}_Land.png",
    }
    blend = 86016 / (2621440 if LARGE else 1966080)
    floats = {}
    for value in (0.88, 40.0, blend, 0.002):
        floats[value] = b.add("TEugBFloat", {"Value": (5, value)})
    params = {
        "TexDetail1TileMultiplier": floats[40.0],
        "TexDetail2TileMultiplier": floats[40.0],
        "TexDetailSelectorTileMultiplier": floats[blend],
        "TexDiffuseTile": floats[blend],
        "SpecularMultiplier": floats[0.002],
        "DiffuseDetailInfluence": floats[0.88],
    }
    material = bytearray(n.objects[ground])
    for field, pairs in (
        (
            "ParameterDico",
            [
                (k, b.ref(params.get(k, v["ref"]), "TEugBFloat"))
                for k, v in fields["ParameterDico"]
            ],
        ),
        (
            "Textures",
            [
                (k, (34, [b.string(textures[k], 28), (3, 0)]))
                for k, _ in fields["Textures"]
            ],
        ),
    ):
        start, end = (pos - n.object_offsets[ground] for pos in spans[field])
        encoded = b"".join(b.encode(b.string(k)) + b.encode(v) for k, v in pairs)
        assert end - start == 8 + len(encoded)
        material[start + 8 : end] = encoded
    idx = len(b.objects)
    b.objects.append(bytes(material))
    b.objects[0] = (
        b.objects[0][:12]
        + struct.pack("<I", 3)
        + b.objects[0][16:]
        + b.encode(b.ref(idx, n.cls(ground)))
    )


def road_material(blob):
    n = Ndf(unpack_ndf(blob)[0])
    refs = [v["ref"] for v in n.read(0)[0]["Value"]]
    assert refs in ([1, 6], [1, 10])
    road, ground = (1, 6) if refs == [1, 6] else (10, 1)
    fields, spans = n.read(road)
    assert fields["MaterialType"] == "Sticker_NormalMap"
    assert [x[0] for x in fields["Textures"]] == [
        "OARTexture0",
        "NormalMap",
        "SpecularMap",
    ]
    b = Builder(n)
    b.objects = list(n.objects)
    # Bind the installed Asian road textures using the native urban road shader.
    folder = "GameData:/Assets/2D/Decors/Asie/"
    for (name, (old, _)), filename in zip(
        fields["Textures"],
        [
            None,
            "Route_Bitume_Urbaine_NM.png",
            "Route_Bitume_Urbaine_SC.png",
        ],
    ):
        if name == "OARTexture0":
            assert "/imported/map_" in old
            b.strings[b.strings.index(old)] = folder + f"Stickers/{NAME}_Road.png"
            continue
        b.strings[b.strings.index(old)] = folder + "Stickers/" + filename
    # The converter can enumerate asphalt before road. Normalise both
    # the material list and the draw indices to the same output order.
    if road != 1:
        b.objects[0] = (
            b.objects[0][:16]
            + b.encode(b.ref(road, n.cls(road)))
            + b.encode(b.ref(ground, n.cls(ground)))
        )
    start, end = (v - n.object_offsets[road] for v in spans["Textures"])
    data = bytearray(b.objects[road])
    struct.pack_into("<I", data, start + 4, 4)
    extra = b.encode(b.string("SeparateAlpha")) + b.encode(
        (34, [b.string(folder + "Alpha/Alpha_Route02.png", 28), (3, 0)])
    )
    b.objects[road] = bytes(data[:end] + extra + data[end:])
    for param, value in [("Glossiness", 50.0), ("SpecularMultiplier", 0.01)]:
        i = dict(fields["ParameterDico"])[param]["ref"]
        b.objects[i] = b.objects[i][:-4] + struct.pack("<f", value)
    ground_material(b, n, folder, ground)
    out = bytearray(b.emit())
    struct.pack_into("<I", out, 12, 128)
    packed = pack_ndf(out)
    check = Ndf(unpack_ndf(packed)[0])
    assert (
        len(check.read(road)[0]["Textures"]) == 4
        and check.read(ground)[0] == n.read(ground)[0]
    )
    assert check.read(0)[0]["Value"][:2] == [{"ref": road}, {"ref": ground}]
    return packed


def batches(data):
    header = struct.unpack_from("<55I", data)
    assert data[:8] == b"MESHPCPC" and header[3] == len(data)
    assert hashlib.md5(memoryview(data)[32:]).digest() == data[16:32]
    # Terrain, local airport slabs, then road ribbons.
    pos, size, count = header[28:31]
    assert count == 3 and size == 12
    spans = list(struct.iter_unpack("<2H", data[pos : pos + size]))
    assert spans[0][0] == 0 and spans[0][1] > 0
    assert spans[1][0] == spans[0][1] and spans[1][1] > 0
    assert spans[2][0] == sum(spans[1]) and sum(spans[2]) == header[27]
    assert spans[2][1] > 0
    # Island maps have fewer batches. Check the group and assigned material
    # of every draw instead of depending on the number of Taipei's batches.
    assert header[21] in (2, 3)
    asphalt = struct.unpack_from("<H", data, header[31] + 12 * spans[1][0] + 2)[0]
    assert asphalt in (0, 1)
    order = [asphalt, asphalt, 1 - asphalt] if header[21] == 2 else [2, 1, 0]
    for (start, n), expected in zip(spans, enumerate(order)):
        assert all(
            struct.unpack_from("<HH", data, header[31] + 12 * i) == expected
            for i in range(start, start + n)
        )
    return header, spans


def paving(data):
    header, spans = batches(data)
    result = bytearray(data)
    assert header[21] == 2
    for (start, count), target in zip(spans, [2, 1, 0]):
        for i in range(start, start + count):
            struct.pack_into("<H", result, header[31] + 12 * i + 2, target)
    m, old_size = header[19:21]
    material = road_material(data[m : m + old_size])
    print("Paving", len(material), old_size)
    # Absolute offsets in MESHPCPC must move together. Buffer-local offsets
    # and compressed indices do not change.
    delta = max(0, (len(material) - old_size + 15) // 16 * 16)
    for i in (3, 9, 10, 22, 25, 28, 31, 34, 37, 39, 42, 44, 47, 49, 52):
        assert header[i] >= m + old_size
        struct.pack_into("<I", result, 4 * i, header[i] + delta)
    struct.pack_into("<II", result, 80, len(material), 3)
    result[m : m + old_size] = material.ljust(old_size + delta, b"\0")
    result[16:32] = hashlib.md5(memoryview(result)[32:]).digest()
    return bytes(result)


def bc3_alpha(plane):
    """Pack a smooth opacity ramp instead of one value per 4x4 texel block."""
    h, w = plane.shape
    block = (
        plane.reshape(h // 4, 4, w // 4, 4)
        .transpose(0, 2, 1, 3)
        .reshape(-1, 16)
        .astype("i2")
    )
    lo, hi = block.min(1), block.max(1)
    span = np.maximum(hi - lo, 1)[:, None]
    level = ((hi[:, None] - block) * 7 + span // 2) // span
    codes = np.array([0, 2, 3, 4, 5, 6, 7, 1], dtype="<u8")[level]
    packed = (codes << np.arange(16, 64, 3, dtype="<u8")).sum(axis=1)
    return packed | hi.astype("<u8") | (lo.astype("<u8") << 8)


def landscape(template, selector):
    # UVs use the same horizontal scale along both axes. The source map
    # occupies only the top two thirds of a square selector.
    mask = Image.open(OUT / ("soil.png" if selector else "land.png"))
    # At 1024 each selector texel covered 26 metres, wider than the bank.
    side = 4096 if selector else 2048
    count = side.bit_length() - 2
    template = bytearray(template[:56])
    assert template[28:37] == b"DXT5_SRGB"
    struct.pack_into("<4IH", template, 8, side, side, side, side, count)
    pic = Image.new(mask.mode, (side, side))
    pic.paste(
        mask.resize(
            (side, side * 3 // 4 if LARGE else round(side * 2 / 3)),
            Image.Resampling.LANCZOS,
        )
    )
    levels = []
    for i in reversed(range(count)):
        w = side >> i
        tile = pic.resize((w, w), Image.Resampling.LANCZOS)
        raw = bytearray()
        for y in range(0, w, 256):
            strip = tile.crop((0, y, w, min(w, y + 256)))
            rgb = np.frombuffer(bc1(strip.convert("RGB")), dtype="<u8")
            alpha = bc3_alpha(np.asarray(strip if selector else strip.getchannel("A")))
            raw.extend(np.column_stack([alpha, rgb]).tobytes())
        levels.append(bytes(raw))
    return tgv(template, levels)


def asphalt(template):
    """An independent, seamless road texture under the map's own material key."""
    assert template[28:37] == b"DXT5_SRGB"
    w, h, _, _, count = struct.unpack_from("<4IH", template, 8)
    assert w == h == 1024 and count == 9
    v = (np.indices((h, w), dtype="f4")[0] + 0.5) / h
    rng = np.random.default_rng(20261223)
    noise = rng.standard_normal(v.shape, dtype="f4")
    grain = 9 * noise + 3 * np.cos(8 * np.pi * v)
    # Side stripes run through adjoining arms on the stock ribbon mesh.
    # Use worn shoulders and short centre dashes, with a gap at U=0.
    base = 50 + grain + np.clip((abs(v - 0.5) - 0.39) * 260, 0, 22)
    u = (np.arange(w, dtype="f4")[None, :] + 0.5) / w
    dash = np.clip((0.17 - abs((u * 3) % 1 - 0.5)) * 45, 0, 1)
    base += np.clip((0.007 - abs(v - 0.5)) * 600, 0, 1) * dash * (55 + 6 * noise)
    rgb = np.clip(base[..., None] + np.float32([2, 2, 4]), 0, 255)
    pic = Image.fromarray(rgb.astype("u1"))
    levels = []
    for i in reversed(range(count)):
        tile = pic.resize((w >> i, h >> i), Image.Resampling.LANCZOS)
        blocks = np.frombuffer(bc1(tile), dtype="<u8")
        opaque = np.full_like(blocks, 0xFFFF)
        levels.append(np.column_stack([opaque, blocks]).tobytes())
    return tgv(template, levels)


def records(raw):
    """Read the two placement tables, keeping transform and child link bits intact."""
    assert raw[:4] == b"LBH0" and struct.unpack_from("<I", raw, 4)[0] == 5
    for index in (44, 52):
        table, size = struct.unpack_from("<II", raw, index)
        assert size % 52 == 0
        for pos in range(table, table + size, 52):
            start, length, offsets, n = struct.unpack_from("<4I", raw, pos + 36)
            if n:
                ids = np.frombuffer(raw, "<u2", n // 2, offsets).astype("i4")
                words = np.frombuffer(raw, "<u4", length // 4, start)[ids]
                yield start + ids * 4, words


def symbols(raw):
    table, size = struct.unpack_from("<II", raw, 76)
    return [
        raw[i + 3 : i + 3 + raw[i + 2]].decode("ascii")
        for i in range(table, table + size, 64)
    ]


def scenery(ed):
    desc = json.loads(ed.get(r"import\scenery-catalog.json"))
    names = {row["ownedName"]: row["sourceName"] for row in desc["models"]}
    foliage = {
        "Ash_Tree_Static_Dest": "asie_hetre_01",
        "Hornbeam_Static_Dest": "asie_hetre_02",
        "Black_Poplar_Static_Dest": "bambou_01",
        "Pedonculate_Oak_Static_Dest": "bambou_02",
        "Sessile_Oak_Static_Dest": "bambou_03",
        "Common_Laurel_Static_Dest": "asie_buisson_01",
        "Elderberry_Static_Dest": "asie_buisson_02",
    }
    raw = bytearray(ed.get(r"output\save.boobspc"))
    placements = list(records(raw))
    used = {
        int(j)
        for _, words in placements
        for j in np.unique(words[(words & 1) == 0] >> 13)
    }
    table, length = struct.unpack_from("<II", raw, 76)
    changed = []
    original_names = symbols(raw)

    def bind(i, target):
        at = table + i * 64
        assert at < table + length and len(target) < 61
        entry = bytes([len(target)]) + target.encode("ascii") + b"\0"
        raw[at + 2 : at + 64] = entry.ljust(62, b"\xcd")

    for i, original in enumerate(original_names):
        family = names.get(original.removesuffix("_procedural"))
        if family not in foliage:
            continue
        target = foliage[family]
        if original.endswith("_procedural"):
            target = (
                "foret_bambous_procedural"
                if family.startswith("Black_Poplar")
                else "foret_teck_procedural"
                if family.startswith(("Sessile", "Pedonculate"))
                else "foret_luxuriante_procedural"
            )
        bind(i, target)
        changed.append([original, family, target])
    assert len(changed) == 14
    (OUT / "vegetation.json").write_text(json.dumps(changed, indent=2))
    # Root scenery names, not paths to meshes. Each of these stock building
    # descriptors selects its own normal, damaged and distance appearances.
    homes = [
        i
        for i, s in enumerate(original_names)
        if names.get(s) in ("Habitation_German_01_A", "Habitation_German_01_D")
    ]
    assert len(homes) == 2
    variants = list(BUILDINGS)
    spare = [
        i
        for i, s in enumerate(original_names)
        if i not in used and "__state_" in names.get(s, "")
    ]
    slots = (homes + spare)[: len(variants)]
    assert len(slots) == len(variants)
    for i, name in zip(slots, variants):
        bind(i, name)
    offsets = []
    for positions, words in placements:
        match = np.isin(words >> 13, homes) & ((words & 1) == 0)
        for at in positions[match]:
            assert struct.unpack_from("<I", raw, at)[0] & 8191 == 752
            offsets.append(int(at))
    assigned = city_buildings(raw, offsets)
    counts = Counter(assigned)
    slot_by_name = dict(zip(variants, slots))
    for at, name in zip(offsets, assigned):
        struct.pack_into("<I", raw, at, (slot_by_name[name] << 13) | 752)
    inventory = json.loads((SOURCE / "source.json").read_text())["inventory"]
    expected = sum(
        v for k, v in inventory.items() if k.startswith("Habitation_German_")
    )
    assert sum(counts.values()) == expected
    assert counts["bureau_01"] + counts["bureau_02"] > expected / 2
    (OUT / "residences.json").write_text(json.dumps(counts, indent=2))
    return bytes(raw)


def minimap(source, path, road):
    # Outside the rectangular world the UI repeats the outermost texel.
    ed = Edat(source)
    assert road not in ed.entries
    template = next(
        ed.get(k)
        for k in ed.entries
        if ed.get(k)[28:37] == b"DXT5_SRGB"
        and struct.unpack_from("<4IH", ed.get(k), 8) == (1024, 1024, 1024, 1024, 9)
    )
    changes = {
        road: asphalt(template),
        road.replace("_road.tgv", "_soil.tgv"): landscape(template, True),
        road.replace("_road.tgv", "_land.tgv"): landscape(template, False),
    }
    for key in ed.entries:
        if not key.endswith(r"\minimap.tgv"):
            continue
        original = ed.get(key)
        assert (
            struct.unpack_from("<II", original, 8) == (1024, 1024)
            and original[28:37] == b"DXT1_SRGB"
        )
        pic = (
            Image.open(OUT / "terrain-colour.png")
            .convert("RGB")
            .resize((1024, 1024), Image.Resampling.LANCZOS)
        )
        y = np.minimum(np.arange(1024), np.arange(1024)[::-1])
        opacity = np.minimum(y[None, :], y[:, None])
        frac = np.clip((opacity - 5) / 12, 0, 1).astype("f4")[:, :, None]
        color = frac * np.array(pic).astype("f4") * 1.35 + (1 - frac) * np.float32(
            [18, 25, 22]
        )
        changes[key] = tgv(
            original, [bc1(Image.fromarray(np.uint8(color.clip(0, 255))))]
        )
    assert len(changes) == 4
    create(path, {k: ed.get(k) for k in ed.entries} | changes, source)


def apply(source, path):
    ed = Edat(source)
    changes = build_pages(ed)
    key = r"output\staticstickers_v02.spkpc"
    changes[key] = paving(ed.get(key))
    changes[r"output\save.boobspc"] = scenery(ed)
    ed.write(path, changes)
    current = Edat(path)
    for k in ed.entries:
        assert current.get(k) == (changes[k] if k in changes else ed.get(k)), k
    data = changes[key]
    m, length = struct.unpack_from("<II", data, 76)
    material = Ndf(unpack_ndf(data[m : m + length])[0])
    road = material.read(0)[0]["Value"][0]["ref"]
    path = dict(material.read(road)[0]["Textures"])["OARTexture0"][0]
    assert path.endswith(".png") and path.startswith("GameData:/Assets/")
    return "pc\\texture\\" + path[10:-4].replace("/", "\\").lower() + ".tgv"
