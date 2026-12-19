"""Retarget static uniform sections to the Lu Zhandui animation bind pose."""

from weapon_targets.riflemen import MESHES
from scipy.spatial import cKDTree
from pathlib import Path
import numpy as np, json, struct, io
from PIL import Image
from scipy.sparse import coo_matrix, csgraph

dr = Path("model resources/CHI/soldier")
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
    if n == 6 and k != 0:
        pix = mid * np.array([0.083, 0.092, 0.098]) + 9
    elif n == 15 and k != 0:
        pix = mid * np.array([0.36, 0.39, 0.417]) + 10
    else:
        pix = pix * 0.77 + mid * 0.11 + 6
    return Image.fromarray(np.clip(pix, 0, 242).astype("uint8"))


@lru_cache(None)
def model(n):
    raw = list(parts(n))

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
        if k == 5 and (len(src) < 300 or n == 6):
            continue
        if k == 4 and n == 6:
            continue
        if k == (3 if n >= 31 else 2):
            continue
        if n == 6 and k == 1:
            continue
        if k == 1 and n >= 31:
            # Sleeves are fused to the undershirt in this pair. The second
            # closed shell is the vest. Use the native shoulder skin below it.
            f = f[~np.isin(f[:, 0], shells(src, f)[0])]
        if k == pants and n == 6:
            f = f[np.isin(f[:, 0], shells(src, f)[0])]
        v = place(src)
        if k == pants:
            # Centre each ankle under the native leg while preserving the
            # original boot, trouser width and knee pads.
            for sign in [-1, 1]:
                mask = v[:, 2] * sign > 0
                bottom = v[(v[:, 1] < 0.40) & mask]
                if len(bottom):
                    mid = (bottom.min(0) + bottom.max(0)) / 2
                    a = np.clip((1.62 - v[mask, 1]) / 1.28, 0, 1) * np.clip(
                        np.abs(v[mask, 2]) / 0.15, 0, 1
                    )
                    v[mask, 2] += a * (sign * 0.335 - mid[2])
                    v[mask, 0] -= a * mid[0]
            if n == 6:
                # The thigh pockets and belt are part of the trouser shell.
                # Smooth the welded positions, then taper into the wetsuit.
                idx, rev = np.unique(v.round(5), axis=0, return_inverse=True)
                rev = rev.ravel()
                tri = rev[f]
                graph = coo_matrix(
                    (np.ones(tri.size), (tri.ravel(), tri[:, [1, 2, 0]].ravel())),
                    shape=(len(idx),) * 2,
                ).tocsr()
                graph = graph + graph.T
                degree = np.maximum(1, graph.sum(1).A)
                smooth = idx.copy()
                for _ in range(10):
                    smooth = 0.35 * smooth + 0.65 * (graph @ smooth) / degree
                strength = np.clip((idx[:, 1] - 0.27) * 6, 0, 1)[:, None]
                v = (idx + (smooth - idx) * strength)[rev]
                x, h, z = v.T
                r = np.hypot(x / 0.225, z / 0.304)
                taper = np.clip((h - 1.57) / 0.37, 0, 1)
                v[:, [0, 2]] *= ((1 - taper) + taper / np.maximum(1, r))[:, None]
            weights = skin(v, [2, 32, 33, 34, 35, 36, 37, 38, 39])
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
    if n in (6, 31, 32):
        arm |= (dv[:, 1] > 1.90) & (dv[:, 1] < 3.37)
    v = dv.copy()
    f = df[(base & arm)[df].any(1)]
    if n == 6:
        # Smooth wetsuit torso with no webbing, packs, holsters or pouches.
        arm = (np.abs(dv[:, 2]) > 0.395) & (dv[:, 1] > 2.76) & (dv[:, 1] < 3.26)
        f = df[(base & arm)[df].any(1)]
        body = []
        idx = []
        for a, (height, width, thick) in enumerate(
            [
                (1.82, 0.315, 0.24),
                (2.14, 0.31, 0.22),
                (2.52, 0.30, 0.205),
                (2.90, 0.55, 0.246),
                (3.08, 0.57, 0.257),
                (3.16, 0.51, 0.226),
                (3.24, 0.21, 0.18),
                (3.4, 0.13, 0.12),
            ]
        ):
            for j in range(20):
                theta = j * np.pi / 10
                body.append([thick * np.cos(theta), height, width * np.sin(theta)])
                if a:
                    i = (a - 1) * 20 + j
                    p = (a - 1) * 20 + (j + 1) % 20
                    idx.extend([[i, i + 20, p], [p, i + 20, p + 20]])
        for sign in (-1, 1):
            pivot = len(body)
            for j in range(9):
                a = (j + 0.1) * np.pi / 8.2
                for k in range(16):
                    t = k * np.pi / 8
                    body.append(
                        [
                            -0.03 + 0.215 * np.sin(a) * np.cos(t),
                            3.018 + 0.217 * np.sin(a) * np.sin(t),
                            sign * 0.448 + 0.25 * np.cos(a),
                        ]
                    )
                    if j:
                        i = pivot + (j - 1) * 16 + k
                        p = pivot + (j - 1) * 16 + (k + 1) % 16
                        idx.extend([[i, i + 16, p], [p, i + 16, p + 16]])
        b = np.array(body)
        tri = np.array(idx)
        pieces.append(
            (b, tri, np.tile([0.765, 0.16], (len(tri), 3, 1)), skin(b, [2, 3, 4, 5]))
        )
    colour = channels(1, next(o[-1] for o in raw if o[0] == 1), n)
    pic.paste(colour, (1536, 512))
    u = np.stack((np.abs(v[:, 2]) * 0.52, (v[:, 1] + v[:, 0] * 0.4) * 0.98), 1)
    u = (0.31 + np.mod(u, 0.38) + [3, 0]) / [4, 2]
    u = u[f]
    u[np.abs(v[f][:, :, 2]).mean(1) > 1.54] = [0.77, 0.02]
    pic.paste((17, 18, 18) if n == 6 else (40, 43, 38), (1540, 950, 1630, 1024))
    if n == 6:
        pic.paste((20, 22, 23), (1540, 817, 1580, 900))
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
            v = np.column_stack(
                (0.39 + 0.395 * x - 0.919 * h, 3.011 + y, 1.77 + 0.919 * x + 0.395 * h)
            )
        else:
            v = np.column_stack(
                (
                    -(0.35 if n == 6 else 0.61) - y,
                    (2.97 if k == "89J" else 2.62) - 0.89 * x + 0.456 * h,
                    0.075 - 0.456 * x - 0.89 * h,
                )
            )
        color = z["c"]
        tile = np.zeros((256, 256, 3), np.uint8)
        assert len(color) <= 4096
        tile[:] = [33, 36, 35]
        ids = np.arange(len(color))
        tile[:] = (
            np.pad(color, ((0, 4096 - len(color)), (0, 0)))
            .reshape(64, 64, 3)
            .repeat(4, 0)
            .repeat(4, 1)
        )
        pic.paste(Image.fromarray(tile), (1024 + idx * 256, 512))
        uv = (np.stack([ids % 64, ids // 64], 1) * 4 + 2 + [1024 + idx * 256, 512]) / [
            2048,
            1024,
        ]
        uv[:, 1] = 1 - uv[:, 1]
        coords = (
            uv[:, None, :] + np.array([[0, 0], [0.0003, 0], [0, 0.0006]])[None, :, :]
        )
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
