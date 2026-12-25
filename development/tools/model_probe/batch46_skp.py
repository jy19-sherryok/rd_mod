"""Read 052C with the SketchUp binding in CPython, outside Blender."""

import sys
import json
import numpy as np
from batch46_source import source, OUT
import os

r = OUT / "readers/Sketchup_Importer/sketchup_importer"
sys.path.insert(0, str(r))
dll = os.add_dll_directory(str(r))
import sketchup

if sys.argv[1:] == ["LST072"]:
    from batch46_source import SRC, ROOT
    root = ROOT / "development/build/landing26/072"
    root.mkdir(exist_ok=True, parents=True)
    m = sketchup.Model.from_file(str(next(SRC.glob("*Shan.skp"))))
else:
    m = sketchup.Model.from_file(str(source("D052C")))
    root = OUT / "D052C"
materials = {}
mats = []
vs = []
uvs = []
ms = []
gs = []
names = []
for i, a in enumerate(m.materials):
    file = ""
    if a.texture:
        file = f"image{i}.png"
        a.texture.write(str(root / file))
    materials[a.name] = i
    mats.append([a.name, (np.array(a.color) / 255).tolist(), file])
mats.append(["default", [0.5] * 4, ""])


def visit(e, mat, name, default):
    index = len(names)
    names.append(name)
    for f in e.faces:
        pts, tris, uv = f.tessfaces
        if not tris:
            continue
        tex = f.material or default
        for tri in tris:
            vs.append([pts[j] for j in tri])
            uvs.append([uv[j][:2] for j in tri])
            ms.append(materials[tex.name] if tex else len(mats) - 1)
            gs.append(index)
    if len(gs) and gs[-1] == index:
        mask = np.flatnonzero(np.array(gs) == index)
        a = np.asarray(vs[mask[0] :]) @ mat[:3, :3].T + mat[:3, 3]
        vs[mask[0] :] = list(a)
    for g in e.groups:
        visit(g.entities, mat @ g.transform, g.name, g.material or default)
    for i in e.instances:
        visit(i.definition.entities, mat @ i.transform, i.definition.name, i.material or default)


visit(m.entities, np.eye(4), "root", None)
(root / "mats.json").write_text(json.dumps(mats))
v = np.asarray(vs, "f")
print(len(v), np.ptp(v, axis=(0, 1)), len(names), len(mats))
np.savez(root / "raw.npz", v=v, t=np.asarray(uvs, "f"), g=gs, m=ms, names=names)
