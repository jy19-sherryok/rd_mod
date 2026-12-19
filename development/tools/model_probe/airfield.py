"""Extract a tiled outdoor stand from the user-supplied airport, in aircraft metres."""

from io import BytesIO
import zipfile, json, struct
from PIL import Image, ImageDraw, ImageFilter
import numpy as np
from flight_sources import art, out, ROOT

archive = ROOT / "model resources/international-airport-fictional-civil-airport.zip"


def read():
    with zipfile.ZipFile(archive) as z:
        b = z.read("source/airport-international.glb")
    n = struct.unpack_from("<I", b, 12)[0]
    return json.loads(b[20 : 20 + n]), memoryview(b)[28 + n :]


g, data = read()


def buf(i):
    r = g["bufferViews"][i]
    return data[r["byteOffset"] : r["byteOffset"] + r["byteLength"]]


def arr(i):
    a = g["accessors"][i]
    return np.frombuffer(
        buf(a["bufferView"]),
        {5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]],
    ).reshape(a["count"], -1)


def image(i):
    p = g["materials"][i]["pbrMetallicRoughness"]
    if "baseColorTexture" in p:
        j = g["textures"][p["baseColorTexture"]["index"]]["source"]
        return Image.open(BytesIO(buf(g["images"][j]["bufferView"]))).convert("RGB")


def parts(i, m=np.eye(4), root=True):
    n = g["nodes"][i]
    if not root and "matrix" in n:
        m = m @ np.reshape(n["matrix"], (4, 4)).T
    if "mesh" in n:
        for p in g["meshes"][n["mesh"]]["primitives"]:
            at = p["attributes"]
            v = arr(at["POSITION"]) @ m[:3, :3].T + m[:3, 3]
            v = v[:, [0, 2, 1]] * [1, -1, 1]
            idx = (
                arr(p["indices"]).reshape(-1, 3)
                if "indices" in p
                else np.arange(len(v)).reshape(-1, 3)
            )
            uv = arr(at["TEXCOORD_0"]) if "TEXCOORD_0" in at else v[:, :2] * 0
            yield p["material"], v[idx], uv[idx]
    for j in n.get("children", []):
        yield from parts(j, m, False)


def apron_tile(rng):
    # The original 24 m texture represents nine concrete panels.
    tex = np.tile(np.asarray(image(14).resize((384, 384)), float), (5, 5, 1))
    size = len(tex)
    for j in range(0, size, 128):
        for i in range(0, size, 128):
            tex[i : i + 128, j : j + 128] += rng.normal(0, 4)
    stains = Image.new("L", (size, size))
    draw = ImageDraw.Draw(stains)
    for _ in range(560):
        x, y = rng.integers(size, size=2).tolist()
        r = int(rng.integers(1, 20))
        draw.ellipse(
            (x - r, y - r / 2, x + r, y + r / 2), fill=int(rng.integers(8, 38))
        )
    for y in [-42, 42]:
        draw.line((0, 960 + y, 1920, 960 + y), 18, 10)
    for _ in range(36):
        x, y = rng.normal([960, 960], [142, 60]).astype(int).tolist()
        draw.ellipse((x - 14, y - 9, x + 14, y + 9), int(rng.integers(10, 44)))
    tex -= np.asarray(stains.filter(ImageFilter.GaussianBlur(5)))[..., None]
    road = Image.fromarray(np.clip(tex * 0.86 + [4, 7, 9], 0, 255).astype("uint8"))
    d = ImageDraw.Draw(road)
    for x in range(55, 1850, 106):
        y = int(rng.integers(80, 1810))
        d.line(
            [(x + i * 5, y + int(rng.normal(0, 2)) + i * 2) for i in range(10)],
            (69, 70, 65),
            1,
        )
    gold = (196, 155, 63)
    for y in (120, 1800):
        for offset in (-6, 6):
            d.line((0, y + offset, size, y + offset), gold, 3)
    for y in (230, 1690):
        for x in range(12, size, 50):
            d.line((x, y, x + 24, y), (182, 180, 156), 3)
    d.line((0, 960, size, 960), (57, 59, 55), 7)
    d.line((0, 960, size, 960), gold, 4)
    for x in (340, 1580):
        d.arc((x - 180, 600, x + 180, 960), 90, 180, gold, 4)
        d.line((x - 180, 780, x - 180, 0), gold, 4)
    a = np.array(road, dtype="f")
    a += rng.normal(0, 4, (*a.shape[:2], 1)).astype("f")
    return Image.fromarray(np.clip(a, 0, 255).astype("uint8"))


def paving(rng, w, h, color):
    # Low-frequency repairs, aggregate and rain-darkened expansion cracks.
    a = np.broadcast_to(np.array(color, dtype="f"), (h, w, 3)).copy()
    for scale, amp in ((128, 7), (30, 4), (6, 3), (1, 9)):
        noise = rng.normal(128, amp, (max(1, h // scale), max(1, w // scale))).astype(
            "uint8"
        )
        a += (np.array(Image.fromarray(noise).resize((w, h)), dtype="f") - 128)[
            :, :, None
        ]
    return Image.fromarray(a.clip(0, 255).astype("uint8"))


def runway(rng):
    """One 16 px/m strip from x=-60 through 180. Repeat the last 120 m."""
    road = paving(rng, 3968, 960, (78, 80, 81))
    d = ImageDraw.Draw(road)
    for y in range(0, 960, 96):
        d.line((0, y, road.width, y), (61, 63, 65), 2)
        for x in range(64 if y % 192 else 0, road.width, 240):
            d.line((x, y, x, y + 96), (66, 66, 65), 1)
    for _ in range(180):
        x, y = rng.integers([0, 0], road.size)
        d.line([(int(x + 5*i), int(y + rng.normal(0, 1.5) + i)) for i in range(11)],
               (55, 56, 55), 1)
    white = (198, 197, 184)
    for y in (46, 914):
        d.rectangle((0, y-4, road.width, y+3), white)
    # Original threshold artwork in runway metres, not normalised UVs.
    def xy(x, y):
        return round(320 + x*2/3), round(y*2/3)

    d.rectangle([xy(152, 85), xy(199, 1355)], white)
    for i in range(8):
        for sign in (-1, 1):
            y = 720 + sign * (66 + i * 76)
            d.rectangle([xy(235, y-21), xy(815, y+21)], white)
    for y in (607, 833):
        left = 1310 if y == 833 else 1160
        d.line([xy(x, y+h) for x, h in [
            (left+30, -63), (1398, -63), (1428, -33), (1428, 33),
            (1398, 63), (left+30, 63), (left, 33), (left, -33), (left+30, -63)
        ]], white, 18, joint="curve")
    d.line([xy(x, y) for x, y in [(1310, 770), (1310, 896), (1188, 896),
                                   (1160, 865), (1160, 770)]], white, 18)
    d.rectangle((898, 475, 1031, 484), white)
    # Phase repeats every 60 m. The tile boundary crosses a solid stroke.
    for x in range(1540, road.width, 960):
        d.rectangle((x, 475, x+479, 484), white)
    marks = Image.new("L", road.size)
    pen = ImageDraw.Draw(marks)
    for _ in range(1100):
        x = int(rng.integers(-420, road.width))
        y = int(rng.normal(rng.choice([429, 531, 480]), 17))
        pen.line((x, y, x + int(rng.integers(16, 450)), y + int(rng.normal(0, 1.4))),
                 int(rng.integers(7, 39)), int(rng.integers(1, 5)))
    wear = np.asarray(marks.filter(ImageFilter.GaussianBlur(1.05)), dtype="f")
    wear += (rng.random(wear.shape) < .042)*26 + rng.normal(0, 3, wear.shape)
    a = (np.array(road, dtype="f") - wear[..., None]).clip(18, 255)
    # Use the same continuation on both sides of the repeat, even for skid marks.
    t = np.linspace(0, 1, 256, dtype="f")
    mix = (t*t*(3-2*t))[None, :, None]
    join = a[:, 3712:]*(1-mix) + a[:, 1792:2048]*mix
    a[:, 1792:2048] = join
    a[:, 3712:] = join
    assert np.array_equal(a[:, 1792:2048], a[:, 3712:])
    for at in (1919, 1920, 3839, 3840):
        assert np.mean(a[475:485, at]) > 136
    return Image.fromarray(a[:, :3840].astype("uint8"))


def margins(rng):
    grass = paving(rng, 1920, 432, (108, 108, 77))
    d = ImageDraw.Draw(grass)
    for _ in range(22000):
        x, y = map(int, rng.integers([0, 0], [1920, 432]))
        d.line(
            (x, y, x + int(rng.integers(2, 14)), y + 1),
            [(122, 122, 86), (94, 97, 70), (97, 95, 67)][int(rng.integers(3))],
        )
    strip = grass.copy()
    strip.paste(paving(rng, 1920, 106, (97, 95, 87)))
    strip.paste(paving(rng, 1920, 42, (139, 131, 109)), (0, 106))
    d = ImageDraw.Draw(strip)
    for y in (32, 40):
        d.line((0, y, 1920, y), (186, 148, 64), 4)
    for y in [161, 186]:
        d.line((0, y, 1920, y), (135, 133, 119), 4)
    d.rectangle((0, 164, 1920, 183), (70, 70, 64))
    for x in range(0, 1920, 12):
        d.line((x, 164, x, 183), (112, 111, 104), 4)
    for x in range(0, 1920, 240):
        d.line((x, 0, x, 107), (62, 62, 60), 2)
    shoulder = np.asarray(strip)
    assert 65 < shoulder[45:100].mean() < 130 and shoulder[110:145].mean() > 90
    turf = paving(rng, 880, 880, (107, 109, 80))
    # Separate isotropic turf instead of stretching narrow verge strokes.
    a = np.asarray(turf).astype(float)
    for axis in (0, 1):
        edge = (a[:44]+a[-44:])*.5
        fade = np.linspace(0, 1, 44)[:, None, None]
        a[:44] = edge*(1-fade) + a[:44]*fade
        a[-44:] = edge*fade + a[-44:]*(1-fade)
        a = a.swapaxes(0, 1)
    return Image.fromarray(a.astype("uint8")), strip


def perimeter(emit):
    """Graded turf outside the operational area, including the two rear gaps."""
    # Perimeter starts on the paved area's boundary. Extrude successive
    # rings outward, with a shallow ridge before the untextured map horizon.
    rim = []
    for a, b, count in (
        ((-180, -300), (780, -300), 32),
        ((780, -300), (780, 300), 20),
        ((780, 300), (-180, 300), 32),
        ((-180, 300), (-180, -300), 20),
    ):
        rim.extend(np.linspace(a, b, count, endpoint=False))
    rim = np.array(rim)
    v = (rim - [300, 0]) / [480, 300]
    p = np.arange(len(rim)) * 2 * np.pi / len(rim)
    relief = 1 + 0.27 * np.sin(9 * p) + 0.1 * np.cos(15 * p) + 0.17 * np.cos(5 * p)
    for dist, height in ((0, 0), (38, 1), (85, 9), (135, 21), (195, 13), (248, -6)):
        band = np.column_stack((rim + v * dist, 1.25 + relief * height))
        if dist:
            faces = np.stack(
                (prev, band, np.roll(band, -1, axis=0), np.roll(prev, -1, axis=0)),
                axis=1,
            )
            corners = [0, 1, 2, 0, 2, 3]
            tris = faces[:, corners].reshape(-1, 3, 3)
            # One world projection across all 104 sectors. Mapping the
            # whole field to every trapezoid gives radiating stripes.
            uv = 1976 + (tris[:, :, :2] - [300, 0])*[.58, -.76]
            assert np.all((1536 < uv) & (uv < 2416))
            emit(tris, uv)
        prev = band


def prepare():
    rng = np.random.default_rng(164)
    atlas = Image.new("RGB", (4096, 4096), (81, 87, 84))

    def tile(im, x, y):
        atlas.paste(
            Image.fromarray(
                np.pad(np.array(im), ((8, 8), (8, 8), (0, 0)), mode="edge")
            ),
            (x - 8, y - 8),
        )

    road = np.array(runway(rng))
    # Continue the period into the texture gutter for filtered mip samples.
    tile(Image.fromarray(np.hstack([road, road[:, 1920:1984]])), 16, 16)
    tile(apron_tile(rng).resize((1408, 1408)), 16, 1008)
    grass, strip = margins(rng)
    tile(grass.resize((880, 880)), 1536, 1536)
    tile(strip.resize((1920, 480)), 1536, 1008)
    v_all = []
    t_all = []

    def emit(v, uv):
        v_all.append(v)
        t_all.append(uv / 4096 * [1, -1] + [0, 1])

    def surface(x, y, w, h, u, b, du, dv):
        # Use matching edge samples instead of T-junctions between large
        # plates. Grade only the margins, clear of the display wheelbase.
        nx, ny = w // 10, h // 15
        grid = np.indices((nx, ny)).reshape(2, -1).T
        unit = ((xy[None] + grid[:, None, None, :]) / [nx, ny]).reshape(-1, 3, 2)
        pos = unit * [w, h] + [x - w / 2, y - h / 2]
        dx = np.maximum((-pos[..., 0] - 40) / 40, (pos[..., 0] - 40) / 180)
        dy = (np.abs(pos[..., 1]) - 30) / 30
        height = 1.25 * np.clip(np.maximum(dx, dy), 0, 1)
        emit(np.dstack((pos, height)), unit * [du, -dv] + [u, b + dv])

    # Use the original upward apron plate as a clip template. Tile at concrete scale.
    _, plate, _ = next(p for p in parts(17) if p[0] == 14)
    xy = (plate[:, :, :2] - plate[:, :, :2].min((0, 1))) / np.ptp(
        plate[:, :, :2], (0, 1)
    )
    # The aircraft pivot sits on the centre stripe just after the threshold.
    surface(0, 0, 120, 60, 16, 16, 1920, 960)
    for i in range(6):
        surface(120 + 120 * i, 0, 120, 60, 1936, 16, 1920, 960)
    surface(-120, 0, 120, 60, 16, 1360, 1408, 704)
    for col in range(8):
        x = col * 120 - 120
        for side in (-1, 1):
            if col == 0:
                surface(
                    x, 45 * side, 120, 30, 16, 1008 if side > 0 else 2064, 1408, 352
                )
            else:
                surface(
                    x,
                    45 * side,
                    120,
                    30,
                    1536,
                    1488 if side > 0 else 1008,
                    1920,
                    -480 * side,
                )
            for row in (1, 2):
                y = side * row * 120
                if col >= 5 or (col >= 3 and side == -1):
                    surface(x, y, 120, 120, 1536, 1536, 880, 880)
                else:
                    surface(x, y, 120, 120, 16, 1008, 1408, 1408)
    perimeter(emit)
    ground_count = sum(map(len, v_all))
    used = {}

    def place(i, x, y, degrees, scale=1):
        assert i in (819, 830, 838, 844, 850, 856, 876, 966, 986, 998, 183, 801)
        a = np.radians(degrees)
        rot = np.array(
            [[np.cos(a), np.sin(a), 0], [-np.sin(a), np.cos(a), 0], [0, 0, 1]]
        )
        for j, v, uv in parts(i):
            v = v @ rot * scale
            # Drop sealed underside caps resting exactly on the apron.
            mask = v[:, :, 2].max(1) > 0.007
            if i in (838, 844, 850):
                if j == 46:
                    mask &= np.ptp(v[:, :, 2], axis=1) > 0.001
                if j == 41:
                    mask &= ~np.isclose(v[:, :, 2], 24.0).all(axis=1)
            if not mask.any():
                continue
            if j not in used:
                q = len(used)
                x0, y0 = 16 + (q % 10) * 400, 2460 + (q // 10) * 400
                assert y0 + 384 < 4096
                used[j] = (x0, y0)
                p = g["materials"][j]["pbrMetallicRoughness"]
                shade = np.array(p.get("baseColorFactor", [1] * 4)[:3]) ** 0.45
                im = image(j)
                if im:
                    repeat = {
                        46: (7, 3),
                        41: (4, 1),
                        47: (3, 3),
                        53: (2, 1),
                        48: (3, 1),
                    }.get(j, (1, 1))
                    a = np.tile(
                        np.array(im.resize((380 // repeat[0], 380 // repeat[1]))),
                        (repeat[1], repeat[0], 1),
                    )
                    a = np.asarray(Image.fromarray(a).resize((380, 380))) * shade
                else:
                    a = np.broadcast_to(255 * shade, (380, 380, 3))
                noise = (
                    np.asarray(
                        Image.fromarray(
                            rng.normal(127, 9, (10, 110)).astype("uint8")
                        ).resize((380, 380)),
                        float,
                    )
                    - 127
                )
                grime = (np.linspace(0, 1, 380) ** 6)[:, None] * 28
                if j == 37:
                    a = np.broadcast_to([49, 69, 76], a.shape)
                a = (
                    a * 0.79
                    + [5, 9, 10]
                    + (noise * 0.68 - grime + rng.normal(0, 2, (380, 380)))[..., None]
                )
                tile(Image.fromarray(a.clip(5, 228).astype("uint8")), x0, y0)
            uv = (uv - uv.min((0, 1))) / np.maximum(1, np.ptp(uv, (0, 1)))
            emit(v[mask] + [x, y, 1.253], used[j] + uv[mask] * 379)

    for i, x in enumerate((-106, 6, 118, 230)):
        place(838 + 6 * (i % 3), x, 161, 0)
    for i, x in enumerate((-101, 11, 123)):
        place(838 + 6 * (i % 3), x, -160, 180)
    place(844, -133, 3, 90)
    place(819, 310, 103, -25, 0.82)
    place(830, 367, 151, 0)
    place(856, -83, -238, 180)
    place(876, -26, -244, 180)
    place(966, 40, 254, 0)
    for x, y in [(81, 86), (-71, 85), (-72, -82), (81, -82), (259, 90), (190, -88)]:
        place(998, x, y, 0, 0.84)
        place(986, x + 9, y, 0)
    for x, y in [(-52, 67), (37, 72), (-46, -74), (89, 96)]:
        place(183, x, y, 0)
    v, t = np.vstack(v_all), np.vstack(t_all)
    # Coplanar source box caps may be shared between contiguous sections.
    a, b, c = v.transpose(1, 0, 2)
    n = np.cross(b - a, c - a)
    assert np.all(n[:ground_count, 2] > 0)
    _, idx = np.unique(v.reshape(-1, 3).round(5), axis=0, return_inverse=True)
    _, keep = np.unique(np.sort(idx.reshape(-1, 3), axis=1), axis=0, return_index=True)
    keep = np.sort(keep[np.linalg.norm(n[keep], axis=1) > 1e-7])
    print("Stand", len(v), len(keep), len(used), np.ptp(v, (0, 1)))
    assert np.all((t >= 0) & (t <= 1))
    # Check every triangle corner on the runway against the metre grid.
    px = np.vstack(t_all[:7]) * [4096, -4096] + [0, 4096]
    world = np.vstack(v_all[:7])
    assert np.allclose(px[..., 1], 496 - 16*world[..., 1], atol=.001, rtol=0)
    assert np.allclose(np.diff(px[..., 0]), 16*np.diff(world[..., 0]), atol=.001, rtol=0)
    # Suppress single-texel shimmer in aggregate, metal cladding and gratings.
    atlas.filter(ImageFilter.GaussianBlur(0.72)).save(
        art / "APRON_paint.png", compress_level=3
    )
    np.savez(out / "APRON-air.npz", v=v[keep], t=t[keep])


if __name__ == "__main__":
    prepare()
