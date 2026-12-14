"""Campaign game-design records, area meshes and briefing media."""

import hashlib
import json
import struct
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from scenario_io import Scenario, read_areas
from formats import dictionary, extend_dictionary
from ndf_source import Builder
from regions import RED, geography, main, center, routes, preview, sh

# Dummy game infrastructure. Offsets are relative to each region's inscribed circle.
SITES = [
    (202, "Port", "Fujian"),
    (163, "Airport", "Guangdong"),
    (268, "Port", "Kaohsiung City"),
    (175, "Airport", "Hualien"),
]


def ints(*v):
    return struct.pack("<" + "I" * len(v), *v)


def localisation(data, values):
    assert values.keys() <= dictionary(data).keys()
    return extend_dictionary(data, {}, values)


def area_mesh(poly, height):
    # Fill, picking contour and border strips have independent index ranges.
    vertices, triangles = [], []

    def add(points, weight):
        vertices.extend([x, y, height, 7450, weight] for x, y in points)

    cells = sh.get_parts(sh.constrained_delaunay_triangles(poly))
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
            add(pts + np.vstack([normal, normal[0]]) * 2150, 1)
            j = len(vertices)
            add(pts, 0)
            for k in range(len(pts) - 1):
                triangles.extend([[i + k, j + k + 1, i + k + 1], [i + k, j + k, j + k + 1]])
    assert len(vertices) < 65536
    return (
        b"AREA"
        + ints(2, *groups[0], *groups[1])
        + b"AREA"
        + ints(t, len(triangles) - t, v, len(vertices) - v)
        + b"AREA"
        + ints(first, count)
        + b"AREA"
        + ints(len(vertices), len(triangles))
        + np.array(vertices, "<f4").tobytes()
        + b"AREA"
        + np.array(triangles, "<u4").tobytes()
        + b"AREA"
        + ints(0)
        + b"AREAEND0"
    )


def drawing(part, zones):
    areas = read_areas(part)[3]
    end = part.index(b"AREAEND0") + 8
    out = bytearray(part[:end])
    assert len(areas) == len(zones) + 1
    for i, (area, poly) in enumerate(zip(areas[1:], zones.values()), 1):
        name = area["name"].encode()
        height = 9100 if i <= 27 else 6450
        out.extend(b"AREA" + ints(2, i, len(name)) + name + bytes(-len(name) % 4))
        out.extend(b"AREA" + struct.pack("<3f", *center(poly), height))
        out.extend(area_mesh(poly, height))
    struct.pack_into("<I", out, 8, len(out) - 12)
    assert len(read_areas(out)[3]) == 43
    return bytes(out)


def opening(data, work, dev):
    sc = Scenario(data)
    a = sc.ndf
    b = Builder(a)
    zones = geography()
    land = dict(list(zones.items())[:27])
    paths = routes(land)
    keys = {v.decode("utf-16-le"): k for k, v in dictionary(dev).items()}
    names = {}
    records = []
    slots = [i for i in range(146, 291) if a.cls(i) == a.cls(152)]
    assert len(slots) == len(zones)
    for title, oid in [("Fujian", 212), ("Hualien", 275)]:
        i, j = list(zones).index(title), slots.index(oid)
        slots[i], slots[j] = slots[j], slots[i]
    for oid, (title, poly) in zip(slots, zones.items()):
        fields, spans = a.read(oid)
        label = title if title in ("Hsinchu City", "Chiayi City") else title.removesuffix(" City")
        names[keys[fields["SectorName"]]] = label.encode("utf-16-le")
        # Preserve GUID and localisation key, discard old ownership and objectives.
        raw = a.objects[oid][: spans["SectorName"][1] - a.object_offsets[oid]]
        idx = a.strings.index(fields["MapGUID"])
        sea = title not in land
        raw += ints(13, 7, idx, 14, 3, 2 if sea else 1, 18 if sea else 15, 0) + b"\1"
        raw += ints(20 if title in RED else 16, 0) + b"\1"
        if sea:
            raw += ints(19, 3, 1)
        if oid == 212:
            raw += ints(29, 0) + b"\1"
        records.append((oid, raw, [*center(poly), 6450 if sea else 9100], None))
    link_ids = iter(i for i in range(146, 291) if a.cls(i) == a.cls(166))
    for left, right, pos, rotation in paths:
        i = next(link_ids)
        raw = a.objects[i][:52] + a.objects[166][52:]
        records.append((i, raw, [*pos, 9100], rotation))
    facilities = []
    for oid, kind, title in SITES:
        circle = sh.maximum_inscribed_circle(main(zones[title]), tolerance=200)
        x, y = circle.coords[0]
        pos = (x + circle.length * 0.6, y + circle.length * 0.38)
        if kind == "Port":
            coast = main(zones[title]).boundary.intersection(
                sh.union_all(list(zones.values())[27:]).boundary
            )
            inner = main(zones[title]).buffer(-14500)
            shore = sh.shortest_line(sh.Point(x, y), coast).coords[-1]
            pos = sh.shortest_line(sh.Point(shore), inner).coords[-1]
        assert zones[title].contains(sh.Point(pos))
        facilities.append((kind, title, pos))
        records.append((oid, a.objects[oid], [*pos, 9100], None))
    size = len(records)
    b.add(a.cls(0), {"GameDesignItemList": (17, [b.ref(i + 1, a.cls(1)) for i in range(size)])})
    for j, (oid, raw, pos, rotation) in enumerate(records):
        item = {"Position": (11, pos), "AddOn": b.ref(size + j + 1, a.cls(oid))}
        if rotation is not None:
            item["Rotation"] = (5, rotation)
        b.add(a.cls(1), item)
    b.objects.extend(row[1] for row in records)
    parts = [drawing(sc.parts[0], zones), b.emit(), sc.parts[2]]
    result = bytearray(data[:36] + b"".join(ints(len(p)) + p for p in parts))
    result[10:26] = hashlib.md5(result[:10] + result[28:]).digest()
    check = Scenario(bytes(result))
    for i in range(2 * size + 1):
        check.ndf.read(i)
    preview(zones, paths, facilities, work)
    (work / "layout.json").write_text(
        json.dumps(dict(sectors=list(zones), paths=paths, sites=facilities), indent=2)
    )
    return bytes(result), names


def briefing(work):
    frame = Image.new("RGB", (1280, 960), "#0f202c")
    preview = Image.open(work / "preview.png").resize((960, 960))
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
