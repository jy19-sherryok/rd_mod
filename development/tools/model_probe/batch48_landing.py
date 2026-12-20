"""Type 071. Split the supplied gun and use its four circular CIWS foundations.

Work in the same metre frame as the original well and deck locators. The
door is an independently driven child, sharing the hull's diffuse atlas.
"""

import json

import cv2
import numpy as np
import trimesh
from PIL import Image

from batch46_source import ROOT


def finish_atlas(art, sheet):
    img = np.array(sheet.convert("RGB"))
    # The left bottom quadrant contains the flight deck with its two circles
    # and the original hull number. Do not replace these by inferred markings.
    deck = img[2048:, :2048].astype("f")
    value = deck.mean(2)
    base = cv2.medianBlur(value.astype("uint8"), 5).astype("f")
    v = np.where((value > 120) & (base < 68), 0.74 * base + 0.26 * value, value)
    d = np.clip((v - 21) * 0.75, 0, 164)
    img[2048:, :2048] = np.clip([57, 66, 74] + d[:, :, None], 12, 214)
    # Neutralize the green non-skid finish. Keep the original flag and trim.
    for a in range(0, 2048, 128):
        tile = img[a : a + 128].astype("f")
        r, g, b = tile.transpose(2, 0, 1)
        mask = (g > b + 11) & (r < g + 2) & (g < 146)
        tile[mask] = tile[mask].mean(1)[:, None] * [0.80, 0.91, 1.0]
        img[a : a + 128] = np.clip(tile * [0.952, 1.0, 1.032], 0, 240)
    # One unused strip at the foot of the original fittings chart.
    for j, c in enumerate([(133, 144, 153), (87, 97, 103), (39, 46, 50), (26, 31, 32), (164, 171, 177)]):
        img[4064:, 2112 + 32 * j : 2144 + 32 * j] = c
    for key in ("LPD071", "GATE071"):
        Image.fromarray(img).save(art / (key + "_paint.png"), compress_level=4)


def prepare(art, sheet):
    finish_atlas(art, sheet)
    root = ROOT / "development/build/china-next"
    for key in ("LPD071", "GATE071"):
        data = np.load(art / (key + ".npy"))
        v = data[:, :, :3].copy()
        uv = data[:, :, 3:].copy()
        v[:, :, 0] += 0.1
        names = np.full(len(v), "Chassis", dtype="<U24")
        nodes = {"Chassis": [None, [0, 0, 0]]}
        blocks = [(v, uv, names)]

        def loc(tag, p, parent="Chassis"):
            nodes[tag] = [parent, list(p)]
            return tag

        def shape(tri, col, bone):
            t = np.broadcast_to([(2128 + col * 32) / 4096, 16 / 4096], (*tri.shape[:2], 2))
            blocks.append((tri, t, np.full(len(tri), bone)))

        def cyl(start, end, r, col, bone="Chassis", segments=16):
            shape(trimesh.creation.cylinder(r, segment=[start, end], sections=segments).triangles, col, bone)

        def station(tag, p, b, tip):
            t = loc(f"Tourelle_{tag:02}", p)
            a = loc(f"Axe_Canon_{tag:02}", b, t)
            loc(f"Canon_{tag:02}", b, a)
            loc(f"Fx_Tourelle{tag}_Tir_01", tip, a)
            return t, a

        if key == "GATE071":
            v -= [-101.2, 0, 0.36]
            loc("Hinge", (0, 0, 0))
            names[v[:, :, 2].mean(1) < 0.36] = "Hinge"
            assert (names == "Hinge").any()
        else:
            loc("SternGate", (-101.2, 0, 0.36))
            loc("HeliSpot", (-78, 0, 11.26))
            lo, hi = v.min(1), v.max(1)
            gun = (
                (lo[:, 0] > 61.8)
                & (hi[:, 0] < 71.6)
                & (lo[:, 2] > 14.83)
                & (lo[:, 1] > -1.6)
                & (hi[:, 1] < 3.2)
            )
            barrel = (
                gun
                & (lo[:, 0] > 64.3)
                & (lo[:, 1] > 0.58)
                & (hi[:, 1] < 1.0)
                & (lo[:, 2] > 16.7)
                & (hi[:, 2] < 17.3)
            )
            assert barrel.sum() >= 42 and (gun & ~barrel).sum() > 400
            # Keep the barrel passing through the trunnion while correcting
            # the source's lateral offset relative to the gun deck.
            v[gun, :, 1] -= 0.73
            t, a = station(1, (64.16, 0.055, 15.02), (64.55, 0.055, 16.997), (71.49, 0.055, 16.997))
            names[gun] = t
            names[barrel] = a
            # Actual left/right platforms are not symmetric about y=0.
            for tag, x, y in [(7, 1.52, -9.846), (8, 1.52, 9.212), (9, -30.27, 9.212), (10, -30.27, -9.846)]:
                p = np.array([x, y, 19.787])
                b = p + [0, 0, 1.31]
                t, a = station(tag, p, b, b + [2.45, 0, 0])
                cyl(p - [0, 0, 0.078], p + [0, 0, 0.189], 1.177, 1, segments=26)
                cyl(p + [0, 0, 0.148], p + [0, 0, 0.571], 0.98, 0, t, 24)
                cyl(p + [0, 0, 0.55], p + [0, 0, 0.637], 1.008, 2, t, 24)
                hood = (
                    trimesh.creation.icosphere(subdivisions=2).vertices * [1.13, 1.101, 1.236]
                    + b
                    - [0.123, 0, 0.102]
                )
                hood[:, 2] = np.maximum(hood[:, 2], p[2] + 0.612)
                shape(trimesh.convex.convex_hull(hood).triangles, 0, t)
                cyl(b + [0.58, 0, 0], b + [1.248, 0, 0], 0.359, 1, a)
                for ang in np.arange(6) * np.pi / 3:
                    q = b + [0, 0.146 * np.cos(ang), 0.146 * np.sin(ang)]
                    cyl(q + [1.16, 0, 0], q + [2.45, 0, 0], 0.052, 3, a, 8)
                for dx in (1.329, 2.229):
                    cyl(b + [dx, 0, 0], b + [dx + 0.107, 0, 0], 0.222, 2, a)
            # Patch the white blank polygons of the bridge glazing only.
            x, y, z = v.mean(1).T
            glass = (abs(y) > 8.3) & (x > -42) & (x < 57) & (z > 7) & (z < 23) & (np.ptp(v[:, :, 0], 1) < 2.7)
            normal = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
            front = (x > 43.37) & (x < 45.17) & (z > 19.71) & (z < 22.41) & (np.abs(y) < 8.34)
            flip = front & (normal[:, 0] < -0.65 * np.linalg.norm(normal, axis=1))
            v[flip] = v[flip][:, [0, 2, 1]]
            uv[flip] = uv[flip][:, [0, 2, 1]]
            glass |= flip
            tc = uv.mean(1)
            rgb = np.asarray(sheet)[
                np.clip(((1 - tc[:, 1]) * 4096).astype(int), 0, 4095),
                np.clip((tc[:, 0] * 4096).astype(int), 0, 4095),
            ]
            uv[glass & (rgb.min(1) > 198)] = [(2128 + 64) / 4096, 16 / 4096]
        p, t, bones = (np.concatenate(a) for a in zip(*blocks))
        # Preserve intentionally two-sided well walls but remove identical
        # front faces introduced by repeat SketchUp component instances.
        i = np.unique(p.reshape(-1, 3).round(5), axis=0, return_inverse=True)[1].reshape(-1, 3)
        j = np.take_along_axis(i, (i.argmin(1)[:, None] + np.arange(3)) % 3, axis=1)
        ids = np.sort(np.unique(j, axis=0, return_index=True)[1])
        dest = root / key
        dest.mkdir(exist_ok=True, parents=True)
        np.savez(dest / "prepared.npz", v=p[ids].astype("f"), t=t[ids].astype("f"), parts=bones[ids])
        (dest / "rig.json").write_text(
            json.dumps(
                dict(
                    key=key,
                    source="071.zip",
                    kind="sea",
                    nodes=nodes,
                    faces=len(ids),
                    removed=len(p) - len(ids),
                ),
                indent=2,
            ),
            encoding="utf8",
        )
        print(key, len(ids), len(nodes), flush=True)
