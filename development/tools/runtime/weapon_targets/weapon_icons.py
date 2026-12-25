"""Attach separate weapon sprites without editing any shared retail texture or changing gameplay."""

from collections import defaultdict
import csv
import hashlib
import re
import struct
import zlib

from PIL import Image, ImageDraw
from awacs.build_data import body
from fpv.build_data import Edat
from formats import dictionary
from equipment_polish.build_data import texture_entry
from weapon_targets.aps import APSEditor
from weapon_targets.weapon_art import draw
from weapon_targets.wz8 import INTERFACE, ICONS

BASE = "GameData:/Assets/2D/Interface/Common/InterfaceWeaponsTexture/"
FIELD = "InterfaceWeaponTexture"
FIRST_MOD = 126019  # First non-retail ID for this build (see awacs/graph_import.py).
# These private copies only change mechanics of their matching retail weapon.
KEEP = {"M39", "AIM-9M", "R-77 Vympel", "DEPRECATED"}
# Earlier AWACS and EW alternate ammo banks contain copies of retail ammo too.
EARLY = {"12.7 mm RWS", "7.62 mm Coax", "Smoke", "PL-10", "PL-15", "FPV", "radar"}
GUN = {
    "Type-100 SCV": "SCV30",
    "ZBD-04A": "ZBD30",
    "ZBL-09": "ZBL30",
    "ZBL-09 CMD": "ZBL30",
    "Z-20 AT": "Z20-30",
}


def filename(key):
    # EDAT uses a compressed radix index. The last leaf belongs to the zt3a prefix.
    return BASE + "ZT3AZZZ_RD_" + re.sub("[^A-Za-z0-9]+", "_", key) + ".png"


def names(stage):
    loc = Edat(stage / "ZZ_Win.dat")
    tokens = dictionary(loc.get(r"pc\localisation\dev\localisation\unites.dic"))
    return {k.hex(): v.decode("utf-16le").strip() for k, v in tokens.items()}


def mounted(d, unit):
    m = dict(d.read(unit)["Modules"])
    if "WeaponManager" in m:
        for t in d.read(body(d, m["WeaponManager"])).get("TurretDescriptorList", []):
            for w in d.read(t["ref"]).get("MountedWeaponDescriptorList", []):
                yield d.read(w["ref"])["Ammunition"]["ref"]


def bindings(d, r, stage):
    strings = names(stage)
    by_gun = {}
    for c in r["china"]["cards"]:
        for item in c.get("equipment", []):
            if item["label"] == "30mm":
                by_gun[item["ammo"]] = GUN[c["name"]]
            elif c["id"] == "L_9ac3e3ab03f0_link" and item["slot"] == 0:
                # The cruise variant keeps its own silhouette after removal
                # of the LINK suffix shared with the launcher name.
                by_gun[item["ammo"]] = "PHL-16 LINK"
    from weapon_targets.weapon_art import BLUE_STORES
    blue = {a['ammo']:a['source'] for c in r.get('strait',{}).get('cards',[]) for a in c['equipment']}
    result = {}
    for aid in range(FIRST_MOD, len(d.o)):
        if d.cls(aid) != "TAmmunition":
            continue
        a = d.read(aid)
        name = strings.get(a.get("Name"))
        if aid == r["smoke_stock"]["ammo"] or aid == r["china"]["evac_reserve"]["ammo"]:
            continue  # invisible stock counters, never weapons
        if name in KEEP or (aid < 133416 and name not in EARLY):
            continue
        if aid in blue:
            if name not in BLUE_STORES or FIELD not in a:
                raise ValueError(('Missing US/TW weapon profile',aid,name))
            result[aid]=BLUE_STORES[name]
            continue
        key = r.get('ground055',{}).get('icon_keys',{}).get(str(aid),by_gun.get(aid, name))
        key = {"SMOKE": "Smoke", "HJ": "HJ-10", "Cannon": "Z20-30", "Autocannon": "ZBD30",
               "CJ-100 LINK": "CJ-100", "HQ-17A": "HQ-17",
               "Twin 35 AB": "Twin 35", "625E AB": "625E GUN"}.get(key,key)
        if not key or FIELD not in a:
            raise ValueError((aid, name))
        result[aid] = key
    return result


def apply(packed, r, stage):
    e = APSEditor(packed)
    refs = {}
    target = bindings(e.db, r, stage)
    for aid, key in sorted(target.items()):
        if key not in refs:
            src = e.db.read(aid)[FIELD]["ref"]
            assert e.db.cls(src) == "TUIResourceTexture"
            tex = e.clone(src, "weapon-icons/v1/" + key)
            e.patch(tex, FileName=filename(key))
            refs[key] = tex
        e.patch(aid, InterfaceWeaponTexture=e.ref(refs[key]))
    assert len({filename(k).lower() for k in refs}) == len(refs)
    r["weapon_icons"] = dict(textures=refs, ammo_count=len(target))
    return e.finish()


def encode(template, img):
    assert template[28:40] == b"A8R8G8B8_LIN"
    assert struct.unpack_from("<4I2H", template, 8) == (132, 50, 132, 50, 1, 12)
    # Retail ZIPO blocks are zlib streams without the Adler-32 trailer.
    pixels = img.convert("RGBA").tobytes("raw", "BGRA")
    encoder = zlib.compressobj(9)
    stream = encoder.compress(pixels) + encoder.flush(zlib.Z_SYNC_FLUSH)
    data = b"ZIPO" + struct.pack("<I", len(pixels)) + stream
    return (
        template[:56] + struct.pack("<II", 64, len(data)) + data + bytes(-len(data) % 4)
    )


def decode(raw):
    assert raw[28:40] == b"A8R8G8B8_LIN" and raw[64:68] == b"ZIPO"
    offset, size = struct.unpack_from("<II", raw, 56)
    assert offset == 64 and raw[64 + size :] == bytes(-size % 4)
    stream = raw[72 : 64 + size]
    assert stream.endswith(bytes.fromhex("0000ffff"))
    pixels = zlib.decompressobj().decompress(stream)
    assert len(pixels) == 132 * 50 * 4 == struct.unpack_from("<I", raw, 68)[0]
    img = Image.frombytes("RGBA", (132, 50), pixels, "raw", "BGRA")
    assert img.getchannel("A").getextrema() == (255, 255)
    return img.convert("L")


def pack(path, keys):
    old = Edat(path)
    folder = texture_entry(filename("x")).rpartition("\\")[0]
    template = max(k for k in old.entries if k.rpartition("\\")[0] == folder)
    original = old.get(template)
    images = {texture_entry(filename(k)): encode(original, draw(k)) for k in keys}
    assert len(images) == len(keys)
    old.add_siblings(path, template, images)
    new = Edat(path)
    assert new.entries.keys() == old.entries.keys() | images.keys()
    assert all(new.get(k) == old.get(k) for k in old.entries)


def verify(packed, actual, r, stage):
    old = APSEditor(packed).db
    d = APSEditor(actual).db
    refs = r["weapon_icons"]["textures"]
    expected = bindings(old, r, stage)
    changed = {i for i in range(len(old.o)) if old.o[i] != d.o[i]}
    assert changed == set(expected) and len(changed) == r["weapon_icons"]["ammo_count"]
    assert set(refs) == set(expected.values())
    assert sorted(refs.values()) == list(range(len(old.o), len(d.o)))
    layout = stage / "c625/cards.ppk"
    assert layout.read_bytes() == Edat(stage / "c625" / INTERFACE).get(ICONS)
    packfile = Edat(layout)
    folder = stage.parent / "weapon-icons"
    folder.mkdir(exist_ok=True)
    sprites = {}
    for k, tex in sorted(refs.items()):
        assert d.cls(tex) == "TUIResourceTexture" and d.read(tex)[
            "FileName"
        ] == filename(k)
        raw = packfile.get(texture_entry(filename(k)))
        spr = decode(raw)
        assert spr.tobytes() == draw(k).tobytes(), k
        assert spr.getextrema() == (0, 255) and all(
            spr.point(lambda v: 255 if v > 64 else 0).getbbox()
        ), k
        sprites[k] = spr
    assert len(
        {hashlib.sha256(img.tobytes()).digest() for img in sprites.values()}
    ) == len(sprites)
    used = defaultdict(set)
    for i in range(len(d.o)):
        if d.cls(i) == "TUniteAuSolDescriptor":
            for aid in mounted(d, i):
                used[aid].add(d.read(i).get("ClassNameForDebug", str(i)))
    with (folder / "bindings.csv").open("w", encoding="utf-8-sig", newline="") as f:
        out = csv.writer(f)
        out.writerow(["弹药ID", "剪影", "原图", "新图", "菜单可见", "挂载单位"])
        for aid, key in sorted(expected.items()):
            a = old.read(aid)
            src = old.read(a[FIELD]["ref"])
            assert d.read(aid) == dict(a, InterfaceWeaponTexture={"ref": refs[key]})
            assert d.read(refs[key]) == dict(src, FileName=filename(key))
            out.writerow(
                [
                    aid,
                    key,
                    src["FileName"].split("/")[-1],
                    filename(key).split("/")[-1],
                    a.get("AffichageMenu", True),
                    " / ".join(sorted(used[aid])),
                ]
            )
    for c in r["china"]["cards"]:
        for aid in mounted(d, c["unit"]):
            if aid not in expected and d.read(aid).get("AffichageMenu", True):
                # Genuine shared retail weapons retain their original, matching artwork.
                allowed = {91432, 93496}
                if c["name"] == "CH-901":
                    allowed.add(81287)  # shared retail PKT
                if c.get("hull") in {"D055", "D052D", "D052DL", "D052C", "F054A", "F054B", "C056A"}:
                    allowed.update((89763, 89764, 89765, 89777, 89778))
                assert aid in allowed, (c["name"], aid)
    gallery(folder, sprites)
    print(
        "PASS weapon icons:", len(refs), "sprites,", len(changed), "ammunition records"
    )
    return changed


def gallery(folder, sprites):
    from weapon_targets.weapon_art import MISSILES

    for stem, keys, cols in [
        ("weapons", sorted(sprites), 6),
        (
            "missiles",
            [k for k in MISSILES if k in sprites and k not in ("FAB 500", "CLU", "LGB")]
            + ["HJ-12", "HN-6"],
            4,
        ),
    ]:
        sheet = Image.new(
            "RGB", (cols * 148, 76 * ((len(keys) + cols - 1) // cols) + 6), "#1c2b38"
        )
        g = ImageDraw.Draw(sheet)
        for j, key in enumerate(keys):
            x, y = 8 + j % cols * 148, 7 + j // cols * 76
            sheet.paste(sprites[key], (x, y))
            g.text((x + 2, y + 52), key, fill="#eef5f7")
        sheet.save(folder / (stem + ".png"))
