"""Extract unmodified geometry, per-face part names and UV channels into a local working cache."""

from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
import re
import numpy as np
from model_sources import CHI

ROOT = Path(__file__).resolve().parents[3]
root = CHI
out = ROOT / "development/build/modeling/flight"
out.mkdir(parents=True, exist_ok=True)
art = out.parent / "toolkit-workspace/imports/wz8"
files = {
    "F11": "j-11b-*.zip",
    "F15": "j-15t-*.zip",
    "F16": "j-16-*.zip",
    "FWL": "wz-7*.zip",
    "F10": "chengdu-j10*.zip",
    "F20": "chengdu-j-20.zip",
    "F20A": "j-20A.stl",
    "F36": "j36-*.zip",
    "F50": "歼50*.3mf",
    "F35": "J-35A*.3mf",
    "FH6": "chinese-h-6k.zip",
    "FKJ": "kj-2000-awacs.zip",
}


def src(p):
    z = ZipFile(p)
    while True:
        n = next((n for n in z.namelist() if n.lower().endswith(".zip")), None)
        if n is None:
            break
        z = ZipFile(BytesIO(z.read(n)))
    return z


def pack(k, v, t=None, m=None, g=None, names=(), mats=()):
    print(k, len(v), v.min((0, 1)), v.max((0, 1)), flush=True)
    np.savez(
        out / (k + "-raw.npz"),
        v=v.astype("f"),
        t=t if t is not None else np.zeros((len(v), 3, 2), "f"),
        m=m if m is not None else np.zeros(len(v), int),
        g=g if g is not None else np.zeros(len(v), int),
        names=names,
        mats=mats,
    )


def wave(k, z):
    b = z.read(next(n for n in z.namelist() if n.endswith(".obj")))
    v = np.fromstring(
        b" ".join(re.findall(rb"^v (.*)", b, re.M)), sep=" ", dtype="f"
    ).reshape(-1, 3)
    if k == "F36":
        f = (
            np.fromstring(
                re.sub(rb"/\d+/\d+", b"", b" ".join(re.findall(rb"^f (.*)", b, re.M))),
                sep=" ",
                dtype=np.int32,
            ).reshape(-1, 3)
            - 1
        )
        pack(k, v[f])
        return
    uv = np.fromstring(
        b" ".join(re.findall(rb"^vt (.*)", b, re.M)), sep=" ", dtype="f"
    ).reshape(-1, 2)
    mtl = z.read(next(n for n in z.namelist() if n.endswith(".mtl"))).decode()
    maps = {
        s.split()[0]: s.split("map_Kd ")[1].splitlines()[0]
        if "map_Kd " in s
        else "glass"
        for s in mtl.split("newmtl ")[1:]
    }
    names = []
    mats = []
    groups = []
    ms = []
    faces = []
    for i, o in enumerate(b.split(b"\no ")[1:]):
        n = o.split(b"\n")[0].decode().replace("vehicle#", "").rsplit("_", 1)[0]
        names.append(n)
        for a in o.split(b"usemtl ")[1:]:
            mat = Path(maps[a.split(b"\n")[0].decode()]).name
            if mat not in mats:
                if mat != "glass":
                    p = next(
                        p for p in z.namelist() if Path(p).name.lower() == mat.lower()
                    )
                    (out / (k + "_" + mat)).write_bytes(z.read(p))
                mats.append(mat)
            f = (
                np.fromstring(
                    b" ".join(re.findall(rb"^f (.*)", a, re.M)).replace(b"/", b" "),
                    sep=" ",
                    dtype=np.int32,
                ).reshape(-1, 3, 2)
                - 1
            )
            groups.extend([i] * len(f))
            ms.extend([mats.index(mat)] * len(f))
            faces.append(f)
    f = np.vstack(faces)
    pack(k, v[f[:, :, 0]], uv[f[:, :, 1]], ms, groups, names, mats)


def stl(p):
    # Reduce the nine-million-facet print mesh by clustering in source space.
    f = np.memmap(p, mode="r", offset=84, dtype="3f,(3,3)f,u2")["f1"]
    rows = []
    for a in range(0, len(f), 250000):
        q = np.rint(f[a : a + 250000] / 0.42).astype(np.int32)
        keep = np.all(np.any(q != np.roll(q, 1, 1), axis=2), axis=1)
        rows.append(f[a : a + 250000][keep].copy())
    vertices = np.vstack(rows).reshape(-1, 3)
    grid = np.rint(vertices / 0.42).astype(np.int32)
    _, ix = np.unique(grid, axis=0, return_inverse=True)
    ix = ix.ravel()
    count = np.bincount(ix)
    centers = np.stack([np.bincount(ix, weights=x) / count for x in vertices.T], 1)
    v = centers[ix].reshape(-1, 3, 3)
    pack("F20A", v)


def extract(k):
    (path,) = root.glob(files[k])
    if k == "F20A":
        return stl(path)
    z = src(path)
    if k in ("F35", "F50"):
        n = 1 if k == "F35" else 7
        b = z.read(f"3D/Objects/object_{n}.model")
        v = np.array(re.findall(rb'<vertex x="(.*?)" y="(.*?)" z="(.*?)"', b), float)
        f = np.array(re.findall(rb'<triangle v1="(.*?)" v2="(.*?)" v3="(.*?)"', b), int)
        pack(k, v[f])
    elif k in ("F10", "F20", "FH6", "FKJ"):
        for n in z.namelist():
            if n.endswith((".fbx", ".glb", ".blend", ".png", ".jpg", ".jpeg")):
                (out / Path(n).name).write_bytes(z.read(n))
    else:
        wave(k, z)


if __name__ == "__main__":
    import sys

    for k in sys.argv[1:] or files:
        extract(k)
