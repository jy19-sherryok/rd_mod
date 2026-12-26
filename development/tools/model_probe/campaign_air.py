"""Prepare the supplied 3MF and FBX airframes, in metres. Raw data stays under build."""
from pathlib import Path
import io
import os
import json
import sys
import zipfile
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageEnhance

os.environ["RD_CHI_BATCH"] = "landing26"
from landing_prepare import ART, R, unique, normals, inspect
from landing_views import show
import trimesh

SRC = Path(__file__).resolve().parents[3] / "model resources/US"
KEYS = ["B21", "LGB21", "F47", "LGF47", "MHX"]


def save(key, v, t, image, parts=None, nodes=None):
    path = R / key
    path.mkdir(exist_ok=True)
    idx = unique(v)
    idx = idx[np.linalg.norm(normals(v[idx]), axis=1) > 1e-6]
    if parts is None:
        parts = np.full(len(v), "Chassis", dtype="U32")
    if nodes is None:
        nodes = {"Chassis": [None, [0, 0, 0]]}
    if key in ("B21", "F47"):
        parts[v[:, :, 0].mean(1) > 3] = "Forebody"
        nodes["Forebody"] = ["Chassis", [0, 0, 0]]
    np.savez(path / "prepared.npz", v=v[idx].astype("f"), t=t[idx].astype("f"), parts=parts[idx])
    (path / "rig.json").write_text(json.dumps(dict(kind="heli" if key == "MHX" else "air", nodes=nodes)))
    image.save(ART / (key + "_paint.png"))
    inspect(key, "prepared")
    print(key, len(v), len(idx), np.ptp(v[idx], (0, 1)), flush=True)


def fuselage(key):
    bomber = key == "B21"
    with zipfile.ZipFile(SRC / ("b-21-raider_detailed.3mf" if bomber else "f472.3mf")) as archive:
        model = ET.fromstring(archive.read("3D/3dmodel.model"))
    assert model.get("unit") == "millimeter"
    xyz = [[float(p.get(a)) for a in "xyz"] for p in model.findall(".//{*}vertex")]
    faces = [[int(p.get(a)) for a in ("v1", "v2", "v3")] for p in model.findall(".//{*}triangle")]
    raw = trimesh.Trimesh(xyz, faces)
    (R / key).mkdir(exist_ok=True)
    np.savez(R / key / "source.npz", v=raw.triangles)
    show(raw.triangles, key + "-source", 215)
    # Omit the plinth, lettering and detached slicer fragments.
    main = max(raw.split(only_watertight=False), key=lambda m: len(m.faces))
    main.fix_normals()
    main.fill_holes()
    assert main.volume > 0 and main.is_winding_consistent
    v = main.triangles.copy()
    if bomber:
        v = v[:, :, [1, 0, 2]] * [-1, 1, 1]
        v *= 40 / np.ptp(v[:, :, 1])
        # Reprofile the flat, thick print bed side into thin outer panels.
        y = abs(v[:, :, 1])
        factor = 1 - .83 * np.clip((y - 2) / 6, 0, 1)
        v[:, :, 2] = (v[:, :, 2] + .95) * factor + .15
    else:
        v = v[:, :, [2, 0, 1]]
        v *= 25 / np.ptp(v[:, :, 1])
    return v


def paint(key, v):
    # Upper and lower plan projections on separate halves. Both prints lack UVs.
    bomber = key == "B21"
    size = 1536
    uu, vv = np.meshgrid((np.arange(size)+.5)/size, (np.arange(size)+.5)/size)
    length, width = np.ptp(v, (0, 1))[:2]
    x = (.5 - vv) * length * 1.04
    y = np.abs(uu * 2 % 1 - .5) * width * 1.04
    base = np.array([162, 165, 165] if bomber else [96, 105, 112])
    shade = np.random.default_rng(21 if bomber else 47).normal(0, 1.9, x.shape)
    shade -= 7 * (uu > .5)
    shade -= 6 * (np.abs((x + y * .72) % 2.7 - 1.35) < .023)
    shade -= 6 * (np.abs((x - y * .63) % 3.1 - 1.55) < .018)
    shade -= 5 * (np.abs(y % 1.53 - .8) < .015)
    color = base + shade[:, :, None]
    glazing = ((x - (5.5 if bomber else 3.4)) / (1.0 if bomber else 1.65)) ** 2 + (y / (.95 if bomber else .6)) ** 2
    color[(uu < .5) & (glazing < 1) & (y > (.07 if bomber else 0))] = [43, 57, 66]
    if bomber:
        color[(uu < .5) & (abs(x + .6*y - 4.2) < .38) & (abs(y - 2.55) < .69)] = [59, 64, 70]
    else:
        color[(x < -6.25) & (abs(y - 1.55) < .95)] *= .54
    t = np.stack([.25 + v[:, :, 1] / (2.08 * width), .5 + v[:, :, 0] / (1.04 * length)], axis=2)
    t[normals(v)[:, 2] < 0, :, 0] += .5
    save(key, v, t, Image.fromarray(np.uint8(np.clip(color, 0, 255))))


def gear(key):
    donor = "LGBUB2" if key == "B21" else "LGBUF22"
    a = np.load(R.parent / "ustw" / donor / "prepared.npz")
    v = a["v"].copy()
    if key == "B21":
        v[:, :, :2] *= .68
        v[:, :, 2] -= .25
    else:
        v[:, :, 0] *= .88
        v[:, :, 1] *= .7
        # Reach the shallower chin of the tailless model without lifting the tires.
        v[:, :, 2] += np.where(v[:, :, 0] > 2, np.maximum(0, v[:, :, 2] + 1.92) * .96, 0)
    image = Image.open(ART / (donor + "_paint.png")).convert("RGB")
    save("LG"+key, v, a["t"], ImageEnhance.Brightness(image).enhance(.92 if key == "B21" else .83))
    show(np.concatenate((np.load(R / key / "prepared.npz")["v"], v)), key+"-parked", 250)


def extract_hawk():
    import ufbx
    with zipfile.ZipFile(SRC / "mh-x-silent-hawk.zip") as package:
        with zipfile.ZipFile(io.BytesIO(package.read("source/Silenthawk.zip"))) as inner:
            (R / "Silenthawk.fbx").write_bytes(inner.read("Silenthawk.fbx"))
        for name in package.namelist():
            if name.endswith(".png"):
                (R / Path(name).name).write_bytes(package.read(name))
    s = ufbx.load_file(str(R / "Silenthawk.fbx"))
    meshes, hold = list(s.meshes), list(s.materials)
    assert len(meshes) == 40
    vs, ts, parts, ids = [], [], [], []
    for i, m in enumerate(meshes):
        v = np.array(list(m.vertices))[np.array(list(m.vertex_indices))].reshape(-1, 3, 3)
        uv, materials = m.vertex_uv, list(m.materials)
        hold.extend([uv, materials])
        ts.append(np.array(list(uv.values))[np.array(list(uv.indices))].reshape(-1, 3, 2))
        assert len(materials) == 1
        ids.extend([materials[0].typed_id] * len(v))
        vs.append(v)
        parts.extend([i] * len(v))
    np.savez(R / "mhxsrc.npz", v=np.vstack(vs), t=np.vstack(ts), parts=parts, c=ids)


def helicopter():
    a = np.load(R / "mhxsrc.npz")
    show(a["v"], "MHX-source", 200)
    mask = a["c"] != 1  # omit the duplicate motion blur fans
    v, t, c, p = (a[k][mask] for k in ("v", "t", "c", "parts"))
    v = (v + [0, 0, 155]) / 100
    # Atlas the repeating UVs with whole-chart tile offsets.
    image = Image.new("RGB", (4096, 4096), (47, 51, 54))
    for index, label, y in [(4, "silenthawk", 0), (3, "silenthawk_interior", 1), (2, "silenthawk_alpha", 2)]:
        src = np.asarray(Image.open(R / ("vehicle_" + label + "_col.png")).convert("RGB"))
        tile = Image.fromarray(np.clip(src.astype(float) * 1.18 + [29, 32, 35], 0, 255).astype("uint8"))
        side = [768, 384, 192][y]
        base = [0, 2304, 3456][y]
        q = t[c == index]
        q -= np.floor(q.mean(1))[:, None, :]
        q[:, :, 0] += 1
        q[:, :, 1] = 1 - q[:, :, 1]
        q[:, :, 1] += 1
        for j in range(3):
            for row in range(3):
                image.paste(tile, (j * side, base + row * side))
        t[c == index] = (q * side + [0, base]) / 4096
    t[c == 0] = [.93, .5]
    t[:, :, 1] = 1 - t[:, :, 1]
    parts = np.full(len(v), "Chassis", dtype="U32")
    nodes = {"Chassis": [None, [0, 0, 0]]}
    for n, hub, blade, pivot in [(1, 1, 22, [0, 0, 1.55]), (2, 5, 23, [-10.12, -.22, 2.37])]:
        engine, rotor = "Bloc_Moteur_"+str(n), "Helice_LS_"+str(n)
        parts[p == hub], parts[p == blade] = engine, rotor
        nodes[engine] = ["Chassis", pivot]
        nodes[rotor] = [engine, pivot]
    save("MHX", v, t, image, parts, nodes)


def review(path):
    from batch46_checks import audit
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
    from batch46_packed import audit_lods
    from rotary_scale import units, floor_offset
    import hashlib

    hashes = set()
    for k in KEYS:
        folder = R / k
        hashes.add(hashlib.sha256((ART / (k+"_paint.png")).read_bytes()).digest())
        if k.startswith("LG"):
            donor = "LGBUB2" if k == "LGB21" else "LGBUF22"
            source = R.parent / "ustw" / donor / "prepared.npz"
        else:
            source = R / "mhxsrc.npz" if k == "MHX" else folder / "source.npz"
        for stage in ("source", "prepared", "export", "saved"):
            a = np.load(source if stage == "source" else folder / (stage+".npz"))
            v = a["v"]
            result = audit(v, None, k, folder/stage, w=288, h=164)
            print(k, stage, result["size"], len(v), result["degenerate"],
                  len(v)-len(unique(v)), sum(x[4] for x in result["views"]))
            if stage != "source":
                assert not result["degenerate"] and result["volume"] > 0 and len(v) == len(unique(v))
            if stage == "export":
                check = result
            if stage == "saved":
                assert not any("pilot" in n.lower() for n in a["names"])
                assert np.allclose(check["size"], result["size"], atol=.005)
                assert check["faces"] == len(v)
                assert abs(check["volume"] - result["volume"]) < .001 * result["volume"]
                inspect(k, stage)
    assert len(hashes) == len(KEYS)
    lods = audit_lods(path, KEYS, dest=R / "campaign-air-lods.json")
    rig = lods["MHX"]["rig"][0]
    v = np.load(R / "MHX/prepared.npz")["v"]
    for n, (_, xyz) in json.loads((R / "MHX/rig.json").read_bytes())["nodes"].items():
        if n == "Chassis":
            continue
        pos = np.array(xyz) * [1, -1, 1] * units("MHX", "heli")
        pos[2] += floor_offset("MHX", "heli", v) * 100
        assert np.allclose(np.asarray(rig[n.lower()])[:, 3], pos, atol=.2), (n, pos)


if __name__ == "__main__" and sys.argv[1] == "review":
    review(Path(sys.argv[2]).resolve())
elif __name__ == "__main__":
    for arg in sys.argv[1:]:
        if arg == "extract":
            extract_hawk()
        elif arg == "MHX":
            helicopter()
        else:
            paint(arg, fuselage(arg))
            gear(arg)
