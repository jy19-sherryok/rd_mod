"""Offline candidate only. Draw the Ryukyu extension without building game assets."""
import argparse
from bisect import bisect_right
from itertools import pairwise
from pathlib import Path
import hashlib

from PIL import Image, ImageDraw, ImageFont
from regions import DATA, sh, shapefile
from terrain import BOUNDS, SOURCE_HASH, base_colors, land_mask, pixel

OUTPUT = Path(__file__).resolve().parents[1] / "build/preview-east"
SOURCE = DATA / "ne_10m_land.zip"
WEST, SOUTH, OLD_EAST, NORTH = BOUNDS
START, EAST = 122.06, 127.87
FRAME = (WEST, SOUTH, EAST, NORTH)


def islands():
    """Get individual coast rings even where the source groups islands into one feature."""
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_HASH
    with shapefile.Reader(str(SOURCE)) as reader:
        for item in reader.iterShapes(bbox=FRAME):
            points = item.points
            for i, j in pairwise([*item.parts, len(points)]):
                x, y = points[i]
                if START <= x <= EAST + 1 and SOUTH <= y <= NORTH:
                    poly = sh.Polygon(points[i:j])
                    if poly.bounds[0] < EAST:
                        yield poly


class Projection:
    """Piecewise-linear longitude. Keep islands and short straits at their old scale."""

    def __init__(self):
        coasts = list(islands())
        okinawa, = [p for p in coasts if p.contains(sh.Point(127.72, 26.22))]
        self.fraction = (okinawa & sh.box(*FRAME)).area / okinawa.area
        assert .35 < self.fraction < .45
        spans = []
        for a, _, b, _ in sorted(p.bounds for p in coasts):
            b = min(EAST, b)
            if spans and a <= spans[-1][1] + .07:
                spans[-1] = spans[-1][0], max(spans[-1][1], b)
            else:
                spans.append((a, b))
        fixed = sum(b - a for a, b in spans)
        ratio = (OLD_EAST - START - fixed) / (EAST - START - fixed)
        assert 0 < ratio < 1
        self.edges = [START]
        self.positions = [START]
        self.slopes = [ratio]
        for a, b in spans:
            self.positions.extend([self.longitude(a), self.longitude(a) + b - a])
            self.edges.extend([a, b])
            self.slopes.extend([1., ratio])
        assert abs(self.longitude(EAST) - OLD_EAST) < 1e-8
        for p in coasts:
            a, _, b, _ = p.bounds
            b = min(b, EAST)
            assert abs((self.longitude(b) - self.longitude(a)) - (b - a)) < 1e-8

    def longitude(self, x):
        if x <= START:
            return x
        i = bisect_right(self.edges, x) - 1
        return self.positions[i] + (x - self.edges[i]) * self.slopes[i]

    def __call__(self, x, y, size):
        return pixel(self.longitude(x), y, size)


def annotate(chart, project):
    draw = ImageDraw.Draw(chart)
    bold = ImageFont.truetype("arialbd.ttf", 34)
    normal = ImageFont.truetype("arial.ttf", 43)
    for lon, lat, name, anchor in [
        (120.66, 28.0, "WENZHOU", "lm"),
        (116.68, 23.36, "SHANTOU", "lm"),
        (119.30, 26.08, "FUZHOU", "lm"),
        (118.09, 24.48, "XIAMEN", "lm"),
        (121.56, 25.04, "TAIPEI", "lm"),
        (120.30, 22.63, "KAOHSIUNG", "lm"),
        (121.98, 20.45, "BATAN", "lm"),
        (123.82, 24.32, "IRIOMOTE", "mt"),
        (125.33, 24.80, "MIYAKO", "mb"),
        (127.77, 26.28, "OKINAWA", "rm"),
    ]:
        x, y = project(lon, lat, chart.height)
        dx, dy = {"lm": (19, 0), "rm": (-116, 0), "mt": (0, 108), "mb": (0, -51)}[anchor]
        if anchor == "mt":
            draw.line([(x, y), (x, y + dy - 9)], fill="#f4efe3", width=2)
        if anchor == "rm":
            draw.line([(x + dx + 6, y), (x, y)], fill="#f4efe3", width=2)
        draw.ellipse((x-8, y-8, x+8, y+8), fill="#f4efe3", outline="#192931", width=3)
        draw.text((x+dx, y+dy), name, font=bold, anchor=anchor,
                  fill="#f6f3e9", stroke_width=3, stroke_fill="#243544")
    for lon, lat, name in [
        (118.15, 26.8, "F U J I A N"),
        (121.03, 23.75, "T A I W A N"),
        ((122.90 if chart.width == chart.height else 124.66), 22.5, "P H I L I P P I N E   S E A"),
    ]:
        draw.text(pixel(lon, lat, chart.height), name, font=normal, anchor="mm",
                  fill="#ede7d7", stroke_width=2, stroke_fill="#354756")


def compare(compact, wide):
    """Use the same display scale for both charts, including the additional ocean."""
    h, gap, top = 840, 24, 76
    sizes = [round(h * c.width / c.height) for c in (compact, wide)]
    sheet = Image.new("RGB", (sum(sizes) + 3 * gap, top + h + gap), "#101e29")
    draw = ImageDraw.Draw(sheet)
    title = ImageFont.truetype("msyhbd.ttc", 29)
    x = gap
    for label, chart, w in zip(("压缩版", "不压缩版"), (compact, wide), sizes):
        draw.text((x, top // 2), label, font=title, fill="#f3eddd", anchor="lm")
        sheet.paste(chart.resize((w, h), Image.Resampling.LANCZOS), (x, top))
        x += w + gap
    return sheet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wide", action="store_true", help="Extend the canvas at the original map scale")
    args = parser.parse_args()
    compressed = Projection()
    project = pixel if args.wide else compressed
    size = 3072
    width = project(EAST, SOUTH, size)[0]
    mask = land_mask(SOURCE, size, bounds=FRAME, project=project, width=width)
    assert mask[project(127.77, 26.28, size)[::-1]] == 1
    assert mask[project(125.33, 24.80, size)[::-1]] == 1
    chart = base_colors(mask)
    out = OUTPUT / "wide" if args.wide else OUTPUT
    out.mkdir(parents=True, exist_ok=True)
    chart.save(out / "terrain.png")
    annotate(chart, project)
    chart.save(out / "overview.png")
    chart.resize((round(width * 1280 / size), 1280), Image.Resampling.LANCZOS).save(out / "preview.png")
    chart.crop((1800, 588, width, 1680)).save(out / "islands.png")
    if args.wide:
        reference = land_mask(SOURCE, size, bounds=FRAME, project=compressed)
        assert (mask[:, :pixel(START, SOUTH, size)[0]] == reference[:, :pixel(START, SOUTH, size)[0]]).all()
        compact = base_colors(reference)
        annotate(compact, compressed)
        compare(compact, chart).save(out / "comparison.png")
    print(f"Okinawa visible {compressed.fraction:.1%}. Preview only in {out}")


if __name__ == "__main__":
    main()
