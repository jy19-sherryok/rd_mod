"""815A and ORCA. Build from local print components, never from print-bed transforms."""

import json
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import numpy as np
import trimesh
from batch46_source import OUT, source, unpack
from batch46_assemble import weld
from batch46_paint import atlas


def build(key):
    parent = "ORCA" if key == "ORCAVT" else key
    a = np.load(OUT / parent / "raw.npz")
    blocks = []
    nodes = {"Chassis": [None, [0, 0, 0]]}

    def node(tag, p, bone="Chassis"):
        nodes[tag] = [bone, np.asarray(p).tolist()]
        return tag

    def add(v, bone="Chassis", mat=-1):
        blocks.append((np.asarray(v, "f"), bone, mat))

    def box(p, d, bone="Chassis", mat=-1):
        add(trimesh.creation.box(extents=d).triangles + p, bone, mat)

    def rod(p, q, r, bone="Chassis", mat=-1):
        add(trimesh.creation.cylinder(r, segment=[p, q], sections=12).triangles, bone, mat)

    def gun(i, x, y, z, size, twin=True):
        o = np.array([x, y, z])

        def p(dx, dy, dz):
            return o + np.array([dx, dy, dz]) * size

        def part(v, d, g, m=-1):
            box(p(*v), np.array(d) * size, g, m)

        t = node(f"Tourelle_{i:02}", o)
        b = node(f"Axe_Canon_{i:02}", p(0.39, 0, 1.23), t)
        node(f"Canon_{i:02}", p(0.39, 0, 1.23), b)
        node(f"Fx_Tourelle{i}_Tir_01", p(3.647, 0, 1.23), b)
        rod(p(0, 0, -0.176), p(0, 0, 0.16), 1.216 * size)
        rod(p(0, 0, 0.117), p(0, 0, 0.38), 1.03 * size, t, -5)
        corners = [
            p(x, s * w, h)
            for x, w, h in [(-1.17, 1.09, 0.33), (0.99, 1.07, 0.33), (-0.94, 0.84, 1.927), (0.58, 0.723, 1.753)]
            for s in [-1, 1]
        ]
        add(trimesh.convex.convex_hull(np.array(corners)).triangles, t)
        part((-0.321, 0, 1.942), (0.692, 0.693, 0.237), t)
        for s in (-1, 1):
            part((-0.811, s * 0.959, 1.127), (0.39, 0.143, 0.508), t, -5)
        part((0.944, 0, 1.233), (0.696, 1.0, 0.727), b, -5)
        for s in [-1, 1] if twin else [0]:
            rod(p(0.78, s * 0.244, 1.23), p(2.273, s * 0.244, 1.23), 0.154 * size, b, -3)
            rod(p(2.21, s * 0.244, 1.23), p(3.65, s * 0.244, 1.23), 0.096 * size, b, -3)
            rod(p(3.491, s * 0.244, 1.23), p(3.616, s * 0.244, 1.23), 0.129 * size, b, -5)

    if key == "AGI815A":
        # CAD origin fields align the mast socket, both dome bases and
        # the lower hull. Ignore pins, name plates and display stand.
        with ZipFile(source(parent)) as zipfile:
            root = ET.fromstring(zipfile.read("Metadata/model_settings.config"))
        for obj in root.findall("object"):
            idx = int(obj.get("id"))
            if idx not in (2, 4, 6, 8, 10, 16):
                continue
            metadata = {m.get("key"): m.get("value") for m in obj.find("part").findall("metadata")}
            off = np.array([float(metadata["source_offset_" + c]) for c in "xyz"])
            group = list(a["names"]).index(f"{idx}_{idx - 1}")
            v = (a["v"][a["g"] == group] + off + [-5.55, 0.023, 22.309]) * 132.6 / 266.0
            # Drop mating caps inside the waterline. Keep the exposed ledges.
            if idx == 2:
                v = v[v[:, :, 2].min(1) < -0.004]
            add(v, mat=-6 if idx in (8, 10) else -1)
        gun(1, 42.32, 0, 7.764, 1.02)
        for s, i in [(-1, 2), (1, 4)]:
            gun(i, -21.727, 6.344 * s, 10.465, 0.702)
            for j in range(3, 6):
                box((22.514 + j * 0.989, s * 8.66, 15.846), (0.819, 0.156, 0.634), "Chassis", -4)
        for j in range(-6, 7):
            box((27.839, j * 0.958, 15.815), (0.109, 0.771, 0.652), "Chassis", -4)
        for s in (-1, 1):
            rod((15.65, s * 1.1, 24.95), (15.65, s * 1.1, 29.415), 0.049, "Chassis", -5)
    elif key == "ORCA":
        v = a["v"][a["g"] == 3] * [-0.29, -0.29, 0.29] + [0, 0, 26.9485475 * 0.29]
        add(v)
        gun(1, 14.36, 0, 5.087, 0.711, False)
        launcher = node("Tourelle_02", (1.0, 0.0, 6.4))
        axis = node("Axe_Canon_02", (1.0, 0.0, 6.4), launcher)
        node("Canon_02", (1.0, 0.0, 6.4), axis)
        # Closed launch bay. The four rounds are an in-game loadout.
        box((0.785, 0, 6.944), (6.552, 4.422, 0.989))
        for j in range(4):
            x = 0.796 + 1.501 * (-1 if j < 2 else 1)
            y = 1.042 * (-1 if j % 2 else 1)
            box((x, y, 7.444), (2.849, 1.923, 0.083), "Chassis", -5)
            box((x, y, 7.495), (2.717, 1.785, 0.038))
            box((x, y + 0.713, 7.525), (1.784, 0.066, 0.054), "Chassis", -3)
            for label in (f"Fx_Tourelle2_Tir_{j + 1:02}", f"AA_1_{j + 1}"):
                node(label, (x, y, 7.634), axis)
        node("HeliSpot", (-21.0, 0, 4.81))
    else:
        # Both visuals use the same aircraft. Only the live one gets rotor
        # operators and the two inventory-dependent missile depictions.
        v = a["v"][a["g"] == 0] * [-0.29, -0.29, 0.29] + [0, -10.751 * 0.29, 6.034 * 0.29]
        # Colour complete faces of the floats. Avoid diagonal half-quads on the nose.
        dark = v[:, :, 2].max(1) < 0.59
        add(v[~dark])
        add(v[dark], mat=-4)
        h = (0.81, 0, 3.68)
        main = node("Helice_LS_1", h, node("Bloc_Moteur_1", h))
        rod((0.81, 0, 3.13), h, 0.135, mat=-5)
        rod((0.81, 0, 3.532), (0.81, 0, 3.799), 0.226, main, -5)
        tail = (-3.432, -0.34, 3.078)
        aux = node("Helice_LS_2", tail, node("Bloc_Moteur_2", tail))
        rod((-3.432, 0.09, 3.078), tail, 0.089, mat=-5)
        rod((-3.432, -0.27, 3.078), (-3.432, -0.42, 3.078), 0.113, aux, -3)
        box(tail, (0.111, 0.04, 1.13), aux, -3)
        for s in (-1, 1):
            for j in range(2):
                d = [0.0, 0.0, 0.0]
                d[j] = s * 1.926
                span = [0.197, 0.197, 0.059]
                span[j] = 3.56
                box(np.array(h) + d, span, main, -3)
                d[j] = s * 3.742
                box(np.array(h) + d, [0.087 if k == j else a for k, a in enumerate(span)], main, -6)
        add(trimesh.creation.icosphere(subdivisions=2, radius=0.317).triangles + [3.12, 0, 0.856], mat=-5)
        rod((3.27, 0, 0.797), (3.46, 0, 0.774), 0.136, mat=-4)
        base = (0.38, 0, 1.12)
        aim = node("Axe_Canon_01", base, node("Tourelle_01", base))
        node("Canon_01", base, aim)
        for i, s in enumerate((1, -1), 1):
            # Vent grilles, exhaust stubs and navigation lenses on the print model.
            box((0.28, s * 0.974, 1.916), (0.889, 0.348, 0.241), "Chassis", -5)
            for l in range(6):
                box((-0.065 + 0.134 * l, s * 1.153, 1.913), (0.053, 0.022, 0.189), "Chassis", -3)
            rod((-0.212, s * 0.535, 2.349), (-0.816, s * 0.643, 2.352), 0.16, mat=-5)
            rod((-0.765, s * 0.643, 2.352), (-0.823, s * 0.643, 2.353), 0.127, mat=-3)
            box((1.781, s * 1.144, 1.652), (0.344, 0.092, 0.133), "Chassis", -6)
            box((0.41, s * 1.192, 1.546), (0.788, 1.105, 0.122))
            box((0.38, s * 1.48, 1.364), (1.225, 0.141, 0.275), "Chassis", -5)
            node(f"AA_1_{i}", (0.38, s * 1.48, 1.12))
            node(f"Fx_Chaleur_{i}", (-0.423, s * 0.56, 2.136))
            node(f"Fx_Stress_{i:02}", (0.824, s * 0.728, 1.83))
            for j in (i, i + 2):
                node(f"Fx_Tourelle1_Tir_{j:02}", (1.57, s * 1.48, 1.12), aim)
        node("Cockpit", (2.371, 0, 1.32))
        node("Fx_Leurre", (-1.23, 0, 1.82))
    if key != "ORCAVT":
        for i in range(4):
            node(f"Fx_Stress_0{i + 1}", ((1 - i) * 6, 0, 7))
        node("Fx_Sillage", (-64 if key == "AGI815A" else -28, 0, 0.04))
        node("Fx_Fumee_Cheminee", (-16, 0, 15.7) if key == "AGI815A" else (-8, 0, 8.2))
    v = np.concatenate([g[0] for g in blocks])
    parts = np.concatenate([np.full(len(g), b) for g, b, m in blocks])
    m = np.concatenate([np.full(len(g), m, "i") for g, b, m in blocks])
    idx = weld(v)
    v, parts, m = (a[idx] for a in (v, parts, m))
    kind = "heli" if key == "ORCAVT" else "sea"
    t = atlas(key, key, v, np.zeros((len(v), 3, 2), "f"), m, kind, parts)
    for mark, color in [(-3, 0), (-4, 2), (-5, 7), (-6, 4)]:
        t[m == mark] = [(color * 16 + 8) / 2048, 1 - 7.5 / 2048]
    dest = OUT / key
    dest.mkdir(exist_ok=True)
    np.savez(dest / "prepared.npz", v=v, t=t, parts=parts)
    (dest / "rig.json").write_text(
        json.dumps(dict(key=key, source=parent, kind=kind, nodes=nodes, faces=len(v)), indent=2)
    )
    print(key, len(v), v.min((0, 1)), v.max((0, 1)))


if __name__ == "__main__":
    for k in ("AGI815A", "ORCA"):
        unpack(k)
        build(k)
    build("ORCAVT")
