"""Report the height distribution and rim outline of selected kit parts."""

import json
import sys
from pathlib import Path

import bpy
import numpy as np

SOURCE = Path(sys.argv[sys.argv.index('--') + 1])
INDICES = [int(v) for v in sys.argv[sys.argv.index('--') + 2].split(',')]
bpy.ops.wm.read_factory_settings(use_empty=True)
for plate in sorted(SOURCE.glob('input_plate_*.glb')):
    bpy.ops.import_scene.gltf(filepath=str(plate))
meta = {p['index']: p for p in json.loads((SOURCE.parents[1] / 'parts/parts.json').read_text(encoding='utf8'))}

for index in INDICES:
    info = meta[index]
    obj = bpy.data.objects[info['name']]
    verts = np.array([obj.matrix_world @ v.co for v in obj.data.vertices])
    z = verts[:, 2]
    print(f'--- {index} {info["name"]} verts={len(verts)} z {z.min():.4f}..{z.max():.4f}')
    hist, edges = np.histogram(z, bins=12)
    for count, lo, hi in zip(hist, edges[:-1], edges[1:]):
        print(f'   {lo:.4f}-{hi:.4f}: {count}')
    top = verts[z > z.max() - 0.0008]
    print(f'   near-top verts={len(top)} x {top[:,0].min():.4f}..{top[:,0].max():.4f} '
          f'y {top[:,1].min():.4f}..{top[:,1].max():.4f}')
    bottom = verts[z < z.min() + 0.0008]
    print(f'   near-bottom verts={len(bottom)} x {bottom[:,0].min():.4f}..{bottom[:,0].max():.4f} '
          f'y {bottom[:,1].min():.4f}..{bottom[:,1].max():.4f}')
