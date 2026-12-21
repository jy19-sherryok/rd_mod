"""Shaded strategic terrain from Mapzen Terrain Tiles (Terrarium, zoom 8)."""

import hashlib
import math
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

from terrain import BOUNDS, GRID, PLAY_WIDTH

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


def render(mask):
    """Keep the southern apron continuous. Native sector overlays supply allegiance."""
    h, width = mask.shape
    w = round(width * GRID / PLAY_WIDTH)
    padding = ((0, w - h), (0, w - width))
    land = np.pad(mask > 0, padding)
    z = np.pad(elevation(h, width), padding, mode="edge")
    # Fade the last bathymetry row/column into the unplayable sea.
    for strip in (z[h:, :], z[:, width:].T):
        t = np.exp(-np.arange(len(strip), dtype="f") / 45)
        strip[:] = strip * t[:, None] - 2500 * (1 - t[:, None])
    metres = np.maximum(z, 0) * land
    dist = ndimage.distance_transform_edt(~land).astype("f")
    # Match the L16 scale of the campaign map. Keep narrow coastal islands.
    height = np.where(land, 14100 + 6.5 * metres, 300 + 7300 * np.exp(-dist / 7))
    height = Image.fromarray(height).resize((3840, 3840), Image.Resampling.BILINEAR)
    field = ndimage.gaussian_filter(np.asarray(height), 1.15).astype("<u2")
    rng = np.random.default_rng(2030)
    grain = np.zeros_like(z)
    for n, sigma in [(15, 7), (50, 8), (175, 7), (620, 5), (2100, 4), (w, 3)]:
        layer = rng.normal(0, sigma, (n, n)).astype("f")
        grain += np.asarray(Image.fromarray(layer).resize((w, w), Image.Resampling.BICUBIC))
    # Northwest light, low sun. Attenuate the steepest slopes for BC1.
    dy, dx = np.gradient(ndimage.gaussian_filter(metres, 0.8))
    shade = 43 * np.tanh((0.65 * dx + 0.76 * dy) / 48)
    coast = ndimage.gaussian_filter(land.astype("f"), 3.5)
    ground = 78 + 0.021 * metres + shade + grain * 0.45 - 56 * (1 - coast)
    water = (93 + grain - 0.003 * np.maximum(-z, 0) + 11 * np.exp(-dist / 42)
             - 59 * np.exp(-dist / 4))
    # Beyond the campaign sectors there is no transparent blue overlay.
    # Partially offset the native edge darkening at the limits of the viewport.
    axis = np.arange(w, dtype="f") * (GRID / w)
    edge = np.minimum(axis, GRID - axis)
    lift = 1 + 0.78 * np.exp(-(edge / 710000) ** 2)
    lift = np.maximum(lift[None, :], lift[:, None])
    rgb = np.empty((*land.shape, 3), "u1")
    for c, (earth, sea) in enumerate([(0, -6), (-9, -1), (-16, 4)]):
        rgb[:, :, c] = np.clip(lift * np.where(land, ground + earth, water + sea), 14, 225)
    for strip in (rgb[h:, :width], rgb[:, width:]):
        strip[:] = strip * np.array([0.41, 0.51, 0.63], "f")
    return Image.fromarray(rgb), field


def surface(field):
    """Use the packed height field for sector geometry, labels and game objects."""
    assert field.shape == (3840, 3840)

    def sample(xy):
        points = np.asarray(xy).reshape(-1, 2)
        coords = points.T[::-1] * (3840 / GRID) - 0.5
        values = ndimage.map_coordinates(field, coords, order=1, mode="nearest")
        return np.maximum(SEA, values * (43000.0 / 65535))

    return sample
