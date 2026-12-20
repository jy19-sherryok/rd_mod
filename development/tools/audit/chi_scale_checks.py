"""Recheck the 0.49 scale changes using source, assembly, saved FBX and deployed LODs.

Run sources once and geometry after Toolkit's batch46_roundtrip. Output is private.
Use --pack with the path of a real ZZ_1.dat after Repack and after deployment.
"""

from pathlib import Path
import argparse
import json

import numpy as np
from chi_scale import DEV, OUTPUT, ROTOR, local_model
from batch46_checks import audit
from batch46_record import facing
from batch46_source import ART
from rotary_scale import MI8, GROUND, PRECALIBRATED, oriented_ids, units

CARS = {"ZSL10", "Z10CMD", "Z09REC", "PLL09", "EWV"}
QUADS = {"FPVR", "FPVFO"}
KEYS = sorted(set(ROTOR) | QUADS | CARS)
SRC = dict(Z19H="Z19E", Z21H="Z19E", ORCAVT="ORCA", FPVFO="FPVR")


def inspect(path):
    with np.load(path) as rec:
        v = rec["v"].astype("f")
    assert np.isfinite(v).all()
    points = np.ascontiguousarray(v.round(5))
    points[points == 0] = 0
    indices = np.unique(points.view("V12"), return_inverse=True)[1].reshape(-1, 3)
    same = len(v) - len(oriented_ids(v))
    pairs = len(v) - len(np.unique(np.sort(indices, axis=1), axis=0)) - same
    return dict(
        faces=len(v), size=np.ptp(v, (0, 1)).tolist(), same=same, reverse=pairs, inverted=facing(path)
    )


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, default=float), encoding="utf8")


def inspect_sources(dest):
    import segment_chi

    spec = json.loads(segment_chi.SPEC.read_bytes())
    src, details = {}, {}
    for i in (1, 2, 3):
        v, f, *_ = segment_chi.read(i, spec[str(i)]["hash"])
        name = f"CN{i:03}"
        np.savez(dest / f"{name}.npz", v=v[f].astype("f"))
        src[name] = dest / f"{name}.npz"
    for k in KEYS:
        if k in CARS or k in PRECALIBRATED - {"Z20F"}:
            continue
        label = SRC.get(k, k)
        src[label] = local_model(k).parent / label / "raw.npz"
    for label, path in src.items():
        v = np.load(path)["v"]
        rec = inspect(path)
        rec["views"] = audit(v.astype("f"), None, label, dest / label, w=368, h=208)["views"]
        details[label] = rec
        print(label, rec["faces"], rec["same"], rec["reverse"], flush=True)
    save(dest / "sources.json", details)


def inspect_geometry(dest, keys):
    import hashlib
    from flight_import import mod
    from strip_pilots import strip_pilots

    report = {}
    for key in keys:
        path = local_model(key)
        out = path / "export.npz"
        saved = path / "saved.npz"
        art = ART / (key + "_paint.png")
        assert art.read_bytes() in (mod / f"assets/meshes/xju9_{key.lower()}_chi.fbx").read_bytes()
        wsd = (mod / f"source/units/XJU9_{key}_CHI.unit.wsd").read_text(encoding="utf8")
        assert not strip_pilots(wsd)[1]
        x, y = inspect(out), inspect(saved)
        assert x["faces"] == y["faces"] and x["same"] == 0, (key, x, y)
        assert np.allclose(x["size"], y["size"], atol=0.001)
        with np.load(saved) as rec:
            tri = rec["v"]
            views = audit(tri, rec["g"], key, path / "saved", w=374, h=210)
        before = json.loads((path / "check.json").read_bytes())
        assert np.allclose(views["size"], before["size"], atol=0.001)
        assert abs(views["volume"] - before["volume"]) < max(0.001, abs(before["volume"]) * 0.001)
        if key == "Z8G":
            assert y["reverse"] >= 13000 and max(y["inverted"]) < 0.001
            # Test a point grid inside the right forward door with back-face culling.
            from armor_depth import raster

            side = tri[:, :, [0, 2, 1]].copy()
            side[:, :, 0] = (side[:, :, 0] - 2.82) * 120
            side[:, :, 1] = (0.92 - side[:, :, 1]) * 120
            side[:, :, 2] *= -1
            ids = raster(side, 80, 116)[2]
            assert (ids >= 0).all()
        if key in CARS:
            assert np.allclose(np.ptp(tri, axis=(0, 1))[:2], [8, 3.01], atol=0.003)
            assert abs(tri[:, :, 2].min()) < 0.002
        report[key] = dict(
            assembled=x, saved=y, views=views["views"], texture=hashlib.sha256(art.read_bytes()).hexdigest()
        )
        print(
            key,
            x["faces"],
            y["same"],
            y["reverse"],
            y["inverted"],
            sum(v[-1] for v in views["views"]),
            flush=True,
        )
    assert len({v["texture"] for v in report.values()}) == len(keys)
    save(dest / "geometry.json", report)


def inspect_pack(dest, path):
    """Decode the mesh streams and skeletons actually referenced by each LOD."""
    from batch46_packed import audit_lods
    from batch46_record import pose as exercise_axes

    regs = {}
    for sub in ("chi47", "china-next"):
        root = DEV / "build" / sub
        keys = [k for k in KEYS if local_model(k).parent == root]
        regs.update(audit_lods(path, keys, dest=dest / f"packed-{sub}.json", cache=root))
    for k in KEYS:
        folder = local_model(k)
        meta = json.loads((folder / "rig.json").read_bytes())
        (matrices,) = regs[k]["rig"]
        factor = units(k, meta["kind"])
        v = np.load(folder / "export.npz")["v"]
        if k in CARS:
            check = [n for n in meta["nodes"] if n.startswith("Roue_")]
            assert len(check) >= 8
        elif k in QUADS:
            check = ["Prop" + str(i) for i in range(1, 5)]
        else:
            check = ["Bloc_Moteur_1", "Bloc_Moteur_2", "Helice_LS_1", "Helice_LS_2"]
        if k in ("Z20TR", "Z8G"):
            check.extend(["Tourelle_01", "Axe_Canon_01", "Fx_Tourelle1_Tir_01"])
        if k == "Z20TR":
            check.extend(["Tourelle_02", "Axe_Canon_02", "Fx_Tourelle2_Tir_01"])
        if k in ("Z20F", "Z20AA", "Z20AT", "Z18F", "Z8LTR"):
            check.extend(n for n in meta["nodes"] if n.startswith(("AA_", "AS_", "Fx_Tourelle")))
        dy, dz = 1.0, 0.0
        if k not in PRECALIBRATED:
            with np.load(folder / "prepared.npz") as src:
                if k in CARS:
                    dy = 3.01 / np.ptp(src["v"][src["parts"] == "Chassis", :, 1])
                else:
                    dz = src["v"][:, :, 2].min() * (GROUND - MI8)
        for name in check:
            pose = np.asarray(matrices[name.lower()])
            expected = np.array(meta["nodes"][name][1]) * [factor, -factor, factor]
            expected[1] *= dy
            expected[2] += dz
            assert np.allclose(pose[:, 3], expected, atol=0.16), (k, name, pose[:, 3], expected)
        assert len(regs[k]["lods"]) == 3
        assert not any("pilot" in n for n in matrices)
        assert np.allclose(regs[k]["lods"][0]["size"], np.ptp(v, axis=(0, 1)), atol=0.012)
        pivots = {name: np.asarray(mat)[:, 3] / [factor, -factor, factor] for name, mat in matrices.items()}
        exercise_axes(k, cache=folder.parent, pivots=pivots)
    print("PASS", len(regs), "models", len(regs) * 3, "LODs, buffers, pilot exclusion and socket coordinates")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    op = parser.add_mutually_exclusive_group(required=True)
    op.add_argument("--sources", action="store_true")
    op.add_argument("--geometry", action="store_true")
    op.add_argument("--pack", type=Path)
    parser.add_argument("--out", type=Path, default=OUTPUT / "geometry")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.pack:
        inspect_pack(args.out, args.pack)
    elif args.sources:
        inspect_sources(args.out)
    else:
        inspect_geometry(args.out, KEYS)
