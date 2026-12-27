"""Build UB's strategic battle previews from the actual exported tactical scenes."""

import hashlib
import io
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
    scale = SIZE / max(size)
    w, h = (round(d * scale) for d in size)
    left, top = (SIZE - w) // 2, (SIZE - h) // 2

    def pixel(xy):
        return (round(left + xy[0] * scale), round(top + xy[1] * scale))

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
        drawing.append(([pixel(v) for v in ring], center, title, spec["points"]))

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


def render(uid, layout):
    (left, top, w, h), drawing = layout
    base = Image.open(io.BytesIO(t.preview(uid))).convert("RGB")
    image = Image.new("RGB", (SIZE, SIZE), "#101719")
    image.paste(base.resize((w, h), Image.Resampling.LANCZOS), (left, top))
    pen = ImageDraw.Draw(image, "RGBA")
    for ring, _, _, _ in drawing:
        pen.polygon(ring, fill=(236, 241, 235, 62))
        pen.line(ring + ring[:1], fill=(10, 18, 23, 150), width=6, joint="curve")
        pen.line(ring + ring[:1], fill="#f6f5e9", width=3, joint="curve")
    for _, (x, y), title, points in drawing:
        for label, dy, height in [
            (f"+{points}", -17, 25),
            (title, 15 if points else 0, 25),
        ]:
            if not points and dy < 0:
                continue
            while True:
                font = ImageFont.truetype("msyhbd.ttc", height)
                if pen.textlength(label, font=font) <= 132 or height <= 14:
                    break
                height -= 1
            pen.text(
                (x, y + dy),
                label,
                font=font,
                anchor="mm",
                fill="white",
                stroke_width=2,
                stroke_fill="#101a20",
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
        files = {
            k: old.get(k) for k in old.entries if not k.startswith(shop_art.PREVIEW_DIR)
        }
        for name, _, uid, visual in screens.values():
            files[resource(name)] = render(uid, visual)
        ub.create(path, files, path)
        packs = {k: outer.get(k) for k in outer.entries}
        packs[shop_art.PACK] = path.read_bytes()
        ub.create(archive, packs, archive)
    ss.patch(tier / "NDF_Win.dat", {key: script})


def verify(tier, plan, data, *, redraw=False):
    screens = screenshots(plan, data)
    b = ub.editor(shop_art.inspect(tier)[1])
    a = b.template
    entries = a.read(root(a))[0]["ScreenshotDefinitions"]
    assert len(entries) == len(screens) and set(dict(entries)) == set(screens)
    pack = ub.Edat(t.Buffer(ub.Edat(tier / "ZZ_4.dat").get(shop_art.PACK)))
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
