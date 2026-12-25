"""Read local user-supplied landing craft assets. Keep original charts and groups."""
from pathlib import Path
import struct
import sys
import zipfile
import io

import numpy as np
from batch46_source import ROOT, SRC

WORK = ROOT / 'development/build/landing26'
sys.path.insert(0, str(WORK / 'lib'))


def zubr():
    import py7zr
    folder = WORK / "zubr"
    folder.mkdir(exist_ok=True, parents=True)
    with zipfile.ZipFile(SRC / "zubr-class-hovercraft.zip") as z:
        with py7zr.SevenZipFile(io.BytesIO(z.read(z.namelist()[0]))) as archive:
            archive.extractall(folder)
    with py7zr.SevenZipFile(folder / "Textures_DDS.7z") as archive:
        archive.extractall(folder)
    raw = (folder / '3ds file.3DS').read_bytes()

    def chunks(i, end):
        while i < end:
            kind, size = struct.unpack_from('<HI', raw, i)
            assert size >= 6 and i + size <= end
            yield kind, i+6, i+size
            i += size

    def string(i):
        return raw[i:raw.index(b'\0', i)].decode('latin1')

    def num(i):
        return struct.unpack_from('<H', raw, i)[0]

    def faces(i, end):
        n = num(i)
        idx = np.frombuffer(raw, '<u2', 4*n, i+2).reshape(n, 4)[:, :3]
        material = np.zeros(n, int)
        for tag, p, _ in chunks(i+2+8*n, end):
            if tag == 0x4130:
                name = string(p)
                p += len(name)+1
                material[np.frombuffer(raw, '<u2', num(p), p+2)] = list(mats).index(name)
        return idx, material

    vs, ts, ms, gs, names, mats = [], [], [], [], [], {}
    for tag, a, b in chunks(6, len(raw)):
        if tag != 0x3d3d:
            continue
        for k, i, end in chunks(a, b):
            if k == 0xafff:
                for typ, s, t in chunks(i, end):
                    if typ == 0xa000:
                        key = string(s)
                        mats[key] = ''
                    if typ == 0xa200:
                        for j, p, q in chunks(s, t):
                            if j == 0xa300:
                                mats[key] = string(p).split('.')[0]
            if k != 0x4000:
                continue
            name = string(i)
            for m, s, t in chunks(i+len(name)+1, end):
                if m != 0x4100:
                    continue
                mesh = {k: (a,b) for k,a,b in chunks(s,t)}
                def array(k, dim):
                    start = mesh[k][0]
                    return np.frombuffer(raw,'<f', num(start)*dim, start+2).reshape(-1,dim)
                idx, mi = faces(*mesh[0x4120])
                vs.append(array(0x4110,3)[idx])
                ts.append(array(0x4140,2)[idx] if 0x4140 in mesh else np.zeros((len(idx),3,2)))
                ms.append(mi)
                gs.append(np.full(len(idx),len(names)))
                names.append(name)
    np.savez(folder / "raw.npz", v=np.concatenate(vs), t=np.concatenate(ts), m=np.concatenate(ms),
             g=np.concatenate(gs), names=names, mats=list(mats.values()))


def landing():
    import trimesh
    with zipfile.ZipFile(next(SRC.glob("野马*stls.zip"))) as z:
        for i,k in enumerate(z.namelist()):
            hull = trimesh.load(io.BytesIO(z.read(k)), file_type='stl')
            np.savez(WORK / f"stl{i}.npz",v=hull.triangles.astype('f'))


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True, parents=True)
    landing()
    zubr()
