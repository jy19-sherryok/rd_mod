"""Build both terrain texture pyramids from the same city, water and forest masks."""

import struct
import sys
from pathlib import Path
from workspace import OUT
import cv2
import numpy as np
from PIL import Image

sys.path.append(str(Path(__file__).resolve().parents[4] / "compaign/tools"))
from terrain import bc1, tgv  # noqa: E402

W, H = 6144, 4096


def ground():
    from scenario_io import Ndf

    n = Ndf((OUT / "Taipei/Items.sav").read_bytes())
    masks = {
        key: np.zeros((H, W), dtype="u1")
        for key in ["trees", "town", "road", "airport", "bridge"]
    }
    for link in n.read(0)[0]["Items"]:
        item = n.read(link["ref"])[0]
        if "Positions" not in item:
            continue
        points = np.int32(np.rint(np.array(item["Positions"])[:, :2] / 320))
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
    z = np.asarray(Image.open(OUT / "Taipei/HeightMap.png")) * (686 / 65535)
    elevation = cv2.resize(z.astype("f4"), (W, H), interpolation=cv2.INTER_LINEAR)
    wet = np.uint8(elevation < 35)
    rgb = np.asarray(Image.open(OUT / "Taipei/Div_map.webp").convert("RGB"))
    sat = np.asarray(Image.open(OUT / "satellite.jpg").convert("RGB"))
    sat = np.pad(sat, ((18, 18), (130, 130), (0, 0)), mode="reflect")
    tone = sat.astype("f4").mean(axis=2)
    detail = tone - cv2.GaussianBlur(tone, (0, 0), 12)
    veg = rgb[:, :, 1].astype("f4") - rgb[:, :, 0]
    urban = np.clip((14 - veg) / 13, 0, 1)
    src = np.float32([114, 112, 61]) + urban[:, :, None] * np.float32([13, 0, 26])
    src -= np.clip((veg - 14) / 25, 0, 1)[:, :, None] * np.float32([43, 31, 22])
    src += (rgb.mean(axis=2).astype("f4") - 120)[:, :, None] * 0.23
    src = cv2.resize(src, (W, H), interpolation=cv2.INTER_LINEAR)
    margin = np.minimum(np.arange(W), np.arange(W)[::-1])
    edge_y = np.minimum(np.arange(H), np.arange(H)[::-1])
    inside = np.minimum(
        np.clip((margin - 248) / 64, 0, 1)[None, :],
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
    bank = np.clip((37.6 - elevation + patches * 0.23) / 2.3, 0, 1)
    shade(bank * 255, [145, 128, 94], 0.87)
    src += cv2.resize(detail, (W, H), interpolation=cv2.INTER_LINEAR)[:, :, None] * 0.29
    src += patches[:, :, None] * 4
    src += rng.standard_normal((H, W, 1), dtype="f4") * 6
    # Dry verges frame asphalt. Roads here are clipped to the actual native bridge approaches.
    edge = cv2.dilate(
        masks["road"], cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    )
    shade(edge, [120, 111, 90], 0.45)
    shade(masks["road"], [65, 60, 54], 0.94)
    shade(masks["airport"], [71, 73, 68])
    shoal = cv2.GaussianBlur(cv2.distanceTransform(wet, cv2.DIST_L2, 5), (0, 0), 1.5)
    shade(255 * (1 - np.exp(-shoal / 3.5)), [25, 49, 46])
    shade(masks["bridge"], [65, 60, 54], 0.98)
    result = Image.fromarray(src.clip(4, 213).astype("u1"))
    result.resize((1200, 800), Image.Resampling.LANCZOS).save(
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
