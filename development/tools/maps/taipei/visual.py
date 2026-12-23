"""Map-local road and vegetation references for the Taipei skirmish."""

import hashlib
from collections import Counter
import json
import struct
from bake import OUT
from ndf_source import Builder
from scenario_io import Edat, Ndf
from formats import unpack_ndf, pack_ndf
from edat_create import create
from surface import build_pages, tgv, bc1
from PIL import Image
import numpy as np


def road_material(blob):
    n = Ndf(unpack_ndf(blob)[0])
    assert n.read(0)[0]["Value"] == [{"ref": 1}, {"ref": 6}]
    fields, spans = n.read(1)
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
            b.strings[b.strings.index(old)] = folder + "Stickers/TaipeiCore_Road.png"
            continue
        b.strings[b.strings.index(old)] = folder + "Stickers/" + filename
    start, end = (v - n.object_offsets[1] for v in spans["Textures"])
    data = bytearray(b.objects[1])
    struct.pack_into("<I", data, start + 4, 4)
    extra = b.encode(b.string("SeparateAlpha")) + b.encode(
        (34, [b.string(folder + "Alpha/Alpha_Route02.png", 28), (3, 0)])
    )
    b.objects[1] = bytes(data[:end] + extra + data[end:])
    for i, value in [(2, 50.0), (4, 0.01)]:
        b.objects[i] = b.objects[i][:-4] + struct.pack("<f", value)
    out = bytearray(b.emit())
    struct.pack_into("<I", out, 12, 128)
    packed = pack_ndf(out)
    check = Ndf(unpack_ndf(packed)[0])
    assert len(check.read(1)[0]["Textures"]) == 4 and check.read(6)[0] == n.read(6)[0]
    return packed


def batches(data):
    header = struct.unpack_from("<55I", data)
    assert data[:8] == b"MESHPCPC" and header[3] == len(data)
    assert hashlib.md5(memoryview(data)[32:]).digest() == data[16:32]
    # The converter creates a map-wide asphalt pass in addition to the
    # runway masks and real road ribbons. Keep the latter two submeshes.
    pos, size, count = header[28:31]
    assert count == 3 and size == 12
    spans = list(struct.iter_unpack("<2H", data[pos : pos + size]))
    assert spans[0][0] == 0 and spans[0][1] > 300
    assert spans[1] == (spans[0][1], 1)
    assert spans[2][0] == spans[0][1] + 1 and sum(spans[2]) == header[27]
    assert spans[2][1] > 10
    return header, spans


def paving(data):
    header, _ = batches(data)
    result = bytearray(data)
    struct.pack_into("<H", result, header[28] + 2, 0)
    m, old_size = header[19:21]
    material = road_material(data[m : m + old_size])
    print("Paving", len(material), old_size)
    assert len(material) <= old_size
    struct.pack_into("<I", result, 80, len(material))
    result[m : m + old_size] = material.ljust(old_size, b"\0")
    result[16:32] = hashlib.md5(memoryview(result)[32:]).digest()
    return bytes(result)


def asphalt(template):
    """An independent, seamless road texture under the map's own material key."""
    assert template[28:37] == b"DXT5_SRGB"
    w, h, _, _, count = struct.unpack_from("<4IH", template, 8)
    assert w == h == 1024 and count == 9
    v = (np.indices((h, w), dtype="f4")[0] + 0.5) / h
    rng = np.random.default_rng(20261223)
    noise = rng.standard_normal(v.shape, dtype="f4")
    grain = 9 * noise + 3 * np.cos(8 * np.pi * v)
    # U follows the road. Keep a thin centre stripe through to the deck.
    base = 50 + grain + np.clip((abs(v - 0.5) - 0.39) * 260, 0, 22)
    faded = (abs(v - 0.5) < 0.006) | (abs(abs(v - 0.5) - 0.423) < 0.005)
    base[faded] += 61 + noise[faded] * 7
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
    # Root scenery names, not paths to meshes. Each of these stock residential
    # descriptors selects its own normal, damaged and distance appearances.
    homes = [
        i
        for i, s in enumerate(original_names)
        if names.get(s) in ("Habitation_German_01_A", "Habitation_German_01_D")
    ]
    assert len(homes) == 2
    variants = ["house_type" + suffix for suffix in "abcdefgk"] + [
        "house_typee_v%02d" % x for x in (1, 3, 4, 6, 10, 14)
    ]
    spare = [
        i
        for i, s in enumerate(original_names)
        if i not in used and "__state_" in names.get(s, "")
    ]
    slots = (homes + spare)[: len(variants)]
    assert len(slots) == len(variants)
    for i, name in zip(slots, variants):
        bind(i, name)
    counts = Counter()
    for positions, words in placements:
        match = np.isin(words >> 13, homes) & ((words & 1) == 0)
        for at in positions[match]:
            assert struct.unpack_from("<I", raw, at)[0] & 8191 == 752
            matrix = raw[at + 4 : at + 52]
            choice = int.from_bytes(
                hashlib.sha256(matrix).digest()[:4], "little"
            ) % len(slots)
            struct.pack_into("<I", raw, at, (slots[choice] << 13) | 752)
            counts[variants[choice]] += 1
    assert sum(counts.values()) == 3851 and len(counts) == len(variants)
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
    changes = {road: asphalt(template)}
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
    assert len(changes) == 2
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
    path = dict(material.read(1)[0]["Textures"])["OARTexture0"][0]
    assert path.endswith(".png") and path.startswith("GameData:/Assets/")
    return "pc\\texture\\" + path[10:-4].replace("/", "\\").lower() + ".tgv"
