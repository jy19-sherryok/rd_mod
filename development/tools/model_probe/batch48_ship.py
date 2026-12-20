"""Paint hull strakes and non-skid decks at ship scale, separate from native upperworks."""

import cv2
import numpy as np

# Length, beam, projection height, landing spot centre, bridge x and z.
PLAN = {
    "AGI815A": (132.6, 17.5, 31.2, -58.5, 26.4, 16.62),
    "ORCA": (58.0, 22.7, 16.0, -21.0, -4.0, 7.8),
    "F054A": (134.0, 15.68, 25.0, -55.0, 17.0, 10.23),
    "F054B": (147.0, 17.2, 29.0, -60.0, 18.6, 12.37),
    "C056A": (89.0, 10.9, 17.0, -34.0, 17.6, 8.37),
    "D052C": (154.0, 17.0, 37.0, -62.0, 18.0, 15.9),
    "JARI": (15.55, 4.84, 6.0, -5.0, 1.1, 2.25),
}
SHIPS = set(PLAN)


def chart(key, v, uv, field, rng):
    length, beam, high, pad, bridge, bz = PLAN[key]
    small = key == "JARI"
    native = key == "D052C"
    low = -7.61 if native else -6.1 if key == "AGI815A" else -1.4 if small else -0.34
    a, b, c = v.transpose(1, 0, 2)
    normal = np.cross(b - a, c - a)
    normal /= np.maximum(np.linalg.norm(normal, axis=1)[:, None], 1e-10)
    x, y, z = v.mean(1).T
    target = np.ones(len(v), bool)
    if native:
        # Reserve the full original 2048 atlas for the upperworks.
        target = (v[:, :, 2].max(1) < 6.89) & (abs(normal[:, 2]) < 0.96) & (z < 4.72)
        target |= (v[:, :, 2].max(1) < 0.08) & (abs(y) > 0.48)
        target |= (x > 30) & (z < 7.7) & (v[:, :, 2].max(1) < 8.75) & (abs(normal[:, 2]) < 0.9)
        target |= (abs(y) > 6.68) & (v[:, :, 2].max(1) < 8.99) & (abs(normal[:, 2]) < 0.9)
        target &= ~((z < -2.8) & (x < -53) & (np.ptp(v[:, :, 0], axis=1) < 4.1))
        out = np.full((4096, 4096, 3), 130, "uint8")
        out[2048:, :2048] = field
        field = out
        uv = uv * 0.5
    n = len(field)
    faces = np.abs(normal).argmax(1)
    if native:
        faces[:] = 1
    for sign, ax, span, bottom, top, y0, y1 in [
        (1, 1, length, low, high, 42, 641),
        (-1, 1, length, low, high, 663, 1262),
        (1, 2, length, -beam / 2, beam / 2, 1280, 1666),
        (1, 0, beam, low, high, 1685, 2036),
    ]:
        if native and ax != 1:
            continue
        if native:
            top = 9.1
        pick = (faces == ax) & target
        if ax == 1:
            pick &= (y >= 0) if sign < 0 else (y < 0)
        w, h = (700 if ax == 0 else n - 20), y1 - y0
        sx, sy = (w - 1) / span, (h - 1) / (top - bottom)
        cx = (w - 1) * 0.5
        va, vb = (1, 2) if ax == 0 else (0, 1) if ax == 2 else (0, 2)
        uv[pick, :, 0] = (10.5 + cx + sign * sx * v[pick, :, va]) / n
        uv[pick, :, 1] = 1 - (y0 + 0.5 + (top - v[pick, :, vb]) * sy) / n

        def xy(xx, zz):
            return round(cx + sign * sx * xx), round((top - zz) * sy)

        def line(p, q, c, width=1):
            cv2.line(tile, xy(*p), xy(*q), c, width, cv2.LINE_AA)

        def box(xx, zz, dx, dz, c, edge=-1):
            cv2.rectangle(
                tile, xy(xx - dx / 2, zz - dz / 2), xy(xx + dx / 2, zz + dz / 2), c, edge, cv2.LINE_AA
            )

        def ring(xx, zz, r, c, width=2):
            cv2.ellipse(
                tile,
                xy(xx, zz),
                (max(1, round(sx * r)), max(1, round(sy * r))),
                0,
                0,
                360,
                c,
                width,
                cv2.LINE_AA,
            )

        pale = (187, 194, 191)
        ink = (48, 62, 69)
        dark = (82, 95, 105)
        mid = (124, 138, 148)
        height = top - np.arange(h, dtype="f")[:, None] / sy
        grain = rng.normal(0, 2.1, (h, w)).astype("f")
        grain += cv2.resize(rng.normal(0, 2.7, (22, 142)).astype("f"), (w, h), interpolation=cv2.INTER_CUBIC)
        grain += cv2.blur(rng.normal(0, 6, (h, w)).astype("f"), (1, 25))
        if ax == 2:
            tile = np.clip([76, 86, 99] + grain[:, :, None], 30, 132).astype("uint8")
            for i in np.arange(-0.48 * length, 0.49 * length, length / 36):
                line((i, -beam / 2), (i, beam / 2), (70, 80, 89))
            if not small:
                r = {"AGI815A": 5.22, "ORCA": 3.71}.get(key, beam * 0.339)
                for side in [-1, 1]:
                    line((-0.491 * length, side * beam * 0.41), (pad + r * 1.53, side * beam * 0.41), pale, 2)
                    line((pad - r * 0.63, side * r * 0.23), (pad + r * 0.63, side * r * 0.23), pale, 4)
                    line((length * 0.343, side * beam * 0.179), (0.441 * length, side * 0.073 * beam), dark, 3)
                line((pad, -0.23 * r), (pad, 0.23 * r), pale, 4)
                ring(pad, 0, r, pale, 3)
                ring(pad, 0, 1.32 * r, (177, 159, 100), 2)
                line((-0.494 * length, 0), (pad - r, 0), pale, 2)
                if key.startswith("F054"):
                    for i in range(8):
                        for j in range(4):
                            xx = (0.24 + (i - 3.5) * 0.0066) * length
                            yy = (j - 1.5) * 1.056
                            box(xx, yy, 0.874, 0.958, ink)
                            box(xx, yy, 0.706, 0.784, mid)
                            box(xx, yy, 0.438, 0.525, dark)
            else:
                for side in [-1, 1]:
                    for xx in [-5.78, -4.91, -4.178, -3.44]:
                        box(xx, side * 1.176, 0.633, 0.689, ink)
                        box(xx, side * 1.176, 0.579, 0.619, mid)
                        box(xx, side * 1.176, 0.494, 0.524, dark, 3)
                ring(3.737, 0, 0.758, (166, 157, 117), 3)
                for xx in np.arange(-6.37, -2.77, 0.214):
                    box(xx, 0, 0.102, 0.86, ink)
        else:
            grain += np.clip((height / high - 0.25) * 16, -6, 5)
            grain -= np.exp(-np.maximum(0.001, height) / (length * 0.019)) * 16
            tile = np.clip(
                (np.array([163, 166, 169]) if native else np.array([138, 152, 162])) + grain[:, :, None],
                40,
                200,
            ).astype("uint8")
            tile[height[:, 0] < 0.002 * length] = [51, 57, 61]
            mask = height[:, 0] < -0.001 * length
            tile[mask] = np.clip([97, 49, 44] + grain[mask, :, None] * 0.59, 14, 133)
            if ax == 1:
                unit = length / 140
                for z0 in np.arange(0.72 * unit, high * 0.46, 1.94 * unit):
                    line((-length * 0.5, z0), (length * 0.5, z0), (122, 136, 144))
                    line((-length * 0.5, z0 + 0.075 * unit), (length * 0.5, z0 + 0.075 * unit), (146, 161, 169))
                for xx in np.arange(-0.48 * length, 0.492 * length, 0.051 * length):
                    line((xx, 0.55 * unit), (xx, 5.84 * unit), (126, 140, 150))
                for j in range(8):
                    xx = length * (-0.315 + j * 0.069)
                    box(xx, 0.027 * length, 0.71 * unit, 0.37 * unit, dark)
                    box(xx, 0.027 * length, 0.52 * unit, 0.227 * unit, ink)
                if native or key == "AGI815A":
                    loc = xy(62, 2.287) if native else xy(51.4, 3.72)
                    for offset, color in [(3, ink), (0, (196, 199, 191))]:
                        cv2.putText(
                            tile,
                            "170" if native else "793",
                            (loc[0] - (79 if native else 48) + offset, loc[1] + offset),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            2.46 if native else 1.52,
                            color,
                            5 if native else 3,
                            cv2.LINE_AA,
                        )
                    if not native:
                        for j in range(8):
                            box(bridge - 1.416 * j, bz, 1.121, 0.813, ink)
                        for j in range(11):
                            box(-42 + j * 6.46, 9.23, 0.49, 0.34, dark)
                elif key == "ORCA":
                    for j in range(5):
                        box(-7.216, 8.65 + j * 0.182, 1.04, 0.088, ink)
                    box(-9.81, 12.42, 1.57, 1.065, mid)
                    box(-9.81, 12.42, 1.4, 0.92, dark)
                elif not small:
                    for xx in [-0.187, -0.083, 0.005, 0.072]:
                        for j in range(6):
                            box(xx * length, (7.95 + j * 0.203) * unit, 2.33 * unit, 0.096 * unit, dark)
                    for xx in [-0.272, -0.095, 0.059, 0.158]:
                        box(xx * length, 8.51 * unit, 1.016 * unit, 1.893 * unit, dark, 2)
                        box(xx * length, 8.924 * unit, 0.44 * unit, 0.31 * unit, ink)
                    for j in range(7):
                        box(bridge - (j - 1.52) * 1.197 * unit, bz, 1.013 * unit, 0.721 * unit, ink)
                else:
                    for j in range(3):
                        box(-0.33 + 0.34 * j, 2.116, 0.277, 0.275, ink)
                    for j in range(6):
                        box(-2.32, 1.846 + j * 0.066, 0.504, 0.029, ink)
                    for xx in [-1.51, -0.803]:
                        box(xx, 1.996, 0.545, 0.722, dark, 3)
            else:
                for j in range(-5, 6):
                    box(j * beam * 0.068, bz, 0.056 * beam, 0.037 * high, ink)
                if not small:
                    box(0, bz * 0.602, beam * 0.427, beam * 0.246, dark)
                    for t in np.arange(-0.106, 0.123, 0.018):
                        box(0, bz * 0.602 + beam * t, beam * 0.412, 0.052, mid)
        field[y0 - 6 : y1 + 6, 4 : w + 16] = cv2.copyMakeBorder(tile, 6, 6, 6, 6, cv2.BORDER_REPLICATE)
    return field, uv
