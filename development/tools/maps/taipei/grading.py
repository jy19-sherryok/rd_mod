"""Grade the basin, road beds, bridge abutments and banks in one height field.

Input grid cells are ten metres wide. Elevations here are metres above water.
"""

import cv2
import numpy as np


def ramp(x):
    t = np.clip(x, 0, 1)
    return t * t * (3 - 2 * t)


def blur(a, sigma):
    return cv2.GaussianBlur(a.astype("f4", copy=False), (0, 0), sigma)


def mean_height(z, weight, sigma):
    # Do not grade the approach into the submerged river bed.
    return blur(z * weight, sigma) / np.maximum(0.0001, blur(weight, sigma))


def earthworks(z, water, air, roads, bridges, *, basin=True):
    cover = np.zeros(z.shape, "u1")
    for r in roads:
        xy = np.rint(np.asarray(r["points"]) / 10 - 0.5).astype("i4")
        cv2.polylines(cover, [xy], False, 1, 3 if r["width"] >= 22 else 2)
    offset = cv2.distanceTransform(1 - cover, cv2.DIST_L2, 5)
    road = 1 - ramp((offset - 0.8) / 5)
    # Remove the residual building heights in the basin while retaining ridges.
    low = 1 - ramp((z - 40) / 70)
    valley = mean_height(z.clip(7, 40), low * ~water, 21)
    weight = blur(low, 6) * low
    ground = (
        z + (np.clip(10 + (valley - 12) * 0.38, 9, 23) - z) * weight
        if basin
        else z.copy()
    )
    grade = mean_height(ground, ~water, 8)
    ground += (grade - ground) * road
    ground += (9 - ground) * blur(air, 5)
    ground[air] = 9

    # Interpolate a continuous signed distance across the shoreline. The dry and
    # submerged profiles have the same tangent at the zero contour.
    outside = cv2.distanceTransform((~water).astype("u1"), cv2.DIST_L2, 5)
    inside = cv2.distanceTransform(water.astype("u1"), cv2.DIST_L2, 5)
    distance = blur(outside - inside - np.sign(outside - inside) * 0.5, 1.55) * 10
    # Retain narrow channels and avoid creating new islands.
    distance = np.where(water, np.minimum(-0.6, distance), np.maximum(0.6, distance))
    land = np.maximum(0, distance)
    ground = np.maximum(ground, 6)
    # A monotone cubic section with a soft top and a nonzero waterline slope.
    t = np.minimum(land / 92, 1)
    z = ground * ramp(t) + 0.145 * land * (1 - t) ** 2
    depth = np.maximum(0, -distance)
    z -= np.minimum(35 / 0.51, 0.145 * depth + 0.006 * depth**2)
    # Use a common deck elevation, with a level landing under the entire road
    # width on both banks. Feather the embankment into the urban grade.
    for deck in bridges:
        coords = np.asarray(deck)
        ends = coords[[0, -1]]
        axes = ends - coords[[1, -2]]
        axes /= np.linalg.norm(axes, axis=1)[:, None]
        samples = ends + axes * 90
        cols, rows = np.int32(samples / 10).T
        target = np.clip(
            np.mean(ground[rows.clip(0, z.shape[0] - 1), cols.clip(0, z.shape[1] - 1)]),
            9,
            16,
        )
        for (x, y), d in zip(ends, axes):
            i, j = int(x / 10), int(y / 10)
            box = np.s_[max(0, j - 26) : j + 27, max(0, i - 26) : i + 27]
            yy, xx = np.mgrid[box]
            dx, dy = xx * 10 + 5 - x, yy * 10 + 5 - y
            along, across = dx * d[0] + dy * d[1], abs(dx * d[1] - dy * d[0])
            w = (1 - ramp((across - 20) / 53)) * (1 - ramp((along - 64) / 155))
            w *= ramp((along + 39) / 25) * ramp(distance[box] / 14)
            z[box] += (target - z[box]) * w
    return z
