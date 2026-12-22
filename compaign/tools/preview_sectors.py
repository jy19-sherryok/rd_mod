"""Render the new offline template directly from the editor geometries and physical rings."""

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from eastern import CITIES, WORLD, coastlines, sh, world
from project import lookup, shape, template
from terrain import SCALE, base_colors, wide_mask, pixel

OUT = Path(__file__).resolve().parents[1] / "build/preview-sectors"
GOLD = "#ffd48a"
ICE = "#9be4ee"
WHITE = "#fff8e9"
NAVY = "#102b3d"
ISLANDS = ("z20", "z21", "z23", "z51", "z52", "z54", "z55", "z53", "z22")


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
    base = base_colors(wide_mask(physical, rings))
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
    label(draw, pixel(121.1, 23.83, h), "台湾", 56, "#d6e9ec", stroke=3)
    for z in zones.values():
        if z["terrain"] == "sea":
            label(draw, pos(z["center"]), z["name"], 34, "#d6e9ec", stroke=3)
    label(draw, pos(zones["z56"]["center"]), "夏威夷", 38, GOLD, stroke=3)
    for key, dx, dy in [
        ("z20", -129, -76),
        ("z21", 90, 45),
        ("z23", -83, 79),
        ("z51", 158, 75),
        ("z52", 78, -80),
        ("z22", 118, 32),
        ("z53", 118, -32),
        ("z54", 118, -32),
        ("z55", 118, 32),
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
    rows = (len(ISLANDS) + 2) // 3
    panel = Image.new("RGB", (3200, 232 + rows * 752), NAVY)
    draw = ImageDraw.Draw(panel)
    label(draw, (70, 90), "岛屿战区", 64, anchor="lm")
    label(draw, (590, 97), "陆地海岸线", 37, ICE, "lm")
    label(draw, (1020, 97), "战区边界", 37, GOLD, "lm")
    label(draw, (3130, 97), "各图独立放大  /  北向上", 34, "#aac3ce", "rm")
    for x, color in [(482, ICE), (912, GOLD)]:
        draw.line((x, 98, x + 77, 98), color, 6)
    for i, key in enumerate(ISLANDS):
        x, y = 62 + (i % 3) * 1036, 190 + (i // 3) * 752
        w, h = 1004, 720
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
    panel.resize((1600, panel.height // 2), Image.Resampling.LANCZOS).save(OUT / "islands.png")


def fujian(doc, zones):
    board = Image.new("RGB", (2600, 2560), "#193e54")
    draw = ImageDraw.Draw(board)

    def pos(xy):
        return tuple(v / (460 * SCALE) + 10 for v in xy)

    for key in ["z27", "z01", "z19", *CITIES.values(), "z21", "z23"]:
        z = zones[key]
        color = "#355063" if key in ("z27", "z01", "z19") else "#914f48"
        if key in ISLANDS:
            color = "#34819e"
        polygon(draw, shape(z["geometry"]), pos, "#eedcc1", 4, color)
    for r in doc["links"]:
        if r["kind"] == "land" and set(CITIES.values()).intersection((r["a"], r["b"])):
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
