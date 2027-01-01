"""Read cached shaded triangle strips and assembly transforms from the supplied ZBD-04A.
Needs olefile, numpy and fast-simplification. No external part files are required.
"""
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET
import zlib

import fast_simplification
import numpy as np
import olefile
from model_sources import CHI

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/'development/build/zbd04a'


def inflate(data):
    # SolidWorks stores consecutive, independently compressed 1 MiB chunks.
    pos = 16
    while pos+8 <= len(data):
        size, packed = struct.unpack_from('<II', data, pos)
        if not packed:
            break
        pos += 8
        block = zlib.decompress(data[pos:pos+packed])
        assert len(block) == size
        yield block
        pos += packed


def triangles(data):
    for match in re.finditer(re.escape(struct.pack('<3I', 4, 8, 2)), data):
        pos = match.start()
        count, = struct.unpack_from('<I', data, pos+12)
        if not 0 < count < 20000:
            continue
        sizes = np.frombuffer(data, '<u4', count, pos+16)
        if sizes.min() < 3:
            continue
        start = pos+16+4*count
        stride, _, kind, length = struct.unpack_from('<4I', data, start)
        if stride != 12 or kind != 2 or length != sizes.sum():
            continue
        v = np.frombuffer(data, '<f4', length*3, start+16).reshape(-1, 3)
        # Winding alternates within each strip and resets on every new strip.
        for strip in np.split(v, sizes.cumsum()[:-1].astype(int)):
            tri = np.stack((strip[:-2], strip[1:-1], strip[2:]), axis=1)
            tri[1::2] = tri[1::2, ::-1]
            yield tri


def collect():
    OUT.mkdir(exist_ok=True, parents=True)
    with olefile.OleFileIO(str(CHI / "ZBD-04A.SLDASM")) as source:
        def stream(name):
            return b''.join(inflate(source.openstream(name+'__ZLB').read()))
        data = stream('Contents/DisplayLists')
        tree = ET.fromstring(stream('swXmlContents/COMPINSTANCETREE'))
    refs = [r for r in tree.iter() if r.get('swTransform')]
    parts = {}
    # Cache order follows the first instance of each model. The part named P
    # is a single character, so don't rely on a minimum name length.
    limits = [data.index((r.get('swName')+'-1@Assem1').encode('utf-16le'))
              for r in refs if r.get('swReferenceNumber') == '1'] + [len(data)]
    assert limits == sorted(limits) and len(limits) == 8
    # Individual CAD fasteners, wheels and track links need a lower poly count.
    for start,end,budget in zip(limits,limits[1:],(1600,4900,250,310,210,2400,750)):
        tris = np.concatenate(list(triangles(data[start:end]))).astype(float)
        v, remap = np.unique(tris.reshape(-1,3).round(5 if budget==2400 else 7), axis=0, return_inverse=True)
        faces = remap.reshape(-1,3)
        faces = faces[(np.diff(np.sort(faces, axis=1), axis=1)>0).all(axis=1)]
        if len(faces)>budget:
            v, faces = fast_simplification.simplify(v*1000,faces.astype(np.int32),target_count=budget)
            v /= 1000
        parts[len(parts)] = v, faces
    result = {}
    names = list(dict.fromkeys(r.get('swName') for r in refs))
    for i,r in enumerate(refs):
        part = names.index(r.get('swName'))
        v, faces = parts[part]
        transform = np.fromstring(r.get('swTransform'),sep=' ').reshape(4,4)
        assert np.isclose(np.linalg.det(transform),1)
        # Align the turret and gun to the game's rest pose before parenting.
        if part in (5,6):
            transform[:3,:3] = np.eye(3)
            transform[3,0] = .09595466
        points = (v @ transform[:3,:3] + transform[3,:3])[:,[2,0,1]]
        points = (points-[.13063,.09595466,.06366929])*[78.3,80.5,81.]
        result['v'+str(i)] = points
        result['f'+str(i)] = faces
        print(i, r.get('swName'),len(faces),points.min(0).round(2),points.max(0).round(2))
    assert len(refs) == 21
    np.savez_compressed(OUT/'parts.npz', **result)


if __name__ == '__main__':
    collect()
