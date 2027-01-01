"""Retarget static uniform sections to the Lu Zhandui animation bind pose."""

from weapon_targets.riflemen import MESHES
from scipy.spatial import cKDTree
from pathlib import Path
import numpy as np, json, struct, io
from PIL import Image
from scipy.sparse import coo_matrix, csgraph
from model_sources import SOLDIER

dr = SOLDIER
out = Path("development/build/modeling/people/local")


def parts(n):
    p = next((dr / "Open3D").glob(f"01*/S{n:02}*.glb"))
    b = p.read_bytes()
    sz = struct.unpack_from("<I", b, 12)[0]
    j = json.loads(b[20 : 20 + sz])

    def block(i):
        v = j["bufferViews"][i]
        q = 28 + sz + v.get("byteOffset", 0)
        return b[q : q + v["byteLength"]]

    def attr(i):
        a = j["accessors"][i]
        return np.frombuffer(
            block(a["bufferView"]),
            dtype={5123: "u2", 5125: "u4", 5126: "f"}[a["componentType"]],
        )

    for mesh in j["meshes"]:
        if mesh["name"].startswith("Gear"):
            continue
        for k, r in enumerate(mesh["primitives"]):
            V = attr(r["attributes"]["POSITION"]).reshape(-1, 3).astype(float)
            F = attr(r["indices"]).astype(int).reshape(-1, 3)
            mat = j["materials"][r["material"]]["pbrMetallicRoughness"]
            if "baseColorTexture" in mat:
                a = j["textures"][mat["baseColorTexture"]["index"]]["source"]
                im = Image.open(
                    io.BytesIO(block(j["images"][a]["bufferView"]))
                ).convert("RGB")
            else:
                im = Image.new("RGB", (4, 4), (65, 70, 54))
            uv = (
                attr(r["attributes"]["TEXCOORD_0"]).reshape(-1, 2)
                if "TEXCOORD_0" in r["attributes"]
                else np.zeros((len(V), 2))
            )
            yield (k if mesh["name"].startswith("Body") else 5), V, F, uv, im


def shells(V, F):
    _, ind = np.unique(V.round(5), axis=0, return_inverse=True)
    a = ind.ravel()[F]
    ix = csgraph.connected_components(
        coo_matrix(
            (np.ones(len(a) * 3), (a.ravel(), a[:, [1, 2, 0]].ravel())),
            shape=(ind.max() + 1,) * 2,
        ),
        directed=False,
    )[1][ind.ravel()]
    return sorted([np.where(ix == i)[0] for i in np.unique(ix)], key=len, reverse=True)


from functools import lru_cache

donor = np.load(out / "base.npz")
dv, df, dw = donor["v"], donor["f"], donor["weights"]
atlas = Path("development/build/modeling/toolkit-workspace/imports/wz8")


def bone(v, i):
    w = np.zeros((len(v), 41))
    w[:, i] = 1
    return w


def skin(v, allowed):
    ix = np.where(np.isin(dw.argmax(1), allowed))[0]
    d, j = cKDTree(dv[ix]).query(v, k=10)
    w = (dw[ix[j]] / (0.032 + d[:, :, None]) ** 2).sum(1)
    w[:, ~np.isin(np.arange(41), allowed)] = 0
    return w / w.sum(1, keepdims=True)


def channels(k, im, n):
    pix = np.array(im.resize((512, 512), Image.Resampling.LANCZOS), float)
    mid = pix.mean(2, keepdims=True)
    if n == 15 and k == 0:
        pix = facepaint(pix)
    elif n == 15:
        pix = mid * np.array([0.36, 0.39, 0.417]) + 10
    else:
        pix = pix * 0.77 + mid * 0.11 + 6
    return Image.fromarray(np.clip(pix, 0, 242).astype("uint8"))


def legs(src, f, v):
    # Separate the two boot/calf islands below the crotch before reposing.
    # The original poses include a long stride and one boot crosses X=0.
    lower = f[(src[f, 1] < 0.64).all(1)]
    parts = shells(src, lower)
    feet = sorted(
        [ix for ix in parts if len(ix) > 120 and src[ix, 1].min() < 0.05],
        key=lambda ix: src[ix, 0].mean(),
    )
    assert len(feet) == 2
    side = np.zeros(len(src), int)
    for sign, ix in zip((1, -1), feet):
        side[ix] = sign
    other = side == 0
    ix = np.flatnonzero(~other)
    side[other] = side[ix[cKDTree(src[ix]).query(src[other])[1]]]
    # Use the same side for the separate knee pads, straps and boot shells.
    for part in parts:
        if len(part) > 1:
            side[part] = 1 if side[part].sum() > 0 else -1
    weights = skin(v, [2, 32, 33, 34, 35, 36, 37, 38, 39])
    for sign, ix in zip((1, -1), feet):
        mask = side == sign
        sole = v[ix][v[ix, 1] < 0.24][:, [0, 2]]
        center = (sole.max(0) + sole.min(0)) / 2
        direction = np.linalg.eigh(np.cov(sole.T))[1][:, -1]
        if direction[0] < 0:
            direction = -direction
        angle = np.arctan2(direction[1], direction[0])
        x, h, z = v[mask].T
        fade = np.clip((1.78 - h) / 1.15, 0, 1)
        turn = angle * np.clip((1.23 - h) / 0.87, 0, 1)
        a, b = x - center[0], z - center[1]
        v[mask, 0] = a * np.cos(turn) + b * np.sin(turn) + center[0] * (1 - fade)
        v[mask, 2] = (
            -a * np.sin(turn)
            + b * np.cos(turn)
            + center[1] * (1 - fade)
            + sign * 0.362 * fade
        )
        bones = [36, 37, 38, 39] if sign == 1 else [32, 33, 34, 35]
        w = skin(v[mask], bones)
        # Nearest donor vertices may still have blended weights around the toes.
        # Keep the pelvis blend only above the knee, never across the two shins.
        blend = np.clip((h - 1.39) / 0.36, 0, 1)[:, None]
        weights[mask] = weights[mask] * blend + w * (1 - blend)
        assert not weights[mask][h < 1.39][
            :, [j for j in range(41) if j not in bones]
        ].any()
    return weights


def facepaint(pix):
    # Brush strokes on the cheek UV islands. Keep eyes and lips clear.
    from PIL import ImageDraw, ImageFilter

    mask = Image.new("L", (512, 512))
    draw = ImageDraw.Draw(mask)
    for pts in [
        [(111, 200), (147, 220), (205, 255), (223, 277), (182, 273), (118, 242)],
        [(121, 258), (155, 267), (192, 292), (164, 304), (128, 286)],
        [(288, 271), (326, 235), (393, 196), (387, 239), (341, 265), (299, 283)],
        [(314, 295), (351, 264), (387, 249), (383, 281), (336, 305)],
        [(147, 77), (196, 78), (241, 146), (201, 136)],
        [(227, 78), (264, 80), (290, 130), (260, 124)],
    ]:
        draw.polygon(pts, fill=255)
    rng = np.random.default_rng(15)
    a = np.array(mask.filter(ImageFilter.GaussianBlur(1.8))) / 255
    a = np.clip(a * rng.normal(0.99, 0.07, a.shape), 0, 1)[:, :, None]
    pigment = np.array([202, 210, 213]) + (pix.mean(2, keepdims=True) - 90) * 0.32
    return pix * (1 - a) * 0.83 + a * pigment


def level_marine(raw):
    """Use the same helmet's upright fit on S15 to undo S08's baked firing pose."""
    from scipy.spatial.transform import Rotation

    def helmet(items):
        return next((v, uv) for k, v, _, uv, _ in items if k == 5 and len(v) > 300)

    a, uv = helmet(raw)
    b, target = helmet(parts(15))
    distance, index = cKDTree(target).query(uv)
    use = (distance < 1e-5) & (a[:, 1] > 1.61)
    x, y = a[use], b[index[use]]
    rot, residual = Rotation.align_vectors(y - y.mean(0), x - x.mean(0))
    assert len(x) > 300 and residual / np.sqrt(len(x)) < 0.001
    scalp = next(v for k, v, *_ in raw if k == 0)
    anchor = (scalp.min(0) + scalp.max(0)) / 2
    top = x.mean(0)
    for k, v, *_ in raw:
        if k == 0 or (k == 5 and len(v) > 300):
            aligned = rot.apply(v - top) + top
            # Blend only the neck into the original collar. The chin and straps
            # must follow the rigid helmet, including the lower edge of the jaw.
            t = np.clip((v[:, 1] - 1.475) / 0.075, 0, 1)[:, None] if k == 0 else 1
            aligned[:, [0, 2]] += anchor[[0, 2]] - top[[0, 2]]
            v[:] += (aligned - v) * t


@lru_cache(None)
def model(n):
    raw = list(parts(n))
    if n == 8:
        level_marine(raw)

    def main(idx):
        return next(x[1] for x in raw if x[0] == idx)

    pants = 2 if n >= 31 else 3
    leg = main(pants)
    scalp = main(0)
    hi = scalp.max(0)[1] + 0.016
    hip = np.median(leg[leg[:, 1] > 0.87], axis=0)
    hip[0] = (leg[:, 0].max() + leg[:, 0].min()) / 2
    hip[2] = (np.quantile(leg[:, 2], 0.10) + np.quantile(leg[:, 2], 0.90)) / 2
    head = (scalp.max(0) + scalp.min(0)) * 0.5
    src = main(1)
    centre = np.median(src[src[:, 1] > 1.40], axis=0)
    centre[0] = (head[0] + hip[0]) * 0.5
    centre[2] = head[2] - 0.045

    # Armature X forward, Y up, right arm along positive Z.
    def place(v):
        h = v[:, 1]
        x, z = [
            np.interp(h, [0.0, 0.96, 1.39, 1.56], [hip[j], hip[j], centre[j], head[j]])
            for j in [0, 2]
        ]
        return np.column_stack(
            (
                (v[:, 2] - z) * 2.12,
                np.interp(h, [0, 0.95, 1.45, hi], [0, 2.04, 3.12, 3.875]),
                (x - v[:, 0]) * 2.10,
            )
        )

    pieces = []
    pic = Image.new("RGB", (2048, 1024), (44, 49, 44))
    for k, src, f, uv, im in raw:
        if k == 5 and len(src) < 300:
            continue
        if k == (3 if n >= 31 else 2):
            continue
        if k == 1 and n >= 31:
            # Sleeves are fused to the undershirt in this pair. The second
            # closed shell is the vest. Use the native shoulder skin below it.
            f = f[~np.isin(f[:, 0], shells(src, f)[0])]
        v = place(src)
        if k == pants:
            weights = legs(src, f, v)
        elif k == 1:
            weights = skin(v, [2, 3, 4, 5])
        else:
            weights = bone(v, 6)
            neck = v[:, 1] < 3.33
            weights[neck] = skin(v[neck], [4, 5, 6])
        tile = channels(k, im, n)
        pic.paste(tile, (k % 4 * 512, k // 4 * 512))
        u = uv[f].astype(float)
        u -= np.floor(u.mean(1)[:, None, :])
        u = (np.clip(u, 0.004, 0.996) + [k % 4, k // 4]) / [4, 2]
        u[:, :, 1] = 1 - u[:, :, 1]
        pieces.append((v, f, u, weights))
    # The supplied arms were posed around a different gun. Preserve the
    # original game's elbow, wrists, closed fingers and shoulder weights.
    base = np.isin(np.arange(len(dv)), shells(dv, df)[0])
    arm = (np.abs(dv[:, 2]) > 0.285) & (dv[:, 1] > 2.63) & (dv[:, 1] < 3.29)
    if n in (31, 32):
        arm |= (dv[:, 1] > 1.90) & (dv[:, 1] < 3.37)
    v = dv.copy()
    f = df[(base & arm)[df].any(1)]
    colour = channels(1, next(o[-1] for o in raw if o[0] == 1), n)
    pic.paste(colour, (1536, 512))
    u = np.stack((np.abs(v[:, 2]) * 0.52, (v[:, 1] + v[:, 0] * 0.4) * 0.98), 1)
    u = (0.31 + np.mod(u, 0.38) + [3, 0]) / [4, 2]
    u = u[f]
    u[np.abs(v[f][:, :, 2]).mean(1) > 1.54] = [0.77, 0.02]
    pic.paste((40, 43, 38), (1540, 950, 1630, 1024))
    pieces.append((v, f, u, dw))
    return pieces, pic


def save(key, n, hand, back):
    parts, orig = model(n)
    pic = orig.copy()
    parts = parts.copy()
    for idx, k in enumerate((hand, back)):
        if not k:
            continue
        z = np.load(out / ("gun" + k + ".npz"))
        a = z["v"]
        # Map each weapon's length onto its donor's muzzle vector.
        x, y, h = a.T * 2.10
        if not idx:
            # Roll around the bore, preserving forward direction and winding.
            y, h = -y, -h
            v = np.column_stack(
                (0.39 + 0.395 * x - 0.919 * h, 3.011 + y, 1.77 + 0.919 * x + 0.395 * h)
            )
        else:
            v = np.column_stack(
                (
                    -0.61 - y,
                    (2.97 if k == "89J" else 2.62) - 0.89 * x + 0.456 * h,
                    0.075 - 0.456 * x - 0.89 * h,
                )
            )
        # 32 px swatches survive BC compression and lower mip levels.
        # Similar values share a tile rather than interpolating across tiny islands.
        rgb = np.clip(z["c"], 0, 255).astype(np.uint8)
        q = Image.fromarray(rgb[None, :, :]).quantize(
            colors=48, method=Image.Quantize.MEDIANCUT
        )
        ids = np.asarray(q, dtype=int).ravel()
        palette = np.zeros((64, 3), np.uint8)
        palette[:] = np.median(rgb, axis=0)
        raw = np.array(q.getpalette(), np.uint8).reshape(-1, 3)
        palette[: min(64, len(raw))] = raw[:64]
        tile = palette.reshape(8, 8, 3).repeat(32, 0).repeat(32, 1)
        pic.paste(Image.fromarray(tile), (1024 + idx * 256, 512))
        uv = (np.stack([ids % 8, ids // 8], 1) * 32 + 16 + [1024 + idx * 256, 512]) / [
            2048,
            1024,
        ]
        uv[:, 1] = 1 - uv[:, 1]
        coords = uv[:, None, :] + np.array([[-1, -1], [1, -1], [0, 1]])[None, :, :] / [
            2048,
            1024,
        ]
        parts.append((v, z["f"], coords, bone(v, 21 + 2 * idx)))
    vs, fs, uv, ws = zip(*parts)
    v = np.vstack(vs)
    w = np.vstack(ws)
    u = np.vstack(uv)
    f = np.vstack([t + a for t, a in zip(fs, np.cumsum([0] + [len(t) for t in vs]))])
    # Remove exact UV-split duplicates, preserving genuine material seams.
    _, pos = np.unique(v.round(6), axis=0, return_inverse=True)
    triangles = pos.ravel()[f]
    ids = np.unique(np.sort(triangles, axis=1), axis=0, return_index=True)[1]
    x, y, z = v[f[ids]].transpose((1, 0, 2))
    ids = ids[np.linalg.norm(np.cross(y - x, z - x), axis=1) > 1.0e-9]
    used, indices = np.unique(f[ids], return_inverse=True)
    w = w[used]
    w[w < 0.02] = 0
    np.put_along_axis(w, np.argsort(w, axis=1)[:, :-4], 0, axis=1)
    w /= w.sum(1, keepdims=True)
    assert np.isfinite(w).all()
    np.savez(
        out / (key + ".npz"), v=v[used], f=indices.reshape(-1, 3), uv=u[ids], weights=w
    )
    pic.putpixel((2047, 0), (n, len(hand), sum(map(ord, key)) % 251))
    pic.save(out / (key + ".png"))
    (atlas / (key + "_paint.png")).write_bytes((out / (key + ".png")).read_bytes())
    print(key, len(used), len(ids), flush=True)


if __name__ == "__main__":
    import sys

    for key in sys.argv[1:] or MESHES:
        save(key, *MESHES[key])
