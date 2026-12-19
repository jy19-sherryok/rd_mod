"""CN008 long-wheelbase truck. Keep the original roof hatch on the logistics vehicle."""

from squad_body import shells, out, atlas
from squad_views import sheet
from pathlib import Path
from PIL import Image
import numpy as np, json

M = (21.603 / (387 * 0.0254) + 8.023 / (144 * 0.0254)) / 2
scale = M * 5.80 / 5525.33


def world(v):
    return (np.asarray(v) - [-800, 1850, -499.864])[..., [1, 0, 2]] * [
        -scale,
        scale,
        scale,
    ]


def prepare():
    data = np.load(out / "CN008.npz")
    v = data["v"]
    f = data["f"]
    m = data["part"]
    group = np.full(len(v), "Chassis", dtype="U16")
    piv = {}
    for ix in shells(v, f):
        lo = v[ix].min(0)
        hi = v[ix].max(0)
        cen = (lo + hi) / 2
        if lo[2] > 1430 and abs(cen[0] + 800) < 390 and 890 < cen[1] < 2340:
            group[ix] = "Canon_01" if lo[2] > 1650 else "Tourelle_01"
        elif lo[2] > 1380 and abs(cen[0] + 800) < 120 and hi[2] > 1600:
            group[ix] = "Tourelle_01"
        elif lo[2] < -400 and len(ix) > 2000:
            name = (
                "Roue_"
                + ("G" if cen[0] > -800 else "D")
                + ("1" if cen[1] < 1850 else "2")
            )
            group[ix] = name
            piv[name] = world(cen).tolist()
    assert len(piv) == 4
    piv["Tourelle_01"] = world([-800, 1829, 1450]).tolist()
    piv["Canon_01"] = world([-800, 1720, 1778]).tolist()
    piv["Fx_Tourelle1_Tir_01"] = world([-800, 892, 1780]).tolist()
    part = group[f[:, 0]]
    coords = world(v)
    t = coords[f]
    a, b, c = t.transpose(1, 0, 2)
    norm = np.cross(b - a, c - a)
    keep = np.linalg.norm(norm, axis=1) > 1.0e-8
    center = v[f].mean(1)
    _, ids = np.unique(np.round(v, 3), axis=0, return_inverse=True)
    _, ind = np.unique(np.sort(ids.ravel()[f], axis=1), axis=0, return_index=True)
    keep &= np.isin(np.arange(len(f)), ind)
    # Two flat source colours. Box project worn painted steel, glass and tyres.
    material = np.where(m == 2, 1, 0)
    material[m == 4] = 2
    material[np.char.startswith(part, "Roue_")] = 3
    material[
        (center[:, 1] < -545)
        & (center[:, 2] > 510)
        & (center[:, 2] < 670)
        & (abs(center[:, 0] + 800) > 620)
    ] = 4
    material[part == "Canon_01"] = 5
    material[
        (center[:, 1] > 4570)
        & (center[:, 2] > 260)
        & (center[:, 2] < 520)
        & (abs(center[:, 0] + 800) > 980)
        & (np.ptp(t, axis=1).max(1) < 0.32)
    ] = 6
    part[(part == "Chassis") & (center[:, 1] < 0)] = "Bumper"
    part[(part == "Bumper") & (center[:, 0] < -800)] = "LeftLight"
    part[(part == "Chassis") & (center[:, 1] > 2400)] = "Back"
    part[(part == "Chassis") & (center[:, 0] < -800)] = "LeftCab"
    plane = np.argmax(abs(norm), axis=1)
    uv = np.empty((len(f), 3, 2))
    for side in range(3):
        ix = plane == side
        ax = [(0, 2), (1, 2), (0, 1)][side]
        uv[ix] = (t[ix][:, :, ax] - coords.min(0)[list(ax)]) / np.ptp(coords, axis=0)[
            list(ax)
        ]
    uv = (
        np.clip(uv, 0, 1) * 0.974
        + 0.013
        + np.stack([material % 4, material // 4], axis=1)[:, None, :]
    ) / [4, 2]
    for i, key in enumerate(("MSAPC", "MSLOG")):
        rng = np.random.default_rng(880 + i)
        tex = Image.new("RGB", (2048, 1024))
        for n, base in enumerate(
            [
                (73 - i * 12, 85 - i * 10, 56 - i * 5),
                (45, 49, 43),
                (52, 72, 82),
                (32, 33, 32),
                (176, 158, 105),
                (54, 56, 49),
                (121, 54, 39),
                (55, 60, 42),
            ]
        ):
            y, x = np.indices((512, 512))
            arr = rng.normal(0, 3.4, (512, 512))
            if not n:
                cells = rng.integers(0, 100, (16, 20))
                arr += np.select(
                    [cells[y // 32, x // 26] < 13, cells[y // 32, x // 26] > 82],
                    [-12.0, 10.0],
                    default=0.0,
                )
                arr += 12 * (y / 512) ** 6
            if n == 2:
                arr += 18 * (1 - y / 512) + np.sin((x + y) * 0.07) * 4
            tex.paste(
                Image.fromarray(
                    np.clip(np.array(base) + arr[:, :, None], 4, 245).astype("uint8")
                ),
                (n % 4 * 512, 512 - n // 4 * 512),
            )
        tex.save(out / (key + ".png"))
        tex.save(atlas / (key + "_paint.png"))
        good = keep.copy()
        if i:
            good &= ~np.isin(part, ["Canon_01", "Tourelle_01"])
        names = sorted(set(part[good]))
        result = {}
        for name in names:
            ix = np.where(good & (part == name))[0]
            points, ff = np.unique(
                coords[f[ix]].reshape(-1, 3).round(6), axis=0, return_inverse=True
            )
            result[name + "_v"] = points
            result[name + "_f"] = ff.reshape(-1, 3)
            result[name + "_uv"] = uv[ix]
        path = Path("development/build/modeling/chi-parts") / (
            "road13M.npz" if i else "road8.npz"
        )
        np.savez(path, meta=json.dumps(dict(names=names, pivots=piv)), **result)
        vv, ff = np.unique(f[good], return_inverse=True)
        np.savez(out / (key + ".npz"), v=coords[vv], f=ff.reshape(-1, 3), uv=uv[good])
    sheet(["MSAPC", "MSLOG"], "", "trucks.jpg", 430, 240, 2)


if __name__ == "__main__":
    prepare()
