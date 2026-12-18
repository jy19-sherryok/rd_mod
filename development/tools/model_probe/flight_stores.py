"""Create individual rigid exterior stores and independent showroom gear."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
from flight_defs import PLANES, STORES, M, GEAR
from flight_sources import art


def palette(key):
    from PIL import Image, ImageDraw
    import hashlib

    # Opaque enamel, panel lines, rubber and machined metal.
    colors = [
        "c3cacb",
        "8a9a9e",
        "d4ae56",
        "983d30",
        "22292b",
        "4e605d",
        "879387",
        "455460",
        "e0e3da",
        "a5b2b2",
        "5b7382",
        "263e4c",
    ]
    tint = hashlib.sha256(key.encode()).digest()
    img = Image.new("RGB", (512, 512))
    draw = ImageDraw.Draw(img)
    for i, c in enumerate(colors):
        x = i % 4 * 128
        y = i // 4 * 48 + 256
        a = bytes.fromhex(c)
        for j in range(48):
            draw.line(
                (x, y + j, x + 127, y + j),
                tuple(ch + (tint[i] % 13 - 6) + (j - 25) // 4 for ch in a),
            )
    draw.text((8, 20), key, fill="#809993")
    img.save(art / (key + "_paint.png"))


def store(k):
    from math import pi, cos, sin
    from mathutils import Vector
    from prepare_showroom import shell, tube, slab

    length, r, span = STORES[k]
    pod = k in ("XEW", "XEL")
    tank = k == "XFT"
    bomb = k in ("XHE", "XLS6", "XLGB")

    def ring(x, radius):
        return [
            (x * length, r * radius * cos(j * pi / 16), r * radius * sin(j * pi / 16))
            for j in range(32)
        ]

    shape = [
        (-0.5, 0.15 if tank else 0.72),
        (-0.47, 0.65 if tank else 0.93),
        (-0.36, 1),
        (0.24, 1),
        (0.36, 0.88 if tank else 0.98),
        (0.46, 0.55 if pod or bomb else 0.43),
        (0.5, 0.14 if pod else 0.035),
    ]
    for j, (a, b) in enumerate(zip(shape, shape[1:])):
        shell(
            [ring(*a), ring(*b)],
            (7 if pod else 5) if j in (0, 5) else (1 if pod or tank or bomb else 0),
            False,
        )
    from prepare_showroom import surface

    surface(ring(*shape[0])[::-1], 4)
    surface(ring(*shape[-1]), 11)
    for x, c in [
        (-0.33, 7),
        (-0.28, 5),
        (0.16, 2 if not pod else 4),
        (0.205, 3 if k == "XYJ83" else 7),
    ]:
        shell([ring(x, 1.015), ring(x + 0.011, 1.015)], c, False)
    for j in range(4):
        a = (j + 0.5) * pi / 2
        d = Vector((0, cos(a), sin(a)))
        e = Vector((0, -sin(a), cos(a))) * 0.014
        if not pod:
            for x, radius in [(-0.44, span)] + (
                []
                if tank or k in ("XHE", "XLS6")
                else [(-0.06 if not bomb else 0.24, span * 0.78)]
            ):
                pts = [
                    Vector((length * (x + dx), 0, 0)) + d * w - e * 0.5
                    for dx, w in [
                        (0, r * 0.75),
                        (0.02, radius),
                        (0.064, radius),
                        (0.135, r * 0.9),
                    ]
                ]
                slab(pts, e, 5 if bomb else 1)
        else:
            tube(
                d * r + Vector((-length * 0.295, 0, 0)),
                d * r + Vector((length * 0.235, 0, 0)),
                0.022,
                5,
                8,
            )
    if k == "XYJ91":
        for a in range(4):
            p = Vector((0, cos(a * pi / 2) * r, sin(a * pi / 2) * r))
            tube(p + Vector((-1.7, 0, 0)), p + Vector((0.95, 0, 0)), 0.064, 7)
    if k == "XLS6":
        for s in (-1, 1):
            tube((-0.92, s * 0.16, 0.11), (0.6, s * 0.16, 0.11), 0.039, 5)
    if k == "XLGB":
        tube((0.45 * length, 0, 0), (0.513 * length, 0, 0), 0.057, 11)


def gear(k):
    import prepare_showroom as sc
    from math import pi, cos, sin

    source = PLANES[k][0]
    nose, main, track, r, floor, top = GEAR[source]
    sc.floor = floor * M
    naval = k in ("F15T", "F15D", "F35N")
    heavy = source in ("FH6", "FKJ")

    def tire(x, y, z, r, w):
        def ring(d, t):
            return [
                (x + r * t * cos(i * pi / 12), y + w * d, z + r * t * sin(i * pi / 12))
                for i in range(24)
            ]

        sc.shell(
            [
                ring(d, t)
                for d, t in [
                    (-0.5, 0.71),
                    (-0.48, 0.9),
                    (-0.31, 1),
                    (0.31, 1),
                    (0.48, 0.9),
                    (0.5, 0.71),
                ]
            ],
            4,
        )
        for s in (-1, 1):
            for a, b, t, c in [
                (0.49, 0.54, 0.63, 6),
                (0.54, 0.58, 0.43, 5),
                (0.58, 0.6, 0.21, 9),
            ]:
                sc.tube((x, y + s * a * w, z), (x, y + s * b * w, z), t * r, c, 16)

    # Seat each strut a few centimetres inside the actual local belly.
    from flight_sources import out
    import numpy as np

    surface = np.load(out / (k + "-air.npz"))["v"]
    a, b, c = surface.transpose(1, 0, 2)

    def cross(a, b):
        return a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]

    u, w = b - a, c - a
    det = cross(u, w)
    det[abs(det) < 1e-10] = np.nan

    def contact(x, y):
        p = np.array([x, y + 0.001, 0]) - a
        f, g = cross(p, w) / det, cross(u, p) / det
        heights = (a[:, 2] + f * u[:, 2] + g * w[:, 2])[
            (f >= 0) & (g >= 0) & (f + g <= 1)
        ]
        return min(heights) + 0.05 if len(heights) else top

    def mount(x, y, r, pair):
        z = floor + r
        h = contact(x + 0.25 * r, y * 0.9)
        sc.link((x + 0.25 * r, y * 0.9, h), (x, y, z), r * 0.13)
        sc.link(
            (x - r * 1.76, y * 0.82, contact(x - r * 1.76, y * 0.82)),
            (x + 0.12 * r, y * 0.96, z + (h - z) * 0.37),
            r * 0.082,
        )
        for dx in (-0.99, 1.04) if heavy and y else (0,):
            for side in (-1, 1) if pair else (0,):
                tire(x + r * dx, y + r * 0.37 * side, z, r, r * 0.55)
            sc.tube(
                (x + r * dx, y - r * 0.44, z),
                (x + r * dx, y + r * 0.44, z),
                r * 0.115,
                9,
                12,
            )
        if heavy and y:
            sc.tube((x - r, y, z), (x + r, y, z), 0.11, 9)
        if naval and not y:
            sc.link((x, 0, z + 0.25), (x + 1.11, 0, floor + 0.09), 0.05)
            sc.tube(
                (x + 1.11, -0.14, floor + 0.09),
                (x + 1.11, 0.14, floor + 0.09),
                0.047,
                9,
            )

    def build():
        mount(nose, 0, r * 0.73, naval or heavy or k in ("F15B", "F16B", "F16D", "F36"))
        for s in (-1, 1):
            mount(main, track * s, r, heavy or k == "F36")

    sc.export(
        "LG" + k,
        build,
        axle=(nose, 0, floor + r * 0.73),
        model_scale=M,
        texture=art / ("LG" + k + "_paint.png"),
    )


if __name__ == "__main__":
    if "bpy" not in sys.modules and "--" not in sys.argv:
        for k in [*STORES, *["LG" + p for p in PLANES]]:
            palette(k)
    else:
        import prepare_showroom as sc

        sc.OUT = art
        for k in sys.argv[sys.argv.index("--") + 1 :] or [*STORES, *PLANES]:
            if k in STORES:
                sc.export(
                    k,
                    lambda: store(k),
                    (-1, 0, 0, 0.2),
                    stations=(),
                    texture=art / (k + "_paint.png"),
                    model_scale=M,
                )
            else:
                gear(k)
