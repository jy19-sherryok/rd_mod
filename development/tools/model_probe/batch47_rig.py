"""Private printable and game art in physical metres, x forward, z up."""

import sys, numpy as np, json
import trimesh
from scipy.spatial.transform import Rotation
from batch47_sources import OUT, source
from batch46_assemble import axes, center, weld
from batch46_paint import atlas
from batch46_checks import audit
from batch46_truck import wheels

C = "Chassis"
T = "Tourelle_01"
B = "Axe_Canon_01"
R = "radar"


def rot(axis, angle):
    return Rotation.from_euler(axis, angle, degrees=True).as_matrix().T


def raw(k):
    return np.load(OUT / k / "raw.npz")


def size(v):
    return np.ptp(v, axis=(0, 1))


class Rig:
    def __init__(self, k, kind="land"):
        self.k = k
        self.kind = kind
        self.nodes = {C: [None, [0, 0, 0]]}
        self.blocks = []
        self.sources = []
        self.maps = []
        self.tips = {}
        self.rolling = False
        self.fx = 3

    def node(self, label, p=(0, 0, 0), parent=C):
        self.nodes[label] = [parent, np.asarray(p, float).tolist()]
        return label

    def pivot(self, p, axis=None, tip=None, i=1):
        a = self.node(f"Tourelle_{i:02}", p)
        b = self.node(f"Axe_Canon_{i:02}", p if axis is None else axis, a)
        self.node(f"Canon_{i:02}", self.nodes[b][1], b)
        if tip is not None:
            self.tips[i] = tip
        return a, b

    def part(self, v, bone=C, col=-1, t=None):
        v = np.asarray(v, "f")
        if not len(v):
            return
        n = len(v)
        self.blocks.append(
            (
                v,
                np.zeros((n, 3, 2), "f") if t is None else t,
                np.broadcast_to(col, (n,)).astype("i"),
                np.broadcast_to(bone, (n,)).astype("<U27"),
            )
        )

    def box(self, p, d, bone=C, col=-1, angle=0):
        v = trimesh.creation.box(extents=d).triangles
        self.part((v @ rot("y", angle) if angle else v) + p, bone, col)

    def tube(self, p, q, r, bone=C, col=-1, n=16):
        self.part(trimesh.creation.cylinder(r, segment=[p, q], sections=n).triangles, bone, col)

    def hull(self, rings, bone=C, col=-1):
        pts = []
        for x, w, z, h in rings:
            for y in (-w, w):
                for a in [z, h]:
                    pts.append((x, y, a))
        self.part(trimesh.convex.convex_hull(np.array(pts)).triangles, bone, col)

    def add(self, k, dirs=(1, 2, 3), length=None, offset=(0, 0, 0), pick=None, scale=None, base=True):
        a = raw(k)
        g = a["g"]
        m = a["m"].astype("i")
        v = axes(a["v"], *dirs)
        t = a["t"] if "t" in a else np.zeros((len(v), 3, 2), "f")
        names = a["names"]
        if pick:
            mask = pick(g, m, names, v)
            v, t, g, m = (b[mask] for b in (v, t, g, m))
        factor = scale if scale is not None else (length / size(v)[0] if length else 1)
        v *= factor
        if base:
            v -= np.r_[center(v)[:2], v[:, :, 2].min()]
        v += offset
        self.sources.append((k, np.asarray(factor).tolist(), dirs))
        return v, t, g, m

    def commit(self, data, parts=C, keep=None):
        v, t, g, m = data
        k = self.sources[-1][0]
        f = OUT / k / "mats.json"
        mapped = m.copy()
        if f.is_file():
            rows = json.loads(f.read_bytes())
            mapped[m >= 0] += len(self.maps)
            for label, col, path in rows:
                if k == "CHV":
                    path = "texture_diffuse.png"
                if not path and source(k).suffix == ".obj":
                    candidates = [
                        q
                        for q in source(k).parent.glob("*.png")
                        if q.stem.lower().endswith(("_tex", "_baking", "_diffuse", "_albedo"))
                    ]
                    if candidates:
                        path = str(max(candidates, key=lambda p: p.stat().st_size))
                if path:
                    path = str((OUT / k / path).resolve())
                self.maps.append([label, col, path])
        else:
            mapped[:] = -1
        mask = slice(None) if keep is None else keep
        self.part(v[mask], np.broadcast_to(parts, (len(v),))[mask], mapped[mask], t[mask])

    def finish(self):
        k = self.k
        v, t, m, bones = [np.concatenate(a) for a in zip(*self.blocks)]
        if T not in self.nodes:
            self.pivot([0, 0, 0])
        if self.kind in ("land", "sea"):
            for i in range(1, self.fx + 1):
                bone = f"Axe_Canon_{i:02}"
                if bone not in self.nodes:
                    self.pivot(self.nodes[T][1], i=i)
                p = np.array(self.nodes[bone][1])
                for j in range(1, 9):
                    pt = p + [0.53, (-1) ** j * 0.12, 0.06]
                    if i in self.tips:
                        pt = self.tips[i]
                    self.node(f"Fx_Tourelle_{i:02}_Tir_{j:02}", pt, bone)
            self.node("Fx_Stress_01", (0, 0, 1.2))
            self.node("Fx_Stress_02", (-1, 0, 1.4))
        if self.rolling:
            wheels(k, v, bones, self.node, None)
        if k in ("Z8G", "Z20F"):
            from rotary_scale import oriented_ids

            ids = oriented_ids(v)
        else:
            ids = weld(v)
        if k in ("CLAW", "Z10H", "Z10AH", "SU35"):
            # Vertices either side of a quantisation boundary survive the hash.
            # Match all three corners cyclically within eight micrometres.
            from scipy.spatial import cKDTree

            pts = v[ids]
            i, j = cKDTree(pts.mean(1)).query_pairs(0.000009, output_type="ndarray").T
            duplicate = np.logical_or.reduce(
                [np.abs(pts[i] - np.roll(pts[j], shift, axis=1)).max((1, 2)) < 0.000008 for shift in range(3)]
            )
            ids = np.delete(ids, np.unique(j[duplicate]))
        removed = len(v) - len(ids)
        v, t, m, bones = (a[ids] for a in (v, t, m, bones))
        folder = OUT / k
        folder.mkdir(exist_ok=True)
        palette = OUT / ("paint_" + k)
        palette.mkdir(exist_ok=True)
        (palette / "mats.json").write_text(json.dumps(self.maps), encoding="utf8")
        for gear in [False, True] if self.kind == "air" else [False]:
            name = ("LG" if gear else "") + k
            dest = OUT / name
            dest.mkdir(exist_ok=True)
            sel = (bones == "Gear") == gear
            xyz, uv, mat, parts = (a[sel] for a in (v, t, m, bones))
            if gear:
                parts[:] = C
            nodes = {C: self.nodes[C]} if gear else self.nodes
            assert len(parts) and set(parts) <= nodes.keys(), (name, len(parts), set(parts) - nodes.keys())
            print(name, len(parts), size(xyz).round(3), list(np.unique(parts))[:12], flush=True)
            desc = dict(
                key=name, source=self.sources, kind=self.kind, nodes=nodes, faces=len(parts), removed=removed
            )
            if "--draft" in sys.argv:
                audit(xyz, parts, name, dest / "draft", w=270, h=153)
                continue
            mapped = atlas(name, palette.name, xyz, uv, mat, self.kind, parts)
            from batch48_paint import RIMS
            rolling = np.char.startswith(parts, "Roue_") if name in RIMS else False
            res = 1024 if gear else 2048
            for color, index in [(-3, 0), (-4, 2), (-5, 7), (-6, 4), (-7, 5), (-8, 6)]:
                mapped[(mat == color) & np.logical_not(rolling)] = [(index * 16 + 8) / res, 1 - 7.5 / res]
            np.savez(dest / "prepared.npz", v=xyz, t=mapped, parts=parts)
            (dest / "rig.json").write_text(json.dumps(desc, indent=2), encoding="utf8")


def groups(g):
    return np.full(len(g), C, dtype="<U27")


def run(keys, fn):
    import traceback

    failures = []
    for k in [arg for arg in sys.argv[1:] if not arg.startswith("--")] or keys:
        try:
            fn(k).finish()
        except Exception:
            failures.append(k)
            traceback.print_exc()
    if failures:
        raise ValueError(failures)
