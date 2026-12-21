"""Campaign game-design records, area meshes and briefing media."""

import hashlib
import json
import struct
import subprocess
from uuid import NAMESPACE_URL, uuid5

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from scenario_io import Scenario, read_areas
from formats import dictionary, extend_dictionary
from ndf_source import Builder
from regions import main, preview, routes, sh, SITES
from project import template, shape
from relief import SEA, surface


def ints(*v):
    return struct.pack("<" + "I" * len(v), *v)


def localisation(data, names, chinese):
    existing = dictionary(data)
    values = {k: labels[int(chinese)].encode("utf-16-le") for k, labels in names.items()}
    added = {k: v for k, v in values.items() if k not in existing}
    replaced = {k: v for k, v in values.items() if k in existing}
    assert len(added) == 13 and len(replaced) == 40
    result = extend_dictionary(data, added, replaced)
    assert dictionary(result) == {**existing, **values}
    return result


def area_mesh(poly, sample):
    # Fill, picking contour and border strips have independent index ranges.
    vertices, triangles = [], []

    def add(points, weight):
        vertices.extend([x, y, SEA, 7450, weight] for x, y in points)

    # Bound triangle diameters for picking, and sample the interior relief.
    x0, y0, x1, y1 = poly.bounds
    step = 230400
    x, y = np.meshgrid(np.arange(x0, x1, step), np.arange(y0, y1, step))
    boxes = sh.box(x.ravel(), y.ravel(), x.ravel() + step, y.ravel() + step)
    pieces = sh.intersection(poly, boxes)
    cells = sh.get_parts(sh.constrained_delaunay_triangles(pieces))
    middle = len(cells) // 2
    groups = []
    for batch in [cells[:middle], cells[middle:]]:
        v, t = len(vertices), len(triangles)
        for cell in batch:
            i = len(vertices)
            add(list(sh.orient_polygons(cell, exterior_cw=True).exterior.coords)[:3], 1)
            triangles.append([i, i + 1, i + 2])
        groups.append((t, len(triangles) - t, v, len(vertices) - v))
    ring = sh.orient_polygons(main(poly)).exterior
    first = len(vertices)
    add(list(ring.coords)[:-1], 0)
    count = len(vertices) - first
    v, t = len(vertices), len(triangles)
    for face in sh.get_parts(sh.orient_polygons(poly)):
        if face.area < 1:
            continue
        for line in [face.exterior, *face.interiors]:
            pts = np.array(line.coords)
            diff = np.diff(pts, axis=0)
            normal = np.column_stack((-diff[:, 1], diff[:, 0]))
            normal /= np.maximum(1, np.linalg.norm(normal, axis=1, keepdims=True))
            mean = (normal + np.roll(normal, 1, axis=0)) * 0.5
            normal = mean / np.maximum(0.25, np.sum(mean * mean, axis=1, keepdims=True))
            i = len(vertices)
            add(pts + np.vstack([normal, normal[0]]) * 3225, 1)
            j = len(vertices)
            add(pts, 0)
            for k in range(len(pts) - 1):
                triangles.extend([[i + k, j + k + 1, i + k + 1], [i + k, j + k, j + k + 1]])
    assert len(vertices) < 65536
    vertices = np.asarray(vertices, "<f4")
    vertices[:, 2] = sample(vertices[:, :2])
    return (
        b"AREA"
        + ints(2, *groups[0], *groups[1])
        + b"AREA"
        + ints(t, len(triangles) - t, v, len(vertices) - v)
        + b"AREA"
        + ints(first, count)
        + b"AREA"
        + ints(len(vertices), len(triangles))
        + vertices.tobytes()
        + b"AREA"
        + np.array(triangles, "<u4").tobytes()
        + b"AREA"
        + ints(0)
        + b"AREAEND0"
    )


def drawing(part, rows, zones, sample):
    areas = read_areas(part)[3]
    end = part.index(b"AREAEND0") + 8
    out = bytearray(part[:end])
    assert struct.unpack_from("<I", out, 28)[0] == len(areas)
    struct.pack_into("<I", out, 28, len(zones) + 1)
    for i, (title, poly) in enumerate(zones.items(), 1):
        row = rows[title]
        if i < len(areas):
            name = areas[i]["name"].encode()
        else:
            name = ("zone_{" + str(uuid5(NAMESPACE_URL, "CampDyn_UB/" + row["id"])) + "}").encode()
        height = sample(row["center"])[0]
        out.extend(b"AREA" + ints(2, i, len(name)) + name + bytes(-len(name) % 4))
        out.extend(b"AREA" + struct.pack("<3f", *row["center"], height))
        # Long straight boundaries need intermediate samples to follow ridges.
        if row["terrain"] == "land":
            poly = sh.segmentize(poly, 60000)
        out.extend(area_mesh(poly, sample))
    struct.pack_into("<I", out, 8, len(out) - 12)
    assert len(read_areas(out)[3]) == len(zones) + 1
    return bytes(out)


ENGLISH = dict(
    zip(
        ("350100", "350200", "350300", "350400", "350500", "350600", "350700", "350800", "350900"),
        "Fuzhou Xiamen Putian Sanming Quanzhou Zhangzhou Nanping Longyan Ningde".split(),
    )
)
ENGLISH.update(BatanesSouth="Batan South", BatanesNorth="Batan North", Yaeyama="Iriomote-Ishigaki")
ENGLISH.update(GreenIsland="Green Island", Lanyu="Lanyu")


def strategic_plan():
    """Compile the checked template, without consuming arbitrary editor changes."""
    plan = template()
    titles = {r["id"]: ENGLISH.get(r["source"], r["source"]) for r in plan["zones"]}
    rows = {titles[r["id"]]: r for r in plan["zones"]}
    assert len(rows) == len(plan["zones"]) == 53
    zones = {name: shape(z["geometry"]) for name, z in rows.items()}
    paths = [(titles[r["a"]], titles[r["b"]], r["xy"], r["angle"]) for r in plan["links"]]
    facilities = [(s["kind"].title(), titles[s["zone"]], s["xy"]) for s in plan["sites"]]
    return rows, zones, paths, facilities


def opening(data, work, dev, extra_scenario, extra_dev, field):
    sample = surface(field)
    sc = Scenario(data)
    a = sc.ndf
    b = Builder(a)
    rows, zones, paths, facilities = strategic_plan()
    keys = {v.decode("utf-16-le"): k for k, v in dictionary(dev).items()}
    names = {}
    records = []
    slots = [i for i in range(146, 291) if a.cls(i) == a.cls(152)]
    assert len(slots) == 42
    # The two retired city IDs leave holes in the original donor sequence.
    # Keep all other tactical maps and localisation keys attached to their IDs.
    for title, oid in [("Sanming", 212), ("Hualien", 275)]:
        i, j = int(rows[title]["id"][1:]) - 1, slots.index(oid)
        slots[i], slots[j] = slots[j], slots[i]
    # Preserve existing sector IDs and both starting keys. Use additional
    # known localisation pairs with their own tactical references for new land.
    other = Scenario(extra_scenario).ndf
    extra = {v.decode("utf-16-le"): k for k, v in dictionary(extra_dev).items()}
    donors = []
    # Some retail sectors (Qingdao and Jinan) share a tactical map.
    used_maps = {a.read(i)[0].get("MapGUID") for i in slots}
    for i in range(len(other.objects)):
        if other.cls(i) != a.cls(152):
            continue
        f = other.read(i)[0]
        if (f.get("IsTerre") and f.get("MapGUID") and f["MapGUID"] not in used_maps
                and f["SectorName"] not in keys):
            donors.append(f)
            used_maps.add(f["MapGUID"])
    for title, row in rows.items():
        j = int(row["id"][1:]) - 1
        sea = row["terrain"] == "sea"
        oid = slots[j] if j < len(slots) else 152
        if j < len(slots):
            fields, spans = a.read(oid)
            token = keys[fields["SectorName"]]
            raw = a.objects[oid][: spans["SectorName"][1] - a.object_offsets[oid]]
        else:
            assert not sea
            fields = donors[j - len(slots)]
            token = extra[fields["SectorName"]]
            label = fields["SectorName"].encode("utf-16-le")
            guid = uuid5(NAMESPACE_URL, "CampDyn_UB/sector/" + row["id"]).bytes_le
            raw = (
                ints(a.classes.index(a.cls(oid)), 5)
                + b.encode(b.string(fields["Name"]))
                + ints(6)
                + b.encode(b.string("Sector"))
                + ints(7)
                + b.encode((26, guid))
                + ints(12, 8, len(label))
                + label
            )
        label = title.removesuffix(" City")
        assert token not in names
        names[token] = (label, row["name"])
        raw += ints(13) + b.encode(b.string(fields["MapGUID"]))
        raw += ints(14, 3, 2 if sea else 1, 18 if sea else 15, 0) + b"\1"
        raw += ints(20 if row["side"] == "red" else 16, 0) + b"\1"
        if sea:
            raw += ints(19, 3, 1)
        if oid == 212:
            raw += ints(29, 0) + b"\1"
        records.append((oid, raw, [*row["center"], sample(row["center"])[0]], None))
    link_ids = iter(i for i in range(146, 291) if a.cls(i) == a.cls(166))
    for left, right, pos, rotation in paths:
        i = next(link_ids)
        raw = a.objects[i][:52] + a.objects[166][52:]
        records.append((i, raw, [*pos, sample(pos)[0]], rotation))
    # Air-only retail links. The last leg into Taipei already accepts aircraft.
    air = []
    corridor = ["Fuzhou", "North", "East", "New Taipei City"]
    assert a.read(164)[0]["Deplacement_Aerien"]
    for left, right in zip(corridor, corridor[1:]):
        (route,) = routes({k: zones[k] for k in (left, right)}, same_side=False)
        air.append(route)
        i = next(link_ids)
        raw = a.objects[i][:52] + a.objects[164][52:]
        records.append((i, raw, [*route[2], sample(route[2])[0]], route[3]))
    for (oid, _, _), (_, _, pos) in zip(SITES, facilities):
        records.append((oid, a.objects[oid], [*pos, sample(pos)[0]], None))
    size = len(records)
    b.add(
        a.cls(0),
        {"GameDesignItemList": (17, [b.ref(i + 1, a.cls(1)) for i in range(size)])},
    )
    for j, (oid, raw, pos, rotation) in enumerate(records):
        item = {"Position": (11, pos), "AddOn": b.ref(size + j + 1, a.cls(oid))}
        if rotation is not None:
            item["Rotation"] = (5, rotation)
        b.add(a.cls(1), item)
    b.objects.extend(row[1] for row in records)
    parts = [drawing(sc.parts[0], rows, zones, sample), b.emit(), sc.parts[2]]
    result = bytearray(data[:36] + b"".join(ints(len(p)) + p for p in parts))
    result[10:26] = hashlib.md5(result[:10] + result[28:]).digest()
    check = Scenario(bytes(result))
    for i in range(2 * size + 1):
        check.ndf.read(i)
    preview(zones, paths, facilities, work, rows)
    (work / "layout.json").write_text(
        json.dumps(dict(sectors=list(zones), paths=paths, air=air, sites=facilities), indent=2)
    )
    return bytes(result), names


def briefing(work):
    frame = Image.new("RGB", (1280, 960), "#0f202c")
    preview = Image.open(work / "preview.png").resize((1367, 960))
    frame.paste(preview, (500, 0))
    gradient = Image.linear_gradient("L").rotate(90).resize(frame.size)
    frame = Image.composite(
        frame,
        Image.new("RGB", frame.size, "#0f202c"),
        gradient.point(lambda x: max(0, min(160, 3 * (x - 107)))),
    )
    draw = ImageDraw.Draw(frame)

    def line(pos, text, size, color="white", regular=False):
        draw.text(
            pos,
            text,
            fill=color,
            font=ImageFont.truetype("arial.ttf" if regular else "arialbd.ttf", size),
        )

    line((57, 52), "STRATEGIC MAP     /     TAIWAN STRAIT", 23, "#96cad7")
    draw.rectangle((59, 110, 150, 116), fill="#e99a78")
    line((53, 146), "unfinished business", 78)
    line((59, 268), "RED   /   PLAYER", 24, "#ffb497")
    line((345, 268), "BLUE   /   COMPUTER", 24, "#8cd5ff")
    line((59, 315), "Mainland", 28, regular=True)
    line((345, 315), "Islands and sea", 28, regular=True)
    draw.rectangle((0, 450, 1280, 960), fill="#10232f")
    frame.save(work / "briefing.png")
    files = {}
    for suffix, codec in [("wmv", "wmv2"), ("webm", "libvpx")]:
        dest = work / ("ub." + suffix)
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-loop",
                "1",
                "-framerate",
                "12",
                "-i",
                str(work / "briefing.png"),
                "-t",
                "4",
                "-pix_fmt",
                "yuv420p",
                "-c:v",
                codec,
                "-b:v",
                "1600k",
                str(dest),
            ],
            check=True,
        )
        files["assets\\videos\\campagne\\ub." + suffix] = dest.read_bytes()
    return files
