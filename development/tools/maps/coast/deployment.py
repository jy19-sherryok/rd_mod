"""Lay out six starts and two safe naval approaches on a 4 x 3 board."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "taipei"))
from bake import AREA, OUT, SOURCE, LARGE
import cv2
import numpy as np
from scenario_io import Ndf

# Guides in units of 40 editor metres, ordered SW to NE then three objectives.
GUIDES = {
    "keelung": [(125.5, 365.5), (537.25, 106.25), (265, 273), (365, 223), (346, 310)],
    "tamsui": [(98, 343), (468, 97), (285, 258), (405, 281), (480, 219)],
    "tainan": [(125, 343), (482, 116), (244, 248), (309, 230), (364, 298)],
    "kaohsiung": [(137, 362), (470, 116), (224, 245), (316, 214), (364, 284)],
    "okinawa": [(151, 349), (485, 100), (257, 271), (309, 197), (350, 293)],
}
# Design grid steps in world metres. Game model sizes remain unchanged.
DELTA = np.array([35200 / 2430, 26400 / 1760])


def navigable(data, xx, yy):
    """Require both starting units to have clearance inside all land graphs."""
    from mapinfo import nodes, path

    wx = (xx + 25) * DELTA[0] * (655360 / 8800)
    wy = (yy + 18) * DELTA[1] * (655360 / 8800)
    valid = np.ones(xx.shape, dtype=bool)
    for i in (1, 2, 3):
        rings = np.array([p[:3] for p in nodes(path(data, i).payload) if p[2] > 0])
        for dy in (0, 10):
            bottom = wy + dy * DELTA[1] * (655360 / 8800)
            covered = np.zeros_like(valid)
            for x, y, r in rings:
                if (
                    x + r < wx.min()
                    or x - r > wx.max()
                    or y + r < bottom.min()
                    or y - r > bottom.max()
                ):
                    continue
                covered |= (wx - x) ** 2 + (bottom - y) ** 2 < max(0, r - 300) ** 2
            valid &= covered
    return valid


def build(nav=None):
    assert LARGE
    wet = np.fromfile(OUT / "water.u8", "u1").reshape(1724, 2380)
    land = cv2.distanceTransform(1 - wet, cv2.DIST_L2, 5)
    water = cv2.distanceTransform(wet, cv2.DIST_L2, 5)
    cover = wet.copy()
    roads = np.zeros_like(wet)
    scene = Ndf((SOURCE / "Items.sav").read_bytes())
    for link in scene.read(0)[0]["Items"]:
        row = scene.read(link["ref"])[0]
        if "Positions" not in row:
            continue
        p = np.int32(
            np.rint(
                np.asarray(row["Positions"])[:, :2] / (DELTA * 655360 / 8800) - [25, 18]
            )
        )
        kind = (
            row.get("SurfaceSceneryDescriptor") or row["SegmentSceneryDescriptors"][0]
        )
        if kind in ["Selection_Zone", "Multifiller_Forest", "Filler_Asphalt_Grey"]:
            cv2.fillPoly(cover, [p], 1)
        if kind == "Road":
            cv2.polylines(roads, [p], False, 1, 3)
    open_ground = cv2.distanceTransform(1 - cover, cv2.DIST_L2, 5)
    free = cv2.distanceTransform(1 - np.maximum(cover, roads), cv2.DIST_L2, 5)
    access = cv2.distanceTransform(1 - roads, cv2.DIST_L2, 5)
    z = cv2.resize(
        np.fromfile(OUT / "terrain.f32", "f4").reshape(346, 477), (2380, 1724)
    )
    slope = np.hypot(*np.gradient(z))
    guides = (np.array(GUIDES[AREA]) * 4).astype(int)
    plan = dict(anchors=[], homes=[], sea=[], zones=[], pads=[])

    def dry(guide, home):
        x, y = guide
        a, b = (185, 150) if home else (72, 69)
        yy, xx = np.mgrid[
            max(110, y - b) : min(1614, y + b), max(138, x - a) : min(2242, x + a)
        ]
        score = (
            np.hypot(xx - x, yy - y)
            + access[yy, xx] * 1.35
            + np.minimum(slope[yy, xx], 5) * 22
        )
        score[land[yy, xx] < (48 if home else 11)] = 1e6
        if home:
            score[free[yy, xx] < 5] = 1e6
        assert score.min() < 1e6
        return np.array([xx.flat[score.argmin()], yy.flat[score.argmin()]])

    for side, guide in enumerate(guides[:2]):
        anchor = dry(guide, True)
        x, y = anchor
        plan["anchors"].append((anchor * 10).tolist())
        yy, xx = np.mgrid[
            max(40, y - 570) : min(1680, y + 160) : 6,
            max(40, x - 852) : min(2330, x + 140) : 6,
        ]
        possibles = np.stack((xx, yy), axis=-1)[water[yy, xx] >= 64]
        options = []
        for angle in np.radians([55, 75, 90, 35, 20, 0, 105, -15]):
            dirs = np.array([np.cos(angle), np.sin(angle)])
            line = np.rint(
                possibles[:, None]
                - np.linspace(0, 3520, 91)[None, :, None] * dirs / DELTA
            ).astype(int)
            i, j = line.transpose(2, 0, 1)
            ok = ((i >= 8) & (i < 2372) & (j >= 8) & (j < 1716)).all(1)
            idx = np.flatnonzero(ok)
            paths = water[j[ok], i[ok]]
            valid = possibles[idx[(paths.min(1) >= 50) & (paths[:, -1] >= 82)]]
            if not len(valid):
                continue
            feet = (anchor - valid) * DELTA
            cost = (
                np.linalg.norm(feet, axis=1)
                + np.linalg.norm(feet - 3000 * dirs, axis=1) * 0.25
            )
            options.append((float(cost.min()), angle, valid[cost.argmin()]))
        assert options, (AREA, anchor)
        _, angle, sea = min(options, key=lambda t: t[0])
        plan["sea"].append([*map(int, sea * 10), float(angle)])
        low = np.maximum(10, np.minimum(anchor - [110, 100], sea - 26))
        high = np.minimum([2370, 1714], np.maximum(anchor + [110, 100], sea + 26))
        for _ in range(50):
            u, v = (low + high) // 2
            if land[v, u] >= 8:
                break
            high = np.minimum([2370, 1714], high + np.where(anchor > sea, 10, 0))
        assert land[v, u] >= 8, (anchor, sea, low, high)
        plan["homes"].append(
            [("West", "East")[side], (np.r_[low, high] * 10).tolist(), side]
        )
        # Select clear terrain near roads. Keep each command vehicle with its own FOB.
        pads = []
        yy, xx = np.mgrid[y - 82 : y + 83, x - 88 : x + 89]
        ok = (
            (open_ground[yy, xx] >= 10)
            & (free[yy, xx] >= 6)
            & (land[yy, xx] >= 12)
            & (free[yy + 10, xx] >= 4)
            & (land[yy + 10, xx] >= 10)
        )
        if nav is not None:
            ok &= navigable(nav, xx, yy)
        for target in [[-45, -13], [0, 26], [45, -13]]:
            tx, ty = anchor + target
            score = (
                np.hypot((xx - tx) * 1.25, yy - ty)
                + access[yy, xx] * 0.5
                + 25 * slope[yy, xx]
                - np.minimum(12, free[yy, xx])
            )
            score[~ok] = 1e6
            assert score.min() < 1e6, (AREA, side, target)
            u, v = int(xx.flat[score.argmin()]), int(yy.flat[score.argmin()])
            pads.append([u * 10, v * 10, u * 10, (v + 10) * 10])
            ok &= np.hypot(xx - u, yy - v) > 27
        plan["pads"].append(pads)
    for i, guide in enumerate(guides[2:]):
        c = dry(guide, False)
        r = np.array([114, 75])
        plan["zones"].append(
            [
                ("Alpha", "Bravo", "Charlie")[i],
                (np.r_[c - r, c + r] * 10).tolist(),
                (1, 2, 1)[i],
            ]
        )
    from shapely.geometry import box

    boxes = [box(*row[1]) for row in plan["homes"] + plan["zones"]]
    for i, b in enumerate(boxes):
        assert all(b.disjoint(a) for a in boxes[:i]), plan
    print(AREA, plan["anchors"], plan["sea"], plan["homes"], plan["zones"])
    destination = OUT / "deployment.json"
    if nav is not None:
        before = json.loads(destination.read_bytes())
        assert before | {"pads": plan["pads"]} == plan
    destination.write_text(json.dumps(plan, indent=2))
    return plan["pads"]


if __name__ == "__main__":
    build()
