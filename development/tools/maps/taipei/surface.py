"""Build both terrain texture pyramids from the same city, water and forest masks."""

import struct
import sys
from pathlib import Path
from bake import LARGE, OUT, SOURCE
import cv2
import numpy as np
from PIL import Image

sys.path.append(str(Path(__file__).resolve().parents[4] / "campaign/tools"))
from terrain import bc1, tgv  # noqa: E402

W, H = (4096, 3072) if LARGE else (6144, 4096)


def ground():
    from scenario_io import Ndf

    n = Ndf((SOURCE / "Items.sav").read_bytes())
    masks = {
        key: np.zeros((H, W), dtype="u1")
        for key in ["trees", "town", "road", "airport", "bridge"]
    }
    for link in n.read(0)[0]["Items"]:
        item = n.read(link["ref"])[0]
        if "Positions" not in item:
            continue
        points = np.int32(
            np.rint(np.array(item["Positions"])[:, :2] / (640 if LARGE else 320))
        )
        desc = (
            item.get("SurfaceSceneryDescriptor") or item["SegmentSceneryDescriptors"][0]
        )
        if desc in ["Multifiller_Forest", "Selection_Zone", "Filler_Asphalt_Grey"]:
            k = {
                "Multifiller_Forest": "trees",
                "Selection_Zone": "town",
                "Filler_Asphalt_Grey": "airport",
            }[desc]
            cv2.fillPoly(masks[k], [points], 255)
        elif desc.startswith("Bezier_Road_"):
            cv2.polylines(
                masks["road"],
                [points],
                False,
                255,
                2 if desc.endswith("360cm") else 4,
                cv2.LINE_AA,
            )
        elif desc == "Multiline_BridgeAsphaltRoad":
            cv2.polylines(masks["bridge"], [points], False, 255, 4, cv2.LINE_AA)
    # Map cover into the dry green / ochre range of the stock Asia maps.
    z = np.asarray(Image.open(SOURCE / "HeightMap.png")) * (686 / 65535)
    elevation = cv2.resize(z.astype("f4"), (W, H), interpolation=cv2.INTER_LINEAR)
    wet = np.uint8(elevation < 35)
    rgb = np.asarray(Image.open(SOURCE / "Div_map.webp").convert("RGB"))
    sat = np.asarray(Image.open(OUT / "satellite.jpg").convert("RGB"))
    sat = np.pad(
        sat, ((18, 18), ((25, 25) if LARGE else (130, 130)), (0, 0)), mode="reflect"
    )
    tone = sat.astype("f4").mean(axis=2)
    detail = tone - cv2.GaussianBlur(tone, (0, 0), 12)
    veg = rgb[:, :, 1].astype("f4") - rgb[:, :, 0]
    # The preview image has a pale shoreline of its own. Remove it here so
    # that the only beach is the one derived from the final height field.
    urban = np.clip((10 - veg) / 15, 0, 1)
    src = np.float32([114, 112, 61]) + urban[:, :, None] * np.float32([13, 0, 26])
    src -= np.clip((veg - 14) / 25, 0, 1)[:, :, None] * np.float32([43, 31, 22])
    src += (rgb.mean(axis=2).astype("f4") - 120)[:, :, None] * 0.14
    src = cv2.GaussianBlur(src, (0, 0), 1.9)
    src = cv2.resize(src, (W, H), interpolation=cv2.INTER_LINEAR)
    margin = np.minimum(np.arange(W), np.arange(W)[::-1])
    edge_y = np.minimum(np.arange(H), np.arange(H)[::-1])
    inside = np.minimum(
        np.clip((margin - (8 if LARGE else 248)) / 64, 0, 1)[None, :],
        np.clip((edge_y - 12) / 32, 0, 1)[:, None],
    ).astype("f4")
    src[:] = src * inside[:, :, None] + np.float32([76, 87, 46]) * (
        1 - inside[:, :, None]
    )

    def shade(layer, color, strength=1):
        alpha = layer[:, :, None].astype("f4") * (strength / 255)
        src[:] += (np.float32(color) - src) * alpha

    # Stock Marine_3 uses separate soils at the treeline, in town and at the
    # waterline. Generate transitions for the local terrain and building masks.
    rng = np.random.default_rng(1337)
    patches = cv2.resize(
        rng.standard_normal((512, 768), dtype="f4"),
        (W, H),
        interpolation=cv2.INTER_CUBIC,
    )
    outskirts = cv2.GaussianBlur(masks["town"], (0, 0), 11)
    fringe = cv2.GaussianBlur(masks["trees"], (0, 0), 10)
    shade(outskirts, [133, 120, 93], 0.64)
    shade(fringe, [84, 82, 46], 0.75)
    shade(cv2.GaussianBlur(masks["trees"], (0, 0), 2), [55, 62, 32], 0.89)
    shade(masks["town"], [114, 106, 93], 0.88)
    # Bedrock on steep hillsides, a muted gravel strip along the low banks.
    dy, dx = np.gradient(z.astype("f4"))
    rock = np.clip((np.hypot(dx, dy) - 1.45) / 2, 0, 1)
    shade(cv2.resize(rock, (W, H)) * 255, [103, 94, 78], 0.74)
    # Vary dry bank width along the shoreline. Low slopes have exposed
    # alluvium. Steeper banks retain a narrow dark stone and wet-soil edge.
    outside = cv2.distanceTransform(1 - wet, cv2.DIST_L2, 5)
    metres = cv2.GaussianBlur(outside, (0, 0), 1.1) * ((35200 if LARGE else 26400) / W)
    undulation = cv2.resize(
        rng.standard_normal((80, 120), dtype="f4"),
        (W, H),
        interpolation=cv2.INTER_CUBIC,
    )
    width = (18 + undulation * 6 + patches * 2.1).clip(8, 34)
    bank = np.clip(1.5 - metres / width, 0, 1)
    meadow = np.clip((88 + undulation * 16 - metres) / 57, 0, 1)
    shade(meadow * 255, [90, 103, 54], 0.86)
    shade(bank * 255, [132, 120, 84], 0.88)
    shade(bank * cv2.resize(rock, (W, H)) * 255, [94, 92, 81], 0.85)
    shade(255 * np.clip((12 - metres + patches * 1.2) / 9, 0, 1), [81, 79, 60], 0.84)
    soil = (
        0.84
        + 0.08 * patches
        + 0.06 * undulation
        - 0.82 * bank
        - 0.64 * cv2.resize(rock, (W, H))
        - 0.53 * (outskirts / np.float32(255))
    )
    Image.fromarray((soil.clip(0, 1) * 255).astype("u1")).save(OUT / "soil.png")

    # The original field overlay is opaque. Preserve the local base colours,
    # especially in the city, woodland and along the waterline as LOD changes.
    def reduced(layer):
        return cv2.resize(
            layer, (2048, 1536 if LARGE else 1365), interpolation=cv2.INTER_AREA
        )

    coverage = np.maximum(reduced(outskirts), reduced(fringe)).astype("f4")
    opacity = 103 - 0.20 * coverage - 49 * reduced(bank) + 6 * reduced(undulation)
    tone = np.float32([132, 143, 138]) + (reduced(src) - [105, 104, 67]) * 0.32
    overlay = np.dstack((tone, opacity)).clip(0, 255).astype("u1")
    Image.fromarray(overlay).save(OUT / "land.png")
    del soil, meadow, metres, width, outside, undulation
    src += cv2.resize(detail, (W, H), interpolation=cv2.INTER_CUBIC)[:, :, None] * (
        0.32 - 0.24 * bank[:, :, None]
    )
    src += patches[:, :, None] * 2.8
    src += rng.standard_normal((H, W, 1), dtype="f4") * (4 + bank[:, :, None] * 5)
    # Dry verges frame asphalt. Roads here are clipped to the actual native bridge approaches.
    edge = cv2.dilate(
        masks["road"], cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    )
    shade(cv2.GaussianBlur(edge, (0, 0), 1.3), [114, 107, 82], 0.38)
    shade(masks["road"], [58, 56, 53], 0.98)
    shade(masks["airport"], [71, 73, 68])
    shoal = cv2.GaussianBlur(cv2.distanceTransform(wet, cv2.DIST_L2, 5), (0, 0), 1.5)
    shade(255 * (1 - np.exp(-shoal / 3.5)), [25, 49, 46])
    shade(masks["bridge"], [65, 60, 54], 0.98)
    result = Image.fromarray(src.clip(4, 213).astype("u1"))
    result.resize((1200, 900 if LARGE else 800), Image.Resampling.LANCZOS).save(
        OUT / "terrain-colour.png"
    )
    return result


def pyramid(pic, index, chunk, cache):
    nx, ny, levels = struct.unpack_from("<III", index, 20)
    offset, length = struct.unpack_from("<II", index, 36)
    layout = [None]
    for lev in range(levels):
        f = 1 << lev
        layout.extend(
            (nx * f, ny * f, i * f + x, j * f + y)
            for j in range(ny)
            for i in range(nx)
            for y in range(f)
            for x in range(f)
        )
    assert length == 8 * len(layout)
    out = bytearray(chunk[:4])
    table = bytearray(index)
    for i, cell in enumerate(layout):
        start, size = struct.unpack_from("<II", index, offset + 8 * i)
        data = chunk[start : start + size]
        if i:
            assert data[:4] == b"FAT0"
            data = data[16:]
        w, h = struct.unpack_from("<II", data, 8)
        levels = struct.unpack_from("<H", data, 24)[0]
        assert data[28:37] == b"DXT1_SRGB"
        key = (cell, w, h, levels)
        if key not in cache:
            tile = pic
            if cell:
                cols, rows, x, y = cell
                side = W // cols
                assert H // rows == side
                tile = pic.crop((x * side, y * side, (x + 1) * side, (y + 1) * side))
            tile = tile.resize((w, h), Image.Resampling.LANCZOS)
            slices = [
                bc1(
                    tile.resize(
                        (max(4, w >> j), max(4, h >> j)), Image.Resampling.BILINEAR
                    )
                )
                for j in reversed(range(levels))
            ]
            cache[key] = tgv(data, slices)
        packet = cache[key]
        if i:
            packet = b"FAT0" + struct.pack("<III", 1, 16, len(packet)) + packet
        struct.pack_into("<II", table, offset + 8 * i, len(out), len(packet))
        out.extend(packet)
    out.extend(chunk[:4])
    struct.pack_into("<I", table, 32, len(out))
    return bytes(table), bytes(out)


def build_pages(ed):
    pic = ground()
    cache = {}
    changes = {}
    for mode in ["highdef", "lowdef"]:
        table = "output\\" + mode + ".tmst_pc"
        chunk = "output\\" + mode + ".tmst_chunk_pc"
        changes[table], changes[chunk] = pyramid(
            pic, ed.get(table), ed.get(chunk), cache
        )
        print(mode, len(changes[chunk]), flush=True)
    return changes
