"""Render the strategic screenshot layer from the same TMST tiles as the battle."""

from functools import lru_cache
import mmap
import struct
import zlib

import numpy as np
from PIL import Image
from scipy import ndimage

import business as ub
import tactical as t


def terrain_colour(root):
    with (
        t.world_file(root).open("rb") as f,
        mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as raw,
    ):
        world = ub.Edat(t.Buffer(raw))
        table = world.get(r"output\lowdef.tmst_pc")
        chunk = world.get(r"output\lowdef.tmst_chunk_pc")
    nx, ny, levels = struct.unpack_from("<III", table, 20)
    offset, length = struct.unpack_from("<II", table, 36)
    # TMST level 0 contains a full resolution 512-pixel tile for each case.
    assert levels and length >= (nx * ny + 1) * 8
    canvas = Image.new("RGB", (nx * 512, ny * 512))
    for i in range(nx * ny):
        start, size = struct.unpack_from("<II", table, offset + (1 + i) * 8)
        packet = chunk[start : start + size]
        assert packet[:4] == b"FAT0"
        tile = packet[16:]
        assert tile[28:37] == b"DXT1_SRGB"
        w, h = struct.unpack_from("<II", tile, 8)
        assert w == h == 512
        count, name = struct.unpack_from("<HH", tile, 24)
        at = ((28 + name + 3) // 4) * 4 + 16
        pos = struct.unpack_from("<I", tile, at + 4 * (count - 1))[0]
        assert tile[pos : pos + 4] == b"ZIPO"
        pixels = zlib.decompressobj().decompress(tile[pos + 8 :])
        part = Image.frombytes("RGBA", (w, h), pixels, "bcn", 1)
        canvas.paste(part, ((i % nx) * w, (i // nx) * h))
    return canvas


@lru_cache(maxsize=12)
def overview(uid, w, h):
    import battle_export as ex
    import json
    from PIL import ImageDraw

    m = t.maps()[uid]
    root = m["root"]
    image = terrain_colour(root)
    imported = root.startswith("map_")
    if imported:
        with (
            t.world_file(root).open("rb") as stream,
            mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data,
        ):
            world = ub.Edat(t.Buffer(data))
            districts = json.loads(world.get(r"import\districts.json"))
        sx, sy = [v / u for v, u in zip(image.size, districts["extent"])]
        draw = ImageDraw.Draw(image, "RGBA")
        for district in districts["districts"]:
            for region in district["terrainRegions"]:
                if region["terrainMask"] != 256:
                    continue
                corners = [
                    (round(x * sx), round(y * sy)) for x, y in region["boundary"]
                ]
                draw.polygon([(x + 1, y + 1) for x, y in corners], (24, 20, 20, 185))
                draw.polygon(corners, (211, 201, 182, 228))
    rgb = np.asarray(image.resize((w, h), Image.Resampling.LANCZOS), dtype="f4")
    height = ex.terrain(root).astype("f4")
    z = np.asarray(Image.fromarray(height).resize((w, h), Image.Resampling.BILINEAR))
    gy, gx = np.gradient(ndimage.gaussian_filter(z, 1.35))
    relief = 1 + 0.28 * np.tanh((gx + gy) / 420)
    land = rgb * relief[:, :, None] * (1.16 if imported else 1.42)
    # World imports use a different height encoding from the stock naval maps.
    if imported or m["terrain"] in ("sea", "amphibious"):
        wet = z < (2601 if imported else 9000)
        d = ndimage.distance_transform_edt(wet)
        sea = np.full_like(rgb, (32, 36, 45))
        for color, span in [
            ((45, 81, 78), 27),
            ((118, 155, 133), 12),
            ((247, 226, 185), 4.5),
        ]:
            sea += (np.array(color) - sea) * np.exp(-((d / span) ** 1.5))[:, :, None]
        # A shallow shelf and directional ripples distinguish reefs from dry ground.
        rng = np.random.default_rng(139)
        noise = rng.standard_normal(d.shape, dtype="f4")
        foam = (noise + np.roll(noise, (1, -1), (0, 1))) * 0.5
        sea += (
            (2 + 11 * np.exp(-d / 18)) * foam + 65 * np.maximum(0, foam - 1.45) ** 2
        )[:, :, None]
        mix = np.clip(0.5 + (z - (2601 if imported else 9000)) / 200, 0, 1)[:, :, None]
        land = sea * (1 - mix) + land * mix
    y, x = np.ogrid[:h, :w]
    dist = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y))
    edge = 1 - 0.59 * np.exp(-dist / 17)
    return Image.fromarray(np.clip(land * edge[:, :, None], 0, 255).astype("u1"))
