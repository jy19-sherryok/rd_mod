"""Continuous livery charts on the reduced hull, independent of triangle centres."""

import numpy as np


def aircraft_uv(key, v, bones):
    # Input in aircraft metres. Called again on the final triangle corners.
    ag = key == "AG600"
    x, y, z = v.transpose(2, 0, 1)
    sx = 50 if ag else 104
    u = 1024 + sx * x
    row = 360 - z * (54 if ag else 118)
    # The entire waterline, belly and fin use one linear height coordinate.
    # Keep a neutral overlap around the windscreen before joining the side.
    start, centre, rate = (12.15, -1.71, 204) if ag else (4.25, -0.94, 240)
    theta = np.arctan2(y, z - centre)
    shell = (x.min(1) > start) & (np.abs(theta).max(1) < 1.65) & (z.min(1) > (-1.055 if ag else centre - 0.05))
    u[shell] = 16 + rate * (x[shell] - start)
    row[shell] = 1090 - 210 * theta[shell]
    # Separate plan-view panels for the wings. Flat colours on both sides of
    # the chart boundary keep the fuselage seam below the window belt.
    plane = (np.abs(y).min(1) > (2.4 if ag else 1.52)) & (z.min(1) > (-0.96 if ag else -1.75))
    if ag:
        plane &= z.max(1) < 3.0
    else:
        plane &= z.max(1) < 1.38
    plane &= (x.min(1) > (-9 if ag else -5.5)) & (x.max(1) < (10.3 if ag else 5.3))
    u[plane] = 1024 + y[plane] * (50 if ag else 89)
    row[plane] = 1724 - x[plane] * (25 if ag else 42)
    is_prop = np.char.startswith(np.asarray(bones, dtype=str), "Prop")
    if is_prop.any():
        cy = np.abs(y) - (np.where(np.abs(y) > 9, 12.476, 6.301) if ag else 3.19)
        cz = z - (0.119 if ag else np.where(y < 0, -0.663, -0.766))
        radius = np.hypot(cy, cz)
        u[is_prop] = 1810 + radius[is_prop] * 70
        row[is_prop] = 827
    result = np.stack((u, 2048 - row), axis=2) / 2048
    assert result.min() >= 0 and result.max() <= 1, (key, result.min(), result.max())
    return result.astype("f")


def air_sheet(key, rng):
    import cv2
    from PIL import Image, ImageDraw

    ag = key == "AG600"
    paint = (199, 201, 194) if ag else (143, 155, 160)
    panel = tuple(c - 17 for c in paint)
    light = tuple(c + 8 for c in paint)
    red, amber = (158, 43, 36), (215, 162, 59)
    img = Image.new("RGB", (2048, 2048), paint)
    pen = ImageDraw.Draw(img)

    def side(x, z):
        return round(1024 + x * (50 if ag else 104)), round(360 - z * (54 if ag else 118))

    if ag:
        # Painted bands have coincident edges across different materials.
        for z, color in [(-1.07, amber), (-1.34, paint), (-1.46, red)]:
            pen.rectangle((0, side(0, z)[1], 2047, 710), color)
        pen.polygon(
            [
                side(-20, -0.84),
                side(-9, -0.96),
                side(-12, -0.46),
                side(-16, 2.3),
                side(-8, 5.9),
                (1160, 0),
                (0, 0),
            ],
            red,
        )
        pen.line([side(-18, 0.71), side(-14, 0.22), side(-9, -0.86)], amber, 4)
        pen.line([side(-18, 0.55), side(-14, 0.08), side(-9, -0.94)], paint, 3)
        pen.line([side(-17, 3.54), side(-16.4, 3.32), side(-15.8, 3.6)], paint, 5)
        pen.line([side(-16.65, 3.54), side(-16.34, 3.78), side(-15.98, 3.8)], paint, 4)
        for x in (-6.4, -4.85, -3.3, 8.1, 9.57, 11.04):
            pen.ellipse([side(x - 0.17, -0.39), side(x + 0.17, -0.72)], (46, 57, 64), panel, 2)
        for x in (-7.95, 6.4):
            pen.rounded_rectangle(
                [side(x - 0.46, -0.17), side(x + 0.46, -1.01)], 6, outline=(125, 131, 131), width=2
            )
            pen.line([side(x + 0.16, -0.77), side(x + 0.33, -0.77)], (82, 88, 86), 2)
        pen.text(side(9.2, -0.8), "AG600", fill=(58, 70, 81), stroke_width=0)
    # Panel lines are local to the airframe, never used as geometry borders.
    for x in np.arange(-8 if ag else -6, 11.8 if ag else 4, 1.26 if ag else 0.85):
        pen.line([side(x, 1.15), side(x, -0.97)], panel, 1)
    for y in range(125, 1975, 82):
        pen.line((y, 1566, y, 1860), panel, 1)
        pen.line((y + 1, 1566, y + 1, 1860), light, 1)
    for z in [1616, 1622, 1708, 1793, 1820]:
        pen.line((6, z, 2041, z), panel, 1)
        for x in range(14, 2034, 7):
            pen.point((x, z + 2), panel)
    # Unroll the windscreen around the longitudinal axis. These are true
    # texture boundaries, even where a single triangle spans an entire pane.
    if ag:
        panes = [
            [(15.42, 0.018), (15.36, 0.56), (15.87, 0.71), (16.33, 0.018)],
            [(15.3, 0.602), (14.79, 0.887), (14.87, 1.145), (15.78, 0.763)],
            [(14.68, 0.904), (13.94, 0.982), (13.9, 1.19), (14.75, 1.16)],
        ]
    else:
        panes = [
            [(6.61, 0.023), (6.51, 0.55), (6.96, 0.737), (7.44, 0.023)],
            [(6.46, 0.593), (5.98, 0.802), (6.06, 1.17), (6.91, 0.788)],
            [(5.90, 0.84), (5.46, 0.92), (5.46, 1.23), (5.98, 1.18)],
        ]
    for sign in [-1, 1]:
        for j, corners in enumerate(panes):
            poly = [
                (round(16 + (x - (12.15 if ag else 4.25)) * (204 if ag else 240)), round(1090 - sign * a * 210))
                for x, a in corners
            ]
            pen.polygon(poly, (43 + j * 3, 61 + j * 4, 72 + j * 3), (19, 32, 40), 5)
            pen.line(poly[:2], (92, 117, 128), 3)
    pen.rectangle((1780, 786, 2047, 869), (36, 38, 39))
    pen.rectangle((1810 + int(70 * (1.81 if ag else 1.37)), 786, 2047, 869), amber)
    a = np.asarray(img, dtype="f")
    for count, gain in [(46, 2.2), (280, 1.4), (2048, 1.5)]:
        a += cv2.resize(rng.normal(0, gain, (count, count)).astype("f"), (2048, 2048))[:, :, None]
    return cv2.GaussianBlur(np.clip(a, 4, 237).astype("uint8"), (3, 3), 0.55)
