"""Offline Taiwan Strait artwork. Natural Earth 1:10m physical land, v5.1.1."""

import hashlib
import io
import json
import struct
import zipfile
import zlib

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

BOUNDS = 116.05, 19.95, 124.35, 28.55
SCALE = 4
WORLD = 1966080 * SCALE
# Square terrain, rounded up to a multiple of 24 for the 6x6 and 3x3
# geometry grids and the 24x24 spatial state database.
PLAY_WIDTH = 2799888 * SCALE
# Keep project coordinates local. Translate the playable rectangle into a
# larger terrain so the camera can aim at any edge without exposing the void.
OFFSET = 4608000
GRID = PLAY_WIDTH + 2 * OFFSET
GRID_SCALE = GRID / 1966080
SOURCE_HASH = "e547d749445eaa0964aba76738090ec88f5e63c4585122170f98c67a7ea922dc"
MAP_HASH = "fd9d993acc0e36b3ae9b4021b338810cc3bf66d4c642ed14cdee5f5104172cd4"


def pixel(lon, lat, size):
    w, s, e, n = BOUNDS
    return round((lon - w) / (e - w) * size), round((n - lat) / (n - s) * size)


def land_rings(path, bounds):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SOURCE_HASH:
        raise ValueError("Expected ne_10m_land.zip v5.1.1")
    with zipfile.ZipFile(path) as archive:
        shp = archive.read("ne_10m_land.shp")
    pos = 100
    while pos < len(shp):
        length = struct.unpack_from(">I", shp, pos + 4)[0] * 2
        pos += 8
        assert struct.unpack_from("<I", shp, pos)[0] == 5
        count, total = struct.unpack_from("<II", shp, pos + 36)
        starts = list(struct.unpack_from(f"<{count}I", shp, pos + 44)) + [total]
        points = np.frombuffer(shp, "<f8", total * 2, pos + 44 + count * 4).reshape(-1, 2)
        for i, j in zip(starts, starts[1:]):
            ring = points[i:j]
            x, y = ring.T
            w, s, e, n = bounds
            if x.max() < w or y.max() < s or x.min() > e or y.min() > n:
                continue
            yield ring
        pos += length


def land_mask(path, size, *, bounds=BOUNDS, project=pixel, width=None, rings=None):
    mask = Image.new("L", (size if width is None else width, size))
    draw = ImageDraw.Draw(mask)
    for ring in land_rings(path, bounds) if rings is None else rings:
        draw.polygon([project(a, b, size) for a, b in ring], 1)
    labels, _ = ndimage.label(np.asarray(mask), np.ones((3, 3)))
    # Only the contiguous mainland is red. All islands and the sea start blue.
    mainland = labels[size // 10, size // 10]
    assert mainland and labels[project(121, 24, size)[::-1]] != mainland
    return np.where(labels == mainland, 2, labels > 0).astype("uint8")


def base_colors(mask):
    """Legacy faction-colour palette for the offline editor previews."""
    size, columns = mask.shape
    rng = np.random.default_rng(1978)
    east = np.random.default_rng(1979)
    grain = np.zeros(mask.shape, dtype="f")
    for width, scale in [(24, 4), (120, 4), (420, 3), (1536, 5), (3072, 3)]:
        layer = rng.normal(0, scale, (width, width)).astype("f")
        # Extend the original noise field at the same spacing for a wider preview.
        if columns > size:
            extra = (columns - size) * width // size + 1
            layer = np.hstack((layer, east.normal(0, scale, (width, extra)).astype("f")))
        resized = Image.fromarray(layer).resize(
            (columns, size), Image.Resampling.BICUBIC, box=(0, 0, columns * width / size, width)
        )
        grain += np.asarray(resized)
    dist = ndimage.distance_transform_edt(mask == 0).astype("f")
    grain += 19 * np.exp(-dist / 65) * (mask == 0)
    grain += 13 * ((dist > 0) & (dist < 4))
    grain += 7 * ((np.indices(mask.shape)[0] % 256 == 0) | (np.arange(columns) % 256 == 0))
    colors = np.array([[44, 77, 99], [63, 127, 156], [155, 75, 63]], "f")
    return Image.fromarray(np.clip(colors[mask] + grain[:, :, None], 0, 255).astype("uint8"))


def wide_mask(physical, rings):
    from eastern import FRAME, SOURCE, WIDTH, sh

    h = 3072
    w = round(h * WIDTH / WORLD)
    rings = [*rings, *(p.exterior.coords for g in physical.values() for p in sh.get_parts(g))]
    mask = land_mask(SOURCE, h, width=w, bounds=FRAME, rings=rings)
    ownership = Image.fromarray(mask)
    ImageDraw.Draw(ownership).polygon([pixel(x, y, h) for x, y in physical["z44"].exterior.coords], 2)
    return np.asarray(ownership)


def art_key(plan):
    """The static terrain follows the frame divisions, never the road network."""
    from pathlib import Path

    inputs = [(z["geometry"], z["access"]) for z in plan["zones"]]
    digest = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode())
    for module in (__file__, Path(__file__).with_name("relief.py")):
        digest.update(Path(module).read_bytes())
    return digest.hexdigest()


def artwork(work, plan):
    from eastern import coastlines

    mask = wide_mask(*coastlines())
    h, w = mask.shape
    Image.fromarray(mask).save(work / "regions.png")
    from relief import render

    surface, field, frame = render(mask, plan["zones"])
    surface.resize((1536, 1536)).save(work / "apron.png")
    img = surface.crop(frame).resize((w, h))
    draw = ImageDraw.Draw(img)
    for lon, lat, name, anchor in [
        (120.66, 28.0, "WENZHOU", "lm"),
        (116.68, 23.36, "SHANTOU", "lm"),
        (119.30, 26.08, "FUZHOU", "lm"),
        (118.09, 24.48, "XIAMEN", "rm"),
        (121.56, 25.04, "TAIPEI", "lm"),
        (120.30, 22.63, "KAOHSIUNG", "lm"),
        (127.75, 26.28, "OKINAWA", "rm"),
    ]:
        x, y = pixel(lon, lat, h)
        draw.ellipse((x - 8, y - 8, x + 8, y + 8), fill="#f4efe3", outline="#192931", width=3)
        draw.text(
            (x + (18 if anchor == "lm" else -18), y),
            name,
            font=ImageFont.truetype("arialbd.ttf", 32),
            anchor=anchor,
            fill="#f6f3e9",
            stroke_width=3,
            stroke_fill="#243544",
        )
    img.resize((1458, 1024), Image.Resampling.LANCZOS).save(work / "preview.png")
    # Multiple of 12 for both tile hierarchies. Labels belong to the briefing only.
    return surface, field


def bc1(image):
    """Opaque RGB565 endpoints and nearest interpolated luminance per 4x4 block."""
    w, h = image.size
    blocks = (
        np.asarray(image).reshape(h // 4, 4, w // 4, 4, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 3)
    )
    light = blocks.sum(axis=2, dtype=np.int32)
    ids = np.arange(len(blocks))

    def endpoint(i):
        r, g, b = blocks[ids, i].astype(np.uint32).T
        return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)

    top, bottom = light.argmax(1), light.argmin(1)
    a, b = endpoint(top), endpoint(bottom)
    low, high = light[ids, bottom, None], light[ids, top, None]
    codes = ((light - low) * 3 + (high - low) // 2) // np.maximum(1, high - low)
    palette = np.array([[1, 3, 2, 0], [0, 2, 3, 1]], dtype=np.uint32)
    indices = palette[(a < b).astype(int)[:, None], codes]
    indices[a == b] = 0
    packed = (indices << np.arange(0, 32, 2, dtype=np.uint32)).sum(axis=1, dtype=np.uint32)
    return np.stack((np.maximum(a, b) | np.minimum(a, b) << 16, packed), axis=1).astype("<u4").tobytes()


def tgv(template, raws):
    count, name_len = struct.unpack_from("<HH", template, 24)
    assert count == len(raws)
    table = (28 + name_len + 3) // 4 * 4 + 16
    result = bytearray(template[:table]) + bytes(8 * count)
    result[table - 16 : table] = hashlib.md5(raws[-1]).digest()
    for i, raw in enumerate(raws):
        block = b"ZIPO" + struct.pack("<I", len(raw)) + zlib.compress(raw, 3)
        struct.pack_into("<I", result, table + 4 * i, len(result))
        struct.pack_into("<I", result, table + 4 * (count + i), len(block))
        result.extend(block)
        result.extend(bytes(-len(result) % 4))
        assert zlib.decompress(result[-(len(block) + (-len(block) % 4)) + 8 :]) == raw
    return bytes(result)


def tiles(img, table, chunk, cache):
    base, _, levels = struct.unpack_from("<III", table, 20)
    offset, length = struct.unpack_from("<II", table, 36)
    cells = [(1, 0, 0)]
    for level in range(levels):
        scale = 2**level
        for j in range(base):
            for i in range(base):
                cells.extend(
                    (base * scale, i * scale + x, j * scale + y)
                    for y in range(scale)
                    for x in range(scale)
                )
    assert length == len(cells) * 8
    out = bytearray(chunk[:4])
    index = bytearray(table)
    for k, cell in enumerate(cells):
        start, size = struct.unpack_from("<II", table, offset + 8 * k)
        src = chunk[start : start + size]
        if k:
            assert src[:12] == b"FAT0" + struct.pack("<II", 1, 16)
            src = src[16:]
        assert src[28:32] == b"DXT1"
        if cell not in cache:
            n, x, y = cell
            s = img.width // n
            tile = img.crop((x * s, y * s, (x + 1) * s, (y + 1) * s)).resize((512, 512))
            cache[cell] = tgv(
                src,
                [bc1(tile.resize((i, i))) for i in (4, 8, 16, 32, 64, 128, 256, 512)],
            )
        encoded = cache[cell]
        if k:
            encoded = b"FAT0" + struct.pack("<III", 1, 16, len(encoded)) + encoded
        struct.pack_into("<II", index, offset + 8 * k, len(out), len(encoded))
        out.extend(encoded)
        out.extend(chunk[:4])
    struct.pack_into("<I", index, 32, len(out))
    return bytes(index), bytes(out)


def restricted_stripes(zones, side):
    """Cut the two native LineAboveArea passes against permanent access limits."""
    from regions import sh, shape
    from shapely.affinity import translate

    region = sh.union_all([shape(z["geometry"]) for z in zones
                           if z["access"] in (side + "Blocked", "closed")])
    # Leave the neutral seam and the selectable border free of stripes.
    region = translate(region.buffer(-11500, quad_segs=2), OFFSET, OFFSET)
    normal = np.asarray((1, 1 if side == "red" else -1)) / np.sqrt(2)
    along = normal[::-1] * [1, -1]
    stripes = []
    for dist in range(-2 * GRID, 2 * GRID, 108000):
        axis = dist * normal
        line = sh.LineString([axis - 2*GRID*along, axis + 2*GRID*along])
        if line.intersects(region):
            stripes.append(line.buffer(5400, cap_style="flat"))
    return region.intersection(sh.union_all(stripes)), normal, along


def hatch(data, zones, sample):
    from regions import sh

    cells, parts, it, ib, vt, vb = (struct.unpack_from("<I", data, i)[0]
                                   for i in (88, 124, 136, 148, 156, 168))
    # The first TableGrid pass gives all 24 by 24 cell bounds in native order.
    grid = np.ndarray((576, 6), "<f4", data, cells, strides=(48, 4)).copy()
    tiles = sh.box(*grid[:, [0, 1, 3, 4]].T)
    # Reuse the two buffers, assigning the larger one to the wider restriction.
    layers = []
    # Tint by the side permitted to enter, keeping the interdiction itself intact.
    for side, material in (("red", 3), ("blue", 2)):
        stripes, normal, along = restricted_stripes(zones, side)
        ids = np.flatnonzero(sh.intersects(tiles, stripes))
        layers.append((len(ids), material, ids, stripes, normal, along))
    for layer, (part, first, end) in zip(sorted(layers, reverse=True), [(10, 759, 830), (11, 830, 864)]):
        count, material, ids, stripes, normal, along = layer
        assert struct.unpack_from("<4H", data, parts + 12*part) == (1, part-8, part, part)
        struct.pack_into("<H", data, parts + 12*part + 2, material)
        io, _, ni, _ = struct.unpack_from("<4I", data, it + 16*part)
        vo, _, nv, _ = struct.unpack_from("<4I", data, vt + 16*part)
        vertices = np.ndarray((nv, 6), "<f4", data, vb + vo)
        indices = np.ndarray(ni, "<u2", data, ib + io)
        indices.fill(0)
        if count > end-first:
            raise ValueError(f"禁入斜纹超出原版图层容量 ({count}/{end-first})")
        # Keep unique offsets even in unused cells. Zero-length entries in
        # this directory can hide the first real draw sharing their offset.
        extra = np.setdiff1d(np.arange(len(grid)), ids)[::-1][:end-first-count]
        v = ix = 0
        for cell, j in enumerate(np.union1d(ids, extra), first):
            offset = cells + 48*cell
            struct.pack_into("<6fH", data, offset, *grid[j], j)
            prev = v, ix
            if j not in ids:
                vertices[v:v+3, :3] = grid[j, :3]
                indices[ix:ix+3] = v
                v += 3
                ix += 3
            if j in ids:
                clipped = stripes.intersection(tiles[j])
                for poly in sh.get_parts(sh.constrained_delaunay_triangles(clipped)):
                    pts = sh.get_coordinates(sh.orient_polygons(poly))[:3]
                    if v+3 > nv or ix+3 > ni:
                        raise ValueError("禁入斜纹顶点超过原版缓冲区")
                    vertices[v:v+3, :2] = pts
                    vertices[v:v+3, 4] = pts @ along / 10800
                    vertices[v:v+3, 5] = (pts @ normal + 54000) % 108000 / 10800 - 4.5
                    indices[ix:ix+3] = [v, v+1, v+2]
                    v += 3
                    ix += 3
            struct.pack_into("<4I", data, offset+28, prev[0], v-prev[0], prev[1], ix-prev[1])
        if v:
            vertices[:v, 2] = sample(vertices[:v, :2])


def table_grid(source, zones, field):
    """Retain the two native TableGrid passes of the hash-locked v11 terrain."""
    data = bytearray(source)
    assert data[:8] == b"MESHPCPC" and struct.unpack_from("<II", data, 8) == (7, len(data))

    def table(at, stride):
        start, size, count = struct.unpack_from("<III", data, at)
        assert size == stride * count
        return start, count

    # Only materials 0 and 8 use TableGrid. The intervening passes are
    # donor-specific labels, boundaries and hatching. Clear these before
    # rebuilding the two restricted-area passes from the editor polygons.
    from scenario_io import Ndf

    start, length, count = struct.unpack_from("<III", data, 76)
    materials = Ndf(bytes(data[start:start+length]))
    grid = [i for i in range(count) if "TableGrid.png" in str(materials.read(i+1)[0])]
    assert grid == [0, 8]
    parts, count = table(124, 12)
    itable, _ = table(136, 16)
    vtable, _ = table(156, 16)
    ibase, ilen = struct.unpack_from("<II", data, 148)
    vbase, vlen = struct.unpack_from("<II", data, 168)
    retained, hidden = set(), set()
    for i in range(count):
        _, material, indices, vertices, _, _ = struct.unpack_from("<6H", data, parts + 12*i)
        off, size, n, fmt = struct.unpack_from("<4I", data, vtable + 16*vertices)
        assert off + size <= vlen and fmt == 0 and size == n * 24
        points = np.ndarray((n, 6), "<f4", data, vbase + off)
        points[:, :2] *= GRID_SCALE
        if material in grid:
            retained.add(indices)
            # The opaque grid backing must stop at the frame. Reproject UVs
            # on the clipped coordinates so the last cells don't get squeezed.
            xy = points[:, :2]
            axes = np.column_stack((xy, np.ones(n)))
            uv = np.linalg.lstsq(axes, points[:, 4:6], rcond=None)[0]
            assert np.max(np.abs(axes @ uv - points[:, 4:6])) < 0.0001
            np.clip(xy, OFFSET, (OFFSET + PLAY_WIDTH, OFFSET + WORLD), out=xy)
            points[:, 4:6] = xy @ uv[:2] + uv[2]
            # Preserve the original phase and orthogonal texel axes, with
            # the same fourfold scale as the playable map, not its padding.
            points[:, 4:6] *= GRID_SCALE / SCALE
        else:
            hidden.add(indices)
    assert not retained & hidden
    for i in hidden:
        off, size, n, fmt = struct.unpack_from("<4I", data, itable + 16*i)
        assert fmt == 1 and size == n * 2 and off + size <= ilen
        data[ibase + off:ibase + off + size] = bytes(size)

    # Per-cell bounds and the five roots of the StickerVeryLow directory.
    cells, count = table(88, 48)
    assert count == 1661
    boxes = np.ndarray((count, 6), "<f4", data, cells, strides=(48, 4))
    boxes[:, [0, 1, 3, 4]] *= GRID_SCALE
    for i, at in enumerate((262, 314, 356, 398, 440)):
        assert struct.unpack_from("<H", data, at+28)[0] == i
        box = np.frombuffer(data, "<f4", 6, at)
        box[[0, 1, 3, 4]] *= GRID_SCALE
    from relief import surface
    hatch(data, zones, surface(field))
    return bytes(data)


def scale_geometry(archive):
    """XY only. Table offsets refer to the hash-locked ClimbNarodnaia v11."""
    changes = {}

    def resize(name, offsets):
        key = "output\\" + name
        data = bytearray(archive.get(key))
        for i in offsets:
            x = struct.unpack_from("<f", data, i)[0]
            struct.pack_into("<f", data, i, x * GRID_SCALE)
        changes[key] = bytes(data)

    # Quantized vertices follow tile size. Each border LOD has four XYZ boxes.
    xy = [28, 32, 584, 588]
    borders = [
        start + 12 * i + axis for start in (3037676, 3053660) for i in range(8) for axis in (0, 4)
    ]
    resize("highdef.tms", xy + borders)
    resize("lowdef.tms", xy)
    resize(
        "mapinfo.win",
        [40, 44, *(116 + 7200 * i for i in range(5)), 29065, 29069, 29145, 29149],
    )
    resize("output.sdb", [37, 41, 45])
    key = "occlusioninfo_terrainonly.kdt"
    k = archive.get("output\\" + key)
    start, end = [246 + struct.unpack_from("<I", k, i)[0] for i in (116, 164)]
    resize(key, [84, 88] + [i + 4 for i in range(start, end, 8) if (k[i] & 3) < 2])
    return changes


def build_map(archive, target, work, plan):
    if hashlib.sha256(archive.data).hexdigest() != MAP_HASH:
        raise ValueError("Wrong strategic terrain template")
    img, height = artwork(work, plan)
    changes, cache = scale_geometry(archive), {}
    stickers = r"output\staticlevelbuildverylow.spkpc"
    changes[stickers] = table_grid(archive.get(stickers), plan["zones"], height)
    for level in ["highdef", "lowdef"]:
        a, b = [f"output\\{level}.tmst{suffix}_pc" for suffix in ("", "_chunk")]
        changes[a], changes[b] = tiles(img, archive.get(a), archive.get(b), cache)
    stream = io.BytesIO()
    img.resize((384, 384)).save(stream, format="PNG")
    for name in ["terrain", "terrainwithunit"]:
        changes[f"output\\{name}.png"] = stream.getvalue()
    key = r"output\heightfieldhighdef.tgv_pc"
    changes[key] = tgv(archive.get(key), [height.tobytes()])
    key = r"output\div_map.tgv_pc"
    # Constant BC3 material weights for sea and land.
    blocks = np.array(
        [
            list(bytes.fromhex(x))
            for x in (
                "736c000000000000637c0374aaaaaaaa",
                "4a20000000000000239c038caaaaaaaa",
            )
        ],
        "u1",
    )
    changes[key] = tgv(archive.get(key), [blocks[(height[::4, ::4] > 9830).astype(int)].tobytes()])
    archive.write(target, changes)
    check = type(archive)(target)
    for key in archive.entries:
        assert check.get(key) == changes.get(key, archive.get(key))
    (work / "terrain.sha256").write_text(art_key(plan))
    print("Verified 371 terrain entries", target)
