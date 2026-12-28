"""Build UB's strategic battle previews from the actual exported tactical scenes."""

import hashlib
import math
import struct
import sys
import tempfile
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import business as ub
from opening import engine_xy
import project
import shop_art
import tactical as t
import terrain
from scenario_io import Scenario, read_areas

sys.path.insert(0, str(ub.ROOT / "development/tools/localization"))
from campaign_terms import sector

SIZE = 1024
DEFINITION = "TTacticalScreenshotDefinition"
ZONE = "TTacticalScreenshotZone"
TEXTURE = "TUIResourceTexture"
PREFIX = "GameData:/Assets/2D/Interface/UseStrategic/TacticalMapScreenshots/UB/"
CLUSTER = r"pc\ndf\patchable\scenario\campdyn_ub\scenarioalternative1\clustermap.ndfbin"
PACK_NAME = "Pack/CampDyn_UB/NdfScriptingTexturePack_CampDyn.ppk"
DONOR_NAME = PACK_NAME.replace(ub.NEW, ub.OLD)
PACK = "pc\\texture\\" + PACK_NAME.replace("/", "\\").lower()
CORRIDORS = dict(
    ground="HasReinforcementLocation",
    sea="HasMaritimeCorridor",
    air="HasAerialCorridor",
)


def resource(name):
    return (
        name.replace("GameData:/", "pc/texture/")
        .replace("/", "\\")
        .lower()
        .removesuffix(".png")
        + ".tgv"
    )


def layout(plan, z, scene):
    battle = z["battle"]
    size = t.dimensions(t.maps()[battle["map"]]["root"])
    w, h = SIZE, SIZE if size[0] == size[1] else 952
    left, top = (SIZE - w) // 2, (SIZE - h) // 2

    def pixel(xy):
        return (round(left + xy[0] * w / size[0]), round(top + xy[1] * h / size[1]))

    links = project.battle_links(plan, z["id"])
    names = {s["id"]: sector(s["name"]) for s in plan["zones"]}
    zones = []
    drawing = []
    for area, spec in zip(read_areas(scene.parts[0])[1], battle["areas"], strict=True):
        i = area["id"]
        assert i == len(zones)
        start, count = area["border_vertices"]
        ring = [v[:2] for v in area["vertices"][start : start + count]]
        for xy, uv in zip(ring, spec["polygon"], strict=True):
            assert all(
                abs(x / span * 10000 - u) < 0.01 for x, span, u in zip(xy, size, uv)
            )
        center = pixel(area["attachment"])
        row = dict(PosOnScreenshot=list(center))
        if i:
            row["Id"] = i
        if spec["points"]:
            row["GeneratedCommandPoints"] = spec["points"]
        kinds = {s["kind"] for s in battle["spawns"] if s["area"] == spec["id"]}
        title = spec["name"]
        if spec["link"]:
            index, other = links[spec["link"]]
            row["RoadLink"] = f"Link_{index}"
            title = names[other]
        elif "alamo" in kinds:
            row.update(RoadLink="Alamo", AlamoPriority=1)
        row.update({flag: True for kind, flag in CORRIDORS.items() if kind in kinds})
        zones.append(row)
        arrows = tuple(
            k for k in ("air", "ground", "sea") if k in kinds and spec["link"]
        )
        angle = next(
            (
                s["angle"]
                for s in battle["spawns"]
                if s["area"] == spec["id"] and s["kind"] == "air"
            ),
            0,
        )
        drawing.append(
            ([pixel(v) for v in ring], center, title, spec["points"], arrows, angle)
        )

    # Independently match the actual addons to command polygons by position.
    db = scene.ndf
    expected = [{} for _ in zones]
    shapes = [project.sh.Polygon(spec["polygon"]) for spec in battle["areas"]]
    for ref in db.read(0)[0]["GameDesignItemList"]:
        item = db.read(ref["ref"])[0]
        idx = item["AddOn"]["ref"]
        kind = db.cls(idx).removeprefix("TGameDesignAddOn_")
        value = db.read(idx)[0]
        pos = project.sh.Point([x / d * 10000 for x, d in zip(item["Position"], size)])
        (target,) = [r for r, shape in zip(expected, shapes) if shape.covers(pos)]
        if "RenfortName" in value:
            assert "RoadLink" not in target
            target["RoadLink"] = value["RenfortName"]
        elif kind == "CommandPoints" and value.get("Points"):
            target["GeneratedCommandPoints"] = value["Points"]
        elif t.SPAWNS.get(kind) in CORRIDORS:
            target[CORRIDORS[t.SPAWNS[kind]]] = True
    for row, actual in zip(zones, expected):
        assert actual == {
            k: v
            for k, v in row.items()
            if k not in ("Id", "PosOnScreenshot", "AlamoPriority")
        }, z["name"]
    return zones, ((left, top, w, h), drawing)


def corridors(pen, ring, center, kinds, angle):
    """Native solid air / dashed surface arrows on the approach to a road link."""
    x, y = center
    dx, dy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    half_x = max(a for a, b in ring) - x
    half_y = max(b for a, b in ring) - y
    side = min(half_x / max(abs(dx), 0.001), half_y / max(abs(dy), 0.001))
    for offset, kind in zip((-15, 15), kinds):

        def point(d, lateral=0):
            return round(x - (side + d) * dx - (offset + lateral) * dy), round(
                y - (side + d) * dy + (offset + lateral) * dx
            )

        length = next(
            (n for n in range(80, 13, -1) if all(8 <= v <= SIZE - 8 for v in point(n))),
            14,
        )
        if kind == "air":
            pen.line([point(length), point(3)], "white", 3)
        else:
            for d in range(3, length, 9):
                pen.line([point(d), point(min(d + 5, length))], "white", 4)
        pen.polygon([point(-9), point(4, -5), point(4, 5)], "white")
        name = {"air": "Air", "ground": "Land", "sea": "Sea"}[kind]
        label = Image.new("RGBA", (36, 16))
        ImageDraw.Draw(label).text(
            (18, 8),
            name,
            font=ImageFont.truetype("arialbd.ttf", 12),
            anchor="mm",
            fill="white",
        )
        rot = label.rotate(
            -(angle + 90) % 180 - 90, expand=True, resample=Image.Resampling.BICUBIC
        )
        alpha = rot.getchannel("A")
        x0, y0, x1, y1 = alpha.getbbox()
        for dist in range(max(12, length - 14), -6, -1):
            u, v = point(dist, -12 if offset < 0 else 12)
            left, top = u - rot.width // 2, v - rot.height // 2
            if (
                left + x0 >= 2
                and left + x1 < SIZE - 2
                and top + y0 >= 2
                and top + y1 < SIZE - 2
            ):
                pen.bitmap((left, top), alpha, fill="white")
                break


def annotation(ring, center, title):
    # PosOnScreenshot anchors the TOP of the 80x48 live flag, not its centre.
    x, y = center
    width = min(x - min(a for a, b in ring), max(a for a, b in ring) - x) * 2
    top = min(b for a, b in ring)
    size = next(
        n
        for n in range(22, 11, -1)
        if ImageFont.truetype("msyhbd.ttc", n).getlength(title) <= width - 10
    )
    return top + (y - top) // 2, size


def render(uid, layout):
    from battle_surface import overview

    (left, top, w, h), drawing = layout
    image = Image.new("RGB", (SIZE, SIZE), "black")
    image.paste(overview(uid, w, h), (left, top))
    pen = ImageDraw.Draw(image, "RGBA")
    for ring, center, _, _, kinds, angle in drawing:
        pen.polygon(ring, fill=(234, 225, 220, 85))
        pen.line(ring + ring[:1], fill=(255, 250, 244, 215), width=2, joint="curve")
        if kinds:
            corridors(pen, ring, center, kinds, angle)
    for ring, (x, y), title, points, _, _ in drawing:
        cy, size = annotation(ring, (x, y), title)
        if points:
            score = ImageFont.truetype("arialbd.ttf", 21)
            pen.text(
                (x - 10, cy - 13), f"+{points}", anchor="mm", font=score, fill="white"
            )
            cx = x + 15
            pen.ellipse((cx - 8, cy - 21, cx + 8, cy - 5), outline="white", width=2)
            star = [
                (
                    cx + math.sin(a * math.pi / 5) * r,
                    cy - 13 - math.cos(a * math.pi / 5) * r,
                )
                for a, r in enumerate([6, 2.8] * 5)
            ]
            pen.polygon(star, fill="white")
        font = ImageFont.truetype("msyhbd.ttc", size)
        box = font.getbbox(title, anchor="mm")
        pos = x, cy + (12 if points else 0) - (box[1] + box[3]) // 2
        assert pos[1] + box[3] < y, (title, box, cy, y)
        pen.text(
            pos,
            title,
            font=font,
            anchor="mm",
            fill="white",
            stroke_width=1,
            stroke_fill=(44, 42, 36, 80),
        )
    header = struct.pack("<6I2H4s", 2, 1, SIZE, SIZE, SIZE, SIZE, 1, 4, b"DXT1")
    return terrain.tgv(header + bytes(16), [terrain.bc1(image)])


def screenshots(plan, data):
    from battle_export import path

    result = {}
    # The native map keys are strategic AREA ids. Slot zero is the map boundary.
    (key,) = [
        k for k in data.entries if k.endswith(r"\campdyn_ub\leveldesign.scenario")
    ]
    areas = read_areas(Scenario(data.get(key)).parts[0])[3]
    assert areas[0]["id"] == 0
    for area, z in zip(areas[1:], plan["zones"], strict=True):
        n = area["id"]
        assert n > 0 and n not in result
        assert all(
            abs(x - y) < 1 for x, y in zip(area["attachment"], engine_xy(z["center"]))
        )
        if not z.get("battle"):
            continue
        scene = Scenario(
            data.get("map\\scenario\\" + path(z).lower() + "\\leveldesign.scenario")
        )
        rows, visual = layout(plan, z, scene)
        result[n] = (PREFIX + path(z) + ".png", rows, z["battle"]["map"], visual)
    return result


def root(db):
    (i,) = [i for i in range(len(db.objects)) if db.cls(i) == DEFINITION + "List"]
    return i


def bind(raw, screens):
    b = ub.editor(raw)
    a = b.template
    parent = root(a)
    # Retain existing indices, including TOPO references. Only the screenshot
    # list owns these definitions and their private texture and zone objects.
    defs = [ref["ref"] for _, ref in a.read(parent)[0]["ScreenshotDefinitions"]]
    textures = [a.read(i)[0]["Texture"]["ref"] for i in defs]
    zones = [r["ref"] for i in defs for r in a.read(i)[0].get("ZoneList", [])]
    owned = set(defs + textures + zones)
    assert len(owned) == len(defs + textures + zones)
    pool = {DEFINITION: iter(defs), TEXTURE: iter(textures), ZONE: iter(zones)}

    def put(cls, **fields):
        i = next(pool[cls], None)
        new = b.add(cls, fields)
        if i is None:
            i = new
            if cls != ZONE:
                b.topos.append(i)
        else:
            assert a.cls(i) == cls
            b.objects[i] = b.objects.pop()
        return b.ref(i, cls)

    refs = []
    for n, (name, rows, _, _) in screens.items():
        texture = put(
            TEXTURE, UsefulnessMask=(3, 67125248), FileName=b.string(name, 28)
        )
        areas = []
        for row in rows:
            fields = {}
            for key, v in row.items():
                if key == "RoadLink":
                    fields[key] = b.string(v)
                else:
                    kind = {"PosOnScreenshot": 31, "Id": 3}.get(
                        key, 0 if isinstance(v, bool) else 2
                    )
                    fields[key] = (kind, v)
            areas.append(put(ZONE, **fields))
        ref = put(DEFINITION, Texture=texture, ZoneList=(17, areas))
        refs.append(b.encode((2, n)) + b.encode(ref))
    mapping = ub.integer(18, len(refs)) + b"".join(refs)
    b.objects[parent] = ub.edit(b, parent, {"ScreenshotDefinitions": mapping})
    packed = ub.emit(b)
    updated = ub.editor(packed).template
    assert all(
        i == parent or i in owned or updated.objects[i] == obj
        for i, obj in enumerate(a.objects)
    )
    return packed


def texture_loader(db):
    # The game resolves local texture references using the pack assigned to
    # the declaring NDF. A file in commoninterface alone has no dimensions here.
    source = "Scenario/" + ub.NEW + "/NdfScripting.NdfBin"
    (i,) = [
        i
        for i in range(len(db.objects))
        if db.cls(i) == "TResourceDescriptorTexturePack"
        and source in db.read(i)[0].get("FillResourceListFileNames", [])
    ]
    assert db.read(i)[0]["LoadResourceAtRegister"]
    return i


def cluster(raw):
    b = ub.editor(raw)
    i = texture_loader(b.template)
    name = b.template.read(i)[0]["PackName"]
    if name == PACK_NAME:
        return raw
    assert name == DONOR_NAME
    b.objects[i] = ub.edit(b, i, {"PackName": shop_art.tp.string(b, PACK_NAME, 28)})
    return ub.emit(b)


def build(tier, plan):
    import sync_strategy as ss

    screens = screenshots(plan, ub.Edat(tier / "DataMap.dat"))
    key, raw = shop_art.inspect(tier)
    script = bind(raw, screens)
    archive = tier / "ZZ_4.dat"
    outer = ub.Edat(archive)
    with tempfile.TemporaryDirectory(dir=ub.WORK) as tmp:
        path = Path(tmp) / "interface.ppk"
        path.write_bytes(
            outer.get(shop_art.PACK)
            if shop_art.PACK in outer.entries
            else ub.Edat(shop_art.tp.ART).get(shop_art.PACK)
        )
        old = ub.Edat(path)
        shared = {
            k: old.get(k) for k in old.entries if not k.startswith(shop_art.PREVIEW_DIR)
        }
        packs = {k: outer.get(k) for k in outer.entries}
        if len(shared) != len(old.entries):
            ub.create(path, shared, path)
            packs[shop_art.PACK] = path.read_bytes()
        donor = PACK.replace(ub.NEW.lower(), ub.OLD.lower())
        path.write_bytes(ub.Edat(ub.PC / "48574/ZZ_4.dat").get(donor))
        base = ub.Edat(path)
        files = {
            k: base.get(k)
            for k in base.entries
            if "\\tacticalmapscreenshots\\" not in k
        }
        for name, _, uid, visual in screens.values():
            files[resource(name)] = render(uid, visual)
        ub.create(path, files, path)
        packs[PACK] = path.read_bytes()
        ub.create(archive, packs, archive)
    ndf = tier / "NDF_Win.dat"
    ss.patch(ndf, {key: script, CLUSTER: cluster(ub.Edat(ndf).get(CLUSTER))})


def verify(tier, plan, data, *, redraw=False):
    screens = screenshots(plan, data)
    b = ub.editor(shop_art.inspect(tier)[1])
    a = b.template
    entries = a.read(root(a))[0]["ScreenshotDefinitions"]
    assert len(entries) == len(screens) and set(dict(entries)) == set(screens)
    db = ub.editor(ub.Edat(tier / "NDF_Win.dat").get(CLUSTER)).template
    loader = db.read(texture_loader(db))[0]
    assert loader["PackName"] == PACK_NAME
    pack_key = "pc\\texture\\" + loader["PackName"].replace("/", "\\").lower()
    pack = ub.Edat(t.Buffer(ub.Edat(tier / "ZZ_4.dat").get(pack_key)))
    assets = {k for k in pack.entries if k.startswith(shop_art.PREVIEW_DIR)}
    for n, ref in entries:
        name, rows, uid, visual = screens[n]
        definition = a.read(ref["ref"])[0]
        texture = definition["Texture"]["ref"]
        assert texture in b.topos and ref["ref"] in b.topos
        assert a.read(texture)[0] == {"FileName": name, "UsefulnessMask": 67125248}
        assert [a.read(r["ref"])[0] for r in definition["ZoneList"]] == rows, n
        assets.remove(resource(name))
        raw = pack.get(resource(name))
        assert raw[28:32] == b"DXT1" and raw[56:60] == b"ZIPO"
        pixels = zlib.decompress(raw[64:])
        assert (
            len(pixels) == SIZE * SIZE // 2
            and hashlib.md5(pixels).digest() == raw[32:48]
        )
        if redraw:
            assert render(uid, visual) == raw, n
    assert not assets
    print(
        "Battle previews",
        len(entries),
        "zones",
        sum(len(v[1]) for v in screens.values()),
    )
