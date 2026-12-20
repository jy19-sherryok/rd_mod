"""Mi-8T calibration for the CN001/CN002 family. Blender units are 100 SPK units."""

import numpy as np

MI8 = 5133.5 / 25.24
GROUND = 219.561
FLOOR = -3.15514
# Distances in the two original segmented models, before any showroom multiplier.
# Tail hub of the six-blade family is 11.60 m behind the mast.
BODY = {True: (23.05 - 9.45 - 2.0) / 17.0336, False: 16.36 / (25.17562 / 1.25)}


# CN001/CN002 and their derivatives already carry the calibration in the
# vertices. Their batch caches use the older internal units. New metre-based
# rotary rigs use Mi-8 units at the export boundary exactly once.
PRECALIBRATED = {"Z8LSUP", "Z8LTR", "Z8G", "Z20SUP", "Z20TR", "Z20AA", "Z20AT", "Z20F"}


def units(key, kind):
    if kind == "heli" or key in {"FPVFO", "FPVR"}:
        return GROUND if key in PRECALIBRATED else MI8
    return {"land": GROUND, "air": 217.3985, "sea": 337.2578125 * 130 / 210.0}[kind]


def floor_offset(key, kind, vertices):
    if units(key, kind) != MI8:
        return 0.0
    return float(vertices[:, :, 2].min()) * (GROUND - MI8) / 100


def scale(large):
    return BODY[large] * MI8 / 100


def hub(large, i):
    x, y, z = {
        True: [(0, 0, 3.91686), (-17.0336, 0.8768, 3.46886)],
        False: [(0, 0, 1.89414), (-12.51904, -0.62, 1.41798)],
    }[large][i - 1]
    f = scale(large)
    return x * f, y * f, FLOOR + (z - FLOOR) * f


def blade_factor(large, i):
    if not large:
        return 1
    # Scale *in the plane of rotation*, about the original hub, never across the chassis.
    return (18.90 / 30.20901 if i == 1 else 4.00 / 7.37004) * 1.25 / BODY[large]


def oriented_ids(v):
    """CN002 backs are deliberate. Collapse cyclic rotations, never reverse winding."""
    pts = np.ascontiguousarray(v.round(5), "f")
    pts[pts == 0] = 0
    ix = np.unique(pts.view("V12"), return_inverse=True)[1].reshape(-1, 3)
    start = ix.argmin(1)
    tri = np.take_along_axis(ix, (start[:, None] + np.arange(3)) % 3, axis=1)
    return np.sort(np.unique(tri, axis=0, return_index=True)[1])
