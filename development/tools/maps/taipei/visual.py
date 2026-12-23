"""Map-local road and vegetation references for the Taipei skirmish."""

import hashlib
import json
import struct
from bake import OUT
from ndf_source import Builder
from scenario_io import Edat, Ndf
from formats import unpack_ndf, pack_ndf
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
            "Route_Bitume_Urbaine.png",
            "Route_Bitume_Urbaine_NM.png",
            "Route_Bitume_Urbaine_SC.png",
        ],
    ):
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


def paving(data):
    header = struct.unpack_from("<55I", data)
    assert data[:8] == b"MESHPCPC" and header[3] == len(data)
    assert hashlib.md5(memoryview(data)[32:]).digest() == data[16:32]
    # The converter creates a map-wide asphalt pass in addition to the
    # runway masks and real road ribbons. Keep the latter two submeshes.
    pos, size, count = header[28:31]
    assert count == 3 and size == 12
    spans = list(struct.iter_unpack("<2H", data[pos : pos + size]))
    assert spans == [(0, 447), (447, 1), (448, 29)], spans
    result = bytearray(data)
    struct.pack_into("<H", result, pos + 2, 0)
    m, old_size = header[19:21]
    material = road_material(data[m : m + old_size])
    print("Paving", len(material), old_size)
    assert len(material) <= old_size
    struct.pack_into("<I", result, 80, len(material))
    result[m : m + old_size] = material.ljust(old_size, b"\0")
    result[16:32] = hashlib.md5(memoryview(result)[32:]).digest()
    return bytes(result)


def forest(ed):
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
    assert raw[:4] == b"LBH0"
    table, length = struct.unpack_from("<II", raw, 76)
    changed = []
    for at in range(table, table + length, 64):
        original = raw[at + 3 : at + 3 + raw[at + 2]].decode("ascii")
        family = names.get(original.removesuffix("_procedural"))
        if family not in foliage:
            continue
        target = foliage[family]
        if original.endswith("_procedural"):
            target = (
                "foret_bambous_procedural"
                if family.startswith("Black_Poplar")
                else "foret_luxuriante_procedural"
            )
        entry = bytes([len(target)]) + target.encode("ascii") + b"\0"
        raw[at + 2 : at + 64] = entry.ljust(62, b"\xcd")
        changed.append([original, family, target])
    assert len(changed) == 14
    (OUT / "vegetation.json").write_text(json.dumps(changed, indent=2))
    return bytes(raw)


def minimap(ed, path):
    # Outside the rectangular world the UI repeats the outermost texel.
    changes = {}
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
    assert len(changes) == 1
    ed.write(path, changes)


def apply(source, path):
    ed = Edat(source)
    changes = build_pages(ed)
    key = r"output\staticstickers_v02.spkpc"
    changes[key] = paving(ed.get(key))
    changes[r"output\save.boobspc"] = forest(ed)
    ed.write(path, changes)
    current = Edat(path)
    for k in ed.entries:
        assert current.get(k) == (changes[k] if k in changes else ed.get(k)), k
