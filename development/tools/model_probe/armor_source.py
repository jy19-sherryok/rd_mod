from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile
import numpy as np
import fast_simplification as reduce
from model_sources import CHI

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'development/build/modeling/armor'
SRC=CHI

def read99():
    z=zipfile.ZipFile(SRC/'ZTZ99A+Added+Detail.3mf')
    doc=ET.fromstring(z.read('3D/3dmodel.model'))
    cfg=ET.fromstring(z.read('Metadata/model_settings.config'))
    assembly={int(e.get('object_id')):np.fromstring(e.get('transform'),sep=' ').reshape(4,3) for e in cfg.find('assemble')}
    for obj in doc.findall('.//{*}object'):
        no=int(obj.get('id'))
        if no not in assembly:
            continue
        vs,fs=[],[]
        for entry in obj.find('{*}components'):
            src=next(v for k,v in entry.attrib.items() if k.endswith('}path'))
            data=z.read(src[1:])
            raw=dict(re.findall(rb'<object id="(\d+)"(.*?)</object>',data,re.S))[entry.get('objectid').encode()]
            v=np.fromstring(b' '.join(re.findall(rb' [xyz]="([^"]+)"',raw)),sep=' ').reshape(-1,3)
            f=np.fromstring(b' '.join(re.findall(rb' v[123]="(\d+)"',raw)),dtype=np.int32,sep=' ').reshape(-1,3)
            t=np.fromstring(entry.get('transform'),sep=' ').reshape(4,3)
            fs.append(f+sum(map(len,vs)))
            vs.append(v@t[:3]+t[3])
        v,f=np.vstack(vs),np.vstack(fs)
        t=assembly[no]
        yield no,v@t[:3],f,t[3]

def collect():
    OUT.mkdir(exist_ok=True)
    # Only the front and rear upper hull, turret shell, roof, basket,
    # cheeks, gun sections, smoke launchers and wheels are needed. The kit
    # also contains tooling, duplicate plates and exploded track links.
    limits={32:4900,36:4800,89:2600,100:5300,85:1800,2:2100,22:900,81:1350,
            34:1250,40:1250,91:328,97:328,10:650,26:650,117:480,112:380,106:440,18:460}
    data={}
    for n,v,f,t in read99():
        if n not in limits:
            continue
        if len(f)>limits[n]:
            v,f=reduce.simplify(v,f,target_count=limits[n])
        data['v'+str(n)]=v[:,[1,0,2]]*[-.082,.082,.082]
        data['f'+str(n)]=f
    assert len(data)==len(limits)*2
    np.savez(OUT/'kit.npz',**data)


if __name__=='__main__':
    collect()
