"""Shaded strategic terrain from Mapzen Terrain Tiles (Terrarium, zoom 8)."""

import hashlib
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from terrain import BOUNDS, GRID, PLAY_WIDTH, OFFSET, WORLD

TILES = Path(__file__).resolve().parents[1] / "build/campaign-map-research/terrarium-8"
CHECKSUM = "bb3431e2a40a83b573a3b90849e0182b60959b5062e9bc192d86921705aad535"
SEA = 6450


def elevation(h, w):
    """Resample pixel centres from Web Mercator onto the campaign's lon/lat grid."""
    digest = hashlib.sha256()
    src = np.empty((8 * 256, 9 * 256), "f")
    for x in range(210, 219):
        for y in range(106, 114):
            path = TILES / f"{x}-{y}.png"
            digest.update(path.read_bytes())
            with Image.open(path) as tile:
                r, g, b = np.asarray(tile, "f").transpose(2, 0, 1)
            i, j = (y - 106) * 256, (x - 210) * 256
            src[i:i+256, j:j+256] = r * 256 + g + b / 256 - 32768
    if digest.hexdigest() != CHECKSUM:
        raise ValueError("Unexpected Terrarium elevation tiles")
    west, south, east, north = BOUNDS
    lon = west + (np.arange(w) + 0.5) * (east - west) / h
    lat = north - (np.arange(h) + 0.5) * (north - south) / h
    u = ((lon + 180) * 256 / 360 - 210) * 256 - 0.5
    v = ((1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) * 128 - 106) * 256 - 0.5
    assert 0 < u.min() < u.max() < src.shape[1] - 1
    assert 0 < v.min() < v.max() < src.shape[0] - 1
    return ndimage.map_coordinates(src, np.broadcast_arrays(v[:, None], u), order=1)


def apron(mask, zones):
    """Continue real coastlines across the frame without adding playable land."""
    from eastern import SOURCE, SX, SY, WEST, NORTH, land_rings

    size = 6144  # native 12 x 512 high definition tiles
    scale = size / GRID
    start = round(OFFSET * scale)
    width = round(PLAY_WIDTH * scale)
    height = round(WORLD * scale)
    frame = (start, start, start + width, start + height)
    coast = Image.new("L", (size, size))
    draw = ImageDraw.Draw(coast)
    bounds = (WEST - OFFSET/SX, NORTH - (GRID-OFFSET)/SY, WEST + (GRID-OFFSET)/SX, NORTH + OFFSET/SY)
    for ring in land_rings(SOURCE, bounds):
        draw.polygon([(round((OFFSET+(x-WEST)*SX)*scale), round((OFFSET+(NORTH-y)*SY)*scale))
                      for x, y in ring], 1)
    inner = Image.fromarray(mask).resize((width, height), Image.Resampling.NEAREST)
    coast.paste(inner, frame)
    # Extend sector divisions only in the art. These lines have no area ID,
    # strategic link, collision or selection bounds in the scenario.
    from regions import sh, shape
    from eastern import WIDTH

    overlay = Image.new("L", (size, size))
    draw = ImageDraw.Draw(overlay)
    for vertical in (False, True):
        limit = WORLD if vertical else WIDTH
        for side in (0, 1):
            points = set()
            edge = side * (WIDTH if vertical else WORLD)
            for zone in zones:
                for x, y in sh.get_coordinates(shape(zone["geometry"])):
                    if abs((x if vertical else y) - edge) < 1:
                        points.add(y if vertical else x)
            last = -1
            for p in sorted(points):
                if p < last + 140000 or p > limit - 140000:
                    continue
                last = p
                x, y = (edge, p) if vertical else (p, edge)
                vx, vy = (x - WIDTH/2, y - WORLD/2)
                f = 2 * GRID / max(abs(vx), abs(vy))
                draw.line([((OFFSET+x)*scale, (OFFSET+y)*scale),
                           ((OFFSET+x+vx*f)*scale, (OFFSET+y+vy*f)*scale)], 1, 3)
    return np.asarray(coast) > 0, frame, np.asarray(overlay)


def render(mask, zones):
    """Generate neutral scenery, an outer vignette and two boundary rules."""
    land, frame, lines = apron(mask, zones)
    w = land.shape[0]
    left, top, right, bottom = frame
    h, width = mask.shape
    src = Image.fromarray(elevation(h, width)).resize((right-left, bottom-top), Image.Resampling.BILINEAR)
    z = np.pad(np.asarray(src), ((top, w-bottom), (left, w-right)), mode="reflect")
    axis = np.arange(w, dtype="f")
    dx = np.maximum(left - axis, axis - right)
    dy = np.maximum(top - axis, axis - bottom)
    outside = np.maximum(dy[:, None], dx[None, :])
    fade = np.clip(outside * (GRID / w / 360000), 0, 1)
    z *= 1 - fade
    z += np.where(land, 180, -1800).astype("f") * fade
    del fade
    metres = np.maximum(z, 0) * land
    dist = ndimage.distance_transform_edt(~land).astype("f")
    height = np.where(land, 14100 + 6.5 * metres, 300 + 7300 * np.exp(-dist / 6))
    height = Image.fromarray(height).resize((3840, 3840), Image.Resampling.BILINEAR)
    field = ndimage.gaussian_filter(np.asarray(height), 1.15).astype("<u2")
    rng = np.random.default_rng(2030)
    grain = np.zeros_like(z)
    for n, sigma in [(23, 7), (78, 8), (270, 7), (960, 5), (3200, 4), (w, 3)]:
        layer = rng.normal(0, sigma, (n, n)).astype("f")
        grain += np.asarray(Image.fromarray(layer).resize((w, w), Image.Resampling.BICUBIC))
    gy, gx = np.gradient(ndimage.gaussian_filter(metres, 0.8))
    shade = 43 * np.tanh((0.65 * gx + 0.76 * gy) / 55)
    coast = ndimage.gaussian_filter(land.astype("f"), 2.7)
    ground = 78 + 0.021 * metres + shade + grain * 0.45 - 56 * (1 - coast)
    water = (93 + grain - 0.003 * np.maximum(-z, 0) + 11 * np.exp(-dist / 34)
             - 59 * np.exp(-dist / 3))
    del z, dist, metres, gy, gx, shade, grain, coast
    # Native ownership colours stop at the edge. Darken the inactive areas
    # to match the campaign fill, then fade to black before the terrain ends.
    t = np.clip(outside * (GRID / w / 3350000), 0, 1)
    vignette = 1 - t*t*(3-2*t)
    rgb = np.empty((*land.shape, 3), "u1")
    for c, (earth, sea, tint) in enumerate([(0, -6, .50), (-9, -1, .55), (-16, 4, .61)]):
        colour = np.clip(np.where(land, ground + earth, water + sea), 14, 225)
        colour[outside > 0] *= tint
        rgb[:, :, c] = np.clip((colour + 36*lines) * vignette, 0, 255)
    surface = Image.fromarray(rgb)
    draw = ImageDraw.Draw(surface)
    # Draw both strokes outside the opaque TableGrid backing, including
    # the full inner stroke at high magnification.
    for inset, thickness in ((5, 4), (14, 3)):
        draw.rectangle((left-inset, top-inset, right+inset, bottom+inset),
                       outline=(240, 242, 244), width=thickness)
    return surface, field, frame


def surface(field):
    """Use the packed height field for sector geometry, labels and game objects."""
    assert field.shape == (3840, 3840)

    def sample(xy):
        points = np.asarray(xy).reshape(-1, 2)
        coords = points.T[::-1] * (3840 / GRID) - 0.5
        values = ndimage.map_coordinates(field, coords, order=1, mode="nearest")
        return np.maximum(SEA, values * (43000.0 / 65535))

    return sample
