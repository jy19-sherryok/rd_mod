"""Render the new offline template directly from the editor geometries and physical rings."""

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from eastern import CITIES, FRAME, SOURCE, WIDTH, WORLD, coastlines, sh, world
from project import lookup, shape, template
from terrain import base_colors, land_mask, pixel

OUT = Path(__file__).resolve().parents[1] / "build/preview-sectors"
GOLD = "#ffd48a"
ICE = "#9be4ee"
WHITE = "#fff8e9"
NAVY = "#102b3d"
ISLANDS = ("z21", "z23", "z51", "z52", "z22")


@lru_cache
def font(size):
    return ImageFont.truetype("msyhbd.ttc", size)


def label(draw, pos, name, size, color=WHITE, anchor="mm", stroke=0):
    draw.text(
        pos, name, font=font(size), fill=color, anchor=anchor, stroke_width=stroke, stroke_fill=NAVY
    )


def polygon(draw, geom, project, edge, width, fill=None):
    for p in sh.get_parts(geom):
        if not p.area:
            continue
        points = [project(xy) for xy in p.exterior.coords]
        if fill:
            draw.polygon(points, fill=fill)
        draw.line(points, fill=edge, width=width, joint="curve")
        for ring in p.interiors:
            draw.line([project(xy) for xy in ring.coords], fill=edge, width=width)


def overview(zones, physical, rings):
    h = 3072
    w = round(h * WIDTH / WORLD)
    rings = [*rings, *(p.exterior.coords for g in physical.values() for p in sh.get_parts(g))]
    mask = land_mask(SOURCE, h, width=w, bounds=FRAME, rings=rings)
    # Xiamen belongs to its mainland municipality even across the channel.
    ownership = Image.fromarray(mask)
    ImageDraw.Draw(ownership).polygon([pixel(x, y, h) for x, y in physical["z44"].exterior.coords], 2)
    base = base_colors(np.asarray(ownership))
    base.save(OUT / "terrain.png")
    draw = ImageDraw.Draw(base, "RGBA")

    def pos(xy):
        return tuple(round(v * h / WORLD) for v in xy)

    for z in zones.values():
        if z["terrain"] == "sea":
            polygon(draw, shape(z["geometry"]), pos, "#a4d7ed66", 3)
    for key, z in zones.items():
        if z["terrain"] == "land":
            if key in ISLANDS:
                polygon(draw, shape(z["geometry"]), pos, GOLD, 5, "#87e5f030")
            else:
                polygon(draw, shape(z["geometry"]), pos, "#fff1d9b0", 3)
    for key in [*CITIES.values(), "z01", "z19", "z27"]:
        z = zones[key]
        label(draw, pos(z["center"]), z["name"], 45, stroke=4)
    for x, y, text in [
        (121.1, 23.83, "台湾"),
        (123.2, 27.12, "北部海域"),
        (124.25, 23.22, "东部海域"),
        (118.12, 21.32, "南部海域"),
    ]:
        label(draw, pixel(x, y, h), text, 56, "#d6e9ec", stroke=3)
    for key, dx, dy in [
        ("z20", -129, -76),
        ("z21", 90, 45),
        ("z23", -83, 79),
        ("z51", 158, 75),
        ("z52", 78, -80),
        ("z22", 118, -112),
    ]:
        z = zones[key]
        x, y = pos(z["center"])
        color = GOLD if key in ISLANDS else WHITE
        draw.line([(x, y), (x + dx, y + dy)], fill=color, width=3)
        draw.ellipse((x - 7, y - 7, x + 7, y + 7), color)
        label(
            draw,
            (x + dx + (14 if dx > 0 else -14), y + dy),
            z["name"],
            50,
            color,
            "lm" if dx > 0 else "rm",
            4,
        )
    base.save(OUT / "board.png")
    base.thumbnail((1800, 1400), Image.Resampling.LANCZOS)
    base.save(OUT / "overview.png")


def detail(zones, physical):
    panel = Image.new("RGB", (3200, 1736), NAVY)
    draw = ImageDraw.Draw(panel)
    label(draw, (70, 90), "岛屿战区", 64, anchor="lm")
    label(draw, (590, 97), "陆地海岸线", 37, ICE, "lm")
    label(draw, (1020, 97), "战区边界", 37, GOLD, "lm")
    label(draw, (3130, 97), "各图独立放大  /  北向上", 34, "#aac3ce", "rm")
    for x, color in [(482, ICE), (912, GOLD)]:
        draw.line((x, 98, x + 77, 98), color, 6)
    for key, x, y, w, h in [
        ("z21", 62, 190, 950, 720),
        ("z23", 62, 942, 950, 720),
        ("z51", 1044, 190, 1220, 720),
        ("z52", 1044, 942, 1220, 720),
        ("z22", 2296, 190, 842, 1472),
    ]:
        draw.rounded_rectangle((x, y, x + w, y + h), 25, fill="#193e54", outline="#385f73", width=2)
        z = zones[key]
        label(draw, (x + 42, y + 61), z["name"], 44, WHITE, "lm")
        raw = world(physical[key])
        n = len(sh.get_parts(raw))
        label(draw, (x + w - 42, y + 62), f"{n} 块陆地   /   1 战区", 32, "#b6cdd8", "rm")
        zone = shape(z["geometry"])
        left, t, r, b = zone.bounds
        k = min((w - 108) / (r - left), (h - 196) / (b - t))

        def project(xy):
            return (x + w / 2 + (xy[0] - (left + r) / 2) * k, y + h / 2 + 43 + (xy[1] - (t + b) / 2) * k)

        polygon(draw, zone, project, GOLD, 6, "#27556c")
        polygon(draw, raw, project, ICE, 5, "#408aa0")
        if key == "z51":
            for g in sh.get_parts(raw):
                label(
                    draw,
                    project(g.centroid.coords[0]),
                    "西表" if g.centroid.x < zone.centroid.x else "石垣",
                    33,
                    stroke=3,
                )
    panel.resize((1600, 868), Image.Resampling.LANCZOS).save(OUT / "islands.png")


def fujian(doc, zones):
    board = Image.new("RGB", (2600, 2560), "#193e54")
    draw = ImageDraw.Draw(board)

    def pos(xy):
        return (xy[0] / 460 + 10, xy[1] / 460 + 10)

    for key in ["z27", "z01", "z19", *CITIES.values(), "z21", "z23"]:
        z = zones[key]
        color = "#355063" if key in ("z27", "z01", "z19") else "#914f48"
        if key in ISLANDS:
            color = "#34819e"
        polygon(draw, shape(z["geometry"]), pos, "#eedcc1", 4, color)
    for r in doc["links"]:
        if set(CITIES.values()).intersection((r["a"], r["b"])):
            x, y = pos(r["xy"])
            draw.ellipse((x - 13, y - 13, x + 13, y + 13), GOLD, NAVY, 4)
    for key in [*CITIES.values(), "z01", "z27", "z19", "z21", "z23"]:
        x, y = pos(zones[key]["center"])
        if key == "z23":
            x -= 130
        elif key == "z21":
            y += 80
        label(draw, (x, y), zones[key]["name"], 57, stroke=4)
    label(draw, (2440, 2140), "福建九市", 82, anchor="rm")
    label(draw, (2440, 2260), "金色圆点标出陆路通道", 43, GOLD, "rm")
    board.resize((1300, 1280), Image.Resampling.LANCZOS).save(OUT / "fujian.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    doc = template()
    zones = lookup(doc, "zones")
    physical, rings = coastlines()
    detail(zones, physical)
    fujian(doc, zones)
    overview(zones, physical, rings)
    print(OUT)


if __name__ == "__main__":
    main()
