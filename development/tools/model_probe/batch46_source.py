"""Local source cache for the new CHI models. Never copy archives into the repo."""

import hashlib, re, sys, os
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
from model_sources import CHI

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "development/build" / os.getenv("RD_CHI_BATCH", "china-next")
ART = ROOT / "development/build/modeling/toolkit-workspace/imports/wz8"
SRC = CHI
FILES = dict(
    AFT09="aft09.zip",
    AFT10="aft-10*.zip",
    ZBD03="zbd-03.zip",
    ZBD05="zbd-05.3mf",
    VN20="PLA VN20*.zip",
    ZSL92="zsl-92.zip",
    C625="625e.zip",
    HQ9="china-hq-9*.zip",
    HQ17="chinese-hq-17*.zip",
    PGZ09="pgz-09.zip",
    S300C="s-300-5*.zip",
    S400C="s-400-*.zip",
    HQ12="红旗 12.zip",
    CJ1K="长剑1000.3mf",
    CJ100="CN032*/*01.obj",
    CH901="寻飞弹.zip",
    ZFPV100="Type-100 specified fpv.max",
    Z19="Z-19.3mf",
    Z19E="z-19e.zip",
    KJ600="kj-600.3mf",
    AG600="鲲龙AG600*.3mf",
    D055="type-055*.zip",
    D052C="052C.skp",
    D052D="052D*.skp",
    F054B="054B*.3mf",
    C056A="056A.3mf",
    AGI815A="815A*793*.3mf",
    ORCA="虎鲸号.3mf",
)


def source(k):
    (p,) = SRC.glob(FILES[k])
    return p


def unpack(k):
    p = source(k)
    dest = OUT / k
    dest.mkdir(exist_ok=True, parents=True)
    (dest / "origin.txt").write_text(
        str(p) + " " + hashlib.sha256(p.read_bytes()).hexdigest(), encoding="utf-8"
    )
    if p.suffix == ".3mf":
        return print_mesh(k, p)
    if p.suffix != ".zip":
        return
    z = ZipFile(p)
    while True:
        n = next((n for n in z.namelist() if n.lower().endswith(".zip")), None)
        if not n:
            break
        z = ZipFile(BytesIO(z.read(n)))
    for n in z.namelist():
        path = Path(n)
        if path.suffix.lower() in (
            ".obj",
            ".mtl",
            ".png",
            ".glb",
            ".jpg",
            ".jpeg",
            ".tga",
            ".stl",
            ".blend",
            ".max",
            ".dds",
            ".fbx",
        ):
            out = dest / (k + ".max" if path.suffix.lower() == ".max" else path.name)
            assert out.resolve().parent == dest.resolve()
            out.write_bytes(z.read(n))
            if path.suffix == ".mtl":
                data = out.read_bytes()
                data = re.sub(rb"(?m)^(map_Kd\s+).+[/\\]", rb"\1", data)
                out.write_bytes(data)
    print(
        k,
        [p.name for p in dest.iterdir() if p.suffix in (".obj", ".blend", ".max", ".glb", ".stl")],
        flush=True,
    )


def print_mesh(k, p):
    import numpy as np

    # Parse object-local coordinates, retaining separate print plates for manual assembly.
    z = ZipFile(p)
    header = z.read("3D/3dmodel.model")
    verts = []
    groups = []
    colors = []
    names = []
    objects = {}
    for file in z.namelist():
        if not file.endswith(".model"):
            continue
        for row in z.read(file).split(b"<object ")[1:]:
            chunk = row.split(b"</object>")[0]
            i = int(re.search(rb'\bid="(\d+)"', chunk)[1])
            if b"<vertex " not in chunk:
                continue
            vs = np.fromstring(
                b" ".join(
                    re.sub(rb'" [yz]="', b" ", s) for s in re.findall(rb'<vertex x="([^>]+?)"[/ ]*>', chunk)
                ),
                sep=" ",
                dtype="f",
            ).reshape(-1, 3)
            fs = np.fromstring(
                b" ".join(
                    re.sub(rb'" v[23]="', b" ", s)
                    for s in re.findall(rb'<triangle v1="(.*?v3="[0-9]+)"', chunk)
                ),
                sep=" ",
                dtype="i",
            ).reshape(-1, 3)
            assert len(fs) == chunk.count(b"<triangle ") and len(vs) == chunk.count(b"<vertex ")
            pal = re.findall(rb'<triangle [^>]*?v3="\d+"([^>]*)>', chunk)
            colors_i = np.array(
                [
                    int(a.split(b'paint_color="')[1].split(b'"')[0][:4], 16) if b"paint_color=" in a else 0
                    for a in pal
                ],
                dtype="i",
            )
            objects[i] = (vs[fs], colors_i)

    def matrix(v):
        if not v:
            return np.eye(4)
        mat = np.eye(4)
        mat[:, :3] = np.fromstring(v, sep=" ").reshape(4, 3)
        return mat

    if len(objects) > 1 and b"<component " in header:
        for row in header.split(b"<object ")[1:]:
            chunk = row.split(b"</object>")[0]
            parent = int(re.search(rb'\bid="(\d+)"', chunk)[1])
            for c in re.findall(rb"<component ([^>]*)>", chunk):
                i = int(re.search(rb'objectid="(\d+)"', c)[1])
                tr = re.search(rb'transform="([^"]+)"', c)
                M = matrix(tr[1] if tr else b"")
                v, m = objects[i]
                verts.append((v @ M[:3, :3] + M[3, :3]).astype("f"))
                colors.append(m)
                groups.append(np.full(len(v), len(names), "i"))
                names.append(f"{parent}_{i}")
    else:
        for i, (v, m) in objects.items():
            verts.append(v)
            colors.append(m)
            groups.append(np.full(len(v), len(names), "i"))
            names.append(str(i))
    v = np.vstack(verts)
    np.savez(OUT / k / "raw.npz", v=v, g=np.hstack(groups), m=np.hstack(colors), names=names)
    print(k, len(v), len(names), np.ptp(v, axis=(0, 1)), flush=True)


if __name__ == "__main__":
    import traceback

    for k in sys.argv[1:] or sorted(FILES, key=lambda k: FILES[k].endswith("3mf")):
        try:
            unpack(k)
        except Exception:
            traceback.print_exc()
