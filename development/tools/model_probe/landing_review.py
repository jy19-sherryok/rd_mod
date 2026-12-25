"""Reproducible source, assembly, Toolkit, skin and packed LOD checks."""
from pathlib import Path
import os
import sys
import hashlib
import json

import numpy as np

os.environ["RD_CHI_BATCH"]="landing26"
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime'))
from landing_prepare import R, ART, inspect, unique
from batch46_checks import audit
from batch46_packed import audit_lods, DIST
from rotary_scale import units

KEYS="YEMA726 ZUBR LST072 BOW072 HEXBASE".split()


def test(v,label,out):
    rec=audit(v,None,label,out,w=288,h=164)
    print(label,rec['faces'],rec['degenerate'],len(v)-len(unique(v)),
          sum(x[4] for x in rec['views']),flush=True)
    return rec


def main():
    for key in ('stl0','stl1','stl2','zubr/raw','072/raw'):
        v=np.load(R/(key+'.npz'))['v']
        test(v,key,R/(key.replace('/','-')+'-check'))
    textures=set()
    for k in KEYS:
        folder=R/k
        textures.add(hashlib.sha256((ART/(k+'_paint.png')).read_bytes()).digest())
        for stage in ['prepared','export','saved']:
            a=np.load(folder/(stage+'.npz'))
            rec=test(a['v'],k+'-'+stage,folder/stage)
            assert not rec['degenerate']
            if stage=='saved':
                assert not any('pilot' in n.lower() for n in a['names'])
                assert np.allclose(rec['size'],size,atol=.002)
                assert rec['faces']==faces
            if stage=='export':
                size,faces=rec['size'],rec['faces']
        inspect(k,'saved')
    assert len(textures)==len(KEYS)
    path=Path(sys.argv[1]) if len(sys.argv)>1 else DIST/'130278/131544/ZZ_1.dat'
    lods=audit_lods(path,KEYS)
    for k in KEYS:
        rig=lods[k]['rig'][0]
        nodes=json.loads((R/k/'rig.json').read_text())['nodes']
        for key,(_,xyz) in nodes.items():
            loc=np.asarray(rig[key.lower()])[:,3]
            assert np.allclose(loc,np.asarray(xyz)*[1,-1,1]*units(k,'sea'),atol=.15),(key,loc,xyz)


if __name__=='__main__':
    main()
