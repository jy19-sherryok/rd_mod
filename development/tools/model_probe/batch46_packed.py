"""Audit imported FBX and compare bounds, winding indices, buffers and pivots for every level."""

import hashlib, struct, zlib
import sys
import json
import numpy as np
from pathlib import Path
from batch46_source import OUT
from batch46_checks import audit
from batch46_import import KEYS
from weapon_targets.apron import directory
from weapon_targets.c625 import DIST, Edat
from weapon_targets.wz8 import check_airframe_buffer


def readback(k):
    base = OUT / k
    a = np.load(base / "saved.npz")
    q = a["v"]
    record = audit(q, a["g"], k, base / "saved", w=374, h=210)
    f = json.loads((base / "check.json").read_bytes())
    assert np.allclose(record["size"], f["size"], atol=0.005)
    assert abs(record["volume"] - f["volume"]) < max(0.001, abs(f["volume"]) * 0.001)
    print(k, len(q), sum(r[4] for r in record["views"]), flush=True)


def audit_lods(path, keys=None):
    data = Edat(path)
    spk = data.get(r"pc\mesh\pack\gfxdescriptor\mesh_all.spk")
    sk = data.get(r"pc\mesh\pack\gfxdescriptor\skeleton_all.spk")

    def index(blob):
        start, size, count = struct.unpack_from("<III", blob, 52)
        return {p: i for p, i in directory(blob, start, start + size) if "xju9_" in p}

    entries = index(spk)
    links = index(sk)

    def row(table, i, fmt):
        start, size, count = struct.unpack_from("<III", spk, table)
        assert i < count and size == struct.calcsize(fmt) * count
        return struct.unpack_from(fmt, spk, start + i * struct.calcsize(fmt))

    # The deployed apron adds unweighted locators to just the model paths
    # selected by the fixed-wing descriptors. Validate their offsets independently.
    staged = path.parents[2] != DIST
    stands = {}
    if staged:
        from weapon_targets import apron
        from weapon_targets.c625 import MEMBER
        from weapon_targets.aps import APSEditor

        root = path.parents[2]
        ndf = root.parent / "NDF_Win.dat" if root.name == "c625" else root / "131544/NDF_Win.dat"
        db = APSEditor(Edat(ndf).get(MEMBER)).db
        apron.skeletons(sk, db, verify=True)
        for t, socket in apron.stands(db).items():
            for alt in db.read(t)["DepictionAlternatives"]:
                desc = db.read(alt["ref"]).get("MeshDescriptor")
                if desc:
                    filename = db.read(desc["ref"])["FileName"].lower()
                    stands.setdefault(filename, set()).add(socket.lower())
    report = {}
    for k in (keys or KEYS + ["ZFPV100"]):
        key = "xju9_" + k.lower() + "_chi"
        folder = OUT / k
        reg = json.loads((folder / "rig.json").read_bytes())
        factor = {"air": 217.3985, "heli": 219.561, "land": 219.561, "sea": 337.2578125 * 130 / 210.0}[
            reg["kind"]
        ]
        src = json.loads((folder / "saved.json").read_bytes())
        tables = []
        for name, p in entries.items():
            if key not in name:
                continue
            check_airframe_buffer(spk, k.lower().encode(), p)
            size = np.diff(np.array(struct.unpack_from("<6f", spk, p + 8)).reshape(2, 3), axis=0)[0] / factor
            assert np.allclose(size, src["size"], atol=0.012), (k, size, src["size"])
            (model,) = struct.unpack_from("<H", spk, p + 36)
            a, n = row(112, model, "<2H")
            parts = []
            total = 0
            for j in range(a, a + n):
                u, _, ib, vb, _, _ = row(124, j, "<6H")
                assert u == model
                i, l, c, _ = row(136, ib, "<4I")
                (base,) = struct.unpack_from("<I", spk, 148)
                raw = zlib.decompressobj().decompress(spk[base + i + 4 : base + i + l])
                faces = np.frombuffer(raw, "<u2").cumsum().astype("<u2").reshape(-1, 3)
                assert faces.size == c
                i, l, c, _ = row(156, vb, "<4I")
                (base,) = struct.unpack_from("<I", spk, 168)
                assert faces.max() + 1 == c
                assert np.all(np.diff(np.sort(faces, axis=1), axis=1) != 0)
                parts.append(hashlib.sha256(raw + spk[base + i : base + i + l]).hexdigest())
                total += len(faces)
            tables.append(dict(path=name, size=size.tolist(), faces=total, parts=sorted(parts)))
        assert len(tables) == 3
        assert all(s["faces"] == src["faces"] for s in tables), (
            k,
            src["faces"],
            [s["faces"] for s in tables],
        )
        assert all(s["parts"] == tables[0]["parts"] for s in tables), k
        rigs = []
        for name, p in links.items():
            if key not in name:
                continue
            (i,) = struct.unpack_from("<H", sk, p + 38)
            table, _, count, base = struct.unpack_from("<4I", sk, 176)
            off, length = struct.unpack_from("<II", sk, table + i * 8)
            block = sk[base + off : base + off + length]
            _, n, matrices, _, order, pos = struct.unpack_from("<6I", block)
            locations = {}
            for j, l in enumerate(struct.unpack_from(f"<{n}H", block, 36)):
                label = block[pos : pos + l].decode().lower()
                pos += l
                (ix,) = struct.unpack_from("<I", block, order + 4 * j)
                pose = np.frombuffer(block, "<f4", 12, matrices + 48 * (2 * n + ix)).reshape(3, 4)
                assert "pilot" not in label and np.isfinite(pose).all()
                if label.startswith("prop") and reg["kind"] == "air" and label[-1].isdigit():
                    axis = [0, 0, 1] if k == "VTU" and label in {"prop1","prop2","prop3","prop4"} else [1, 0, 0]
                    assert np.allclose(pose[:, 2], axis, atol=0.0001), (k, label, pose)
                locations[label] = pose.tolist()
            if k in {"ORCA","ORCAVT","AGI815A","LPD071","GATE071"}:
                for node,(_,xyz) in reg["nodes"].items():
                    if node=="Cockpit":  # no pilot, no cockpit operator
                        continue
                    assert node.lower() in locations,(name,node)
                    actual=np.asarray(locations[node.lower()])[:,3]
                    goal=np.asarray(xyz)*[factor,-factor,factor]
                    assert np.allclose(actual,goal,atol=.15),(name,node,actual,goal)
            sockets = {n for n in locations if n.startswith("runway_")}
            assert sockets == stands.get(name, set()), (name, sockets, stands.get(name))
            rigs.append({n: pose for n, pose in locations.items() if n not in sockets})
        assert (len(rigs) == 3 and all(r == rigs[0] for r in rigs)) or (not rigs and k.startswith("LG")), (
            k,
            len(rigs),
        )
        print("PASS", k, src["faces"], len(rigs), flush=True)
        report[k] = dict(lods=tables, rig=rigs[:1])
    (OUT / "lods.json").write_text(json.dumps(report))


if __name__ == "__main__":
    if "fbx" in sys.argv:
        for key in KEYS + ["ZFPV100"]:
            readback(key)
    else:
        audit_lods((Path(sys.argv[1]) if len(sys.argv) > 1 else DIST) / "130278/131544/ZZ_1.dat")
