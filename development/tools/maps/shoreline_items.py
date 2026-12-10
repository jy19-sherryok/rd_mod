"""Build editor source objects from shipped WARNO prototypes and explicit geometry.

The reference contains a complete two-house garrison district. Its buildings,
district polygon and tag are copied together; baked geometry is never forged.
"""
import argparse
import copy
import json
import math
from pathlib import Path
import random
import struct
import sys

ROOT=Path(__file__).resolve().parents[3]
from scenario_io import Ndf

WORLD=1310720


def vec(v): return (11,list(v))
def seq(v): return (17,list(v))


class Items:
    def __init__(self, reference):
        self.ndf=Ndf(reference.read_bytes())
        self.objects=list(self.ndf.objects)
        self.strings=list(self.ndf.strings)
        self.fields={}
        for i,(name,owner) in enumerate(self.ndf.properties):
            self.fields[(self.ndf.classes[owner],name)]=i
        self.selected=[]
        self.inventory={}

    def text(self,s):
        if s not in self.strings:self.strings.append(s)
        return (7,self.strings.index(s))

    def value(self,value):
        kind,payload=value
        out=struct.pack('<I',kind)
        if kind==0:return out+struct.pack('<?',payload)
        if kind==7:return out+struct.pack('<I',payload)
        if kind==11:return out+struct.pack('<3f',*payload)
        if kind==9:
            oid,cls=payload
            return out+struct.pack('<3I',0xbbbbbbbb,oid,cls)
        if kind==17:return out+struct.pack('<I',len(payload))+b''.join(self.value(x) for x in payload)
        if kind==34:return out+b''.join(self.value(x) for x in payload)
        raise ValueError(kind)

    def record(self,cls,fields):
        return struct.pack('<I',self.ndf.classes.index(cls))+b''.join(
            struct.pack('<I',self.fields[(cls,k)])+self.value(v) for k,v in fields.items())

    def add(self,cls,fields,desc):
        oid=len(self.objects)
        self.objects.append(self.record(cls,fields))
        self.selected.append(oid)
        self.inventory[desc]=self.inventory.get(desc,0)+1
        return oid

    def point(self,desc,x,y,z=0,angle=0):
        a=math.radians(angle);c,s=math.cos(a),math.sin(a)
        return self.add('TSaveDescriptorItemPoint',{
            'AxeX':vec([c,s,0]),'AxeY':vec([-s,c,0]),'AxeZ':vec([0,0,1]),
            'AxeT':vec([x,y,z]),'SceneryDescriptor':self.text(desc)},desc)

    def path(self,desc,points,*,surface=False):
        points=[[float(x),float(y),0.] for x,y in points]
        count=len(points) if surface else len(points)-1
        fields={'Positions':seq(vec(p) for p in points),
                'Handles':seq((34,[vec([0,0,0]),vec([0,0,0])]) for _ in range(count))}
        if surface:
            fields.update({'Circular':(0,True),'SurfaceCenterAxeX':vec([1,0,0]),
                'SurfaceCenterAxeY':vec([0,1,0]),'SurfaceCenterAxeZ':vec([0,0,1]),
                'SurfaceCenterAxeT':vec([sum(p[k] for p in points)/len(points) for k in range(3)])})
        fields['SegmentSceneryDescriptors']=seq(self.text(desc) for _ in range(count))
        if surface:fields['SurfaceSceneryDescriptor']=self.text(desc)
        return self.add('TSaveDescriptorItemPath',fields,desc)

    def district(self,x,y,polygon=76,point_ids=(13300,13310,13315)):
        # Verified source polygon 76 contains exactly these two house groups
        # and tag 13315 in the shipped _1x1_Urban source.
        d=self.ndf.read(polygon)[0]
        origin=d['SurfaceCenterAxeT'][:2]
        delta=[x-origin[0],y-origin[1]]
        self.path('Selection_Zone',[[p[k]+delta[k] for k in range(2)] for p in d['Positions']],surface=True)
        for oid in point_ids:
            cls=self.ndf.cls(oid)
            before,spans=self.ndf.read(oid)
            raw=bytearray(self.objects[oid])
            start,end=spans['AxeT'];relative=start-self.ndf.object_offsets[oid]
            position=[before['AxeT'][k]+delta[k] for k in range(2)]+[before['AxeT'][2]]
            raw[relative:relative+end-start]=self.value(vec(position))
            new_id=len(self.objects);self.objects.append(bytes(raw));self.selected.append(new_id)
            desc=before['SceneryDescriptor'];self.inventory[desc]=self.inventory.get(desc,0)+1

    def save(self,path):
        refs=[(9,(i,struct.unpack_from('<I',self.objects[i])[0])) for i in self.selected]
        self.objects[0]=self.record('TSaveDescriptorItemList',{'Items':seq(refs)})
        changes={'OBJE':b''.join(obj+b'\xab'*4 for obj in self.objects),
                 'STRG':b''.join(struct.pack('<I',len(s.encode('latin1')))+s.encode('latin1') for s in self.strings)}
        chunks=bytearray(self.section('CHNK'))
        struct.pack_into('<I',chunks,4,len(self.objects));changes['CHNK']=bytes(chunks)
        output=bytearray(self.ndf.data[:40]);toc=[]
        struct.pack_into('<I',output,12,0)
        for name in self.ndf.sections:
            data=changes.get(name,self.section(name));toc.append((name,len(output),len(data)));output.extend(data)
        struct.pack_into('<Q',output,16,len(output))
        output.extend(b'TOC0'+struct.pack('<I',len(toc)))
        for name,offset,size in toc:output.extend(struct.pack('<8sQQ',name.encode(),offset,size))
        struct.pack_into('<Q',output,32,len(output))
        path.write_bytes(output)
        check=Ndf(bytes(output));actual=check.read(0)[0]['Items']
        assert [r['ref'] for r in actual]==self.selected
        for i in self.selected:check.read(i)
        return {'placed_objects':len(self.selected),'districts':self.inventory.get('Selection_Zone',0),
                'inventory':self.inventory,'reference':'WARNO _1x1_Urban / Items.sav',
                'baking_required':True}

    def section(self,name):
        offset,size=self.ndf.sections[name];return self.ndf.data[offset:offset+size]


def build(reference,folder):
    items=Items(reference)
    def world(coords):return [(x*WORLD,y*WORLD) for x,y in coords]
    items.point('WaterBody_Mark',.78*WORLD,.78*WORLD,35*215)
    for uv in [(.25,.515),(.27,.515),(.29,.515),(.49,.25),(.49,.27),(.49,.29),(.13,.21),(.15,.22)]:
        items.district(*(v*WORLD for v in uv))
    items.district(.37*WORLD,.37*WORLD,9532,(28253,28534))
    roads=[[(.07,.82),(.10,.65),(.17,.47),(.31,.31),(.47,.17),(.65,.10),(.82,.07)],
           [(.16,.16),(.23,.25),(.31,.31)],[(.14,.57),(.25,.49),(.36,.43)]]
    for road in roads:
        items.path('MultiLine_RoadBitumen_Small',world(road))
        items.path('Road',world(road))
    items.path('Bezier_RoadDirt',world([(.12,.65),(.20,.55),(.26,.42),(.25,.27)]))
    for forest in [[(.15,.3),(.2,.28),(.25,.31),(.23,.39),(.17,.40)],
                   [(.31,.14),(.41,.13),(.43,.18),(.40,.22),(.33,.21)],
                   [(.03,.48),(.06,.43),(.09,.45),(.08,.55),(.04,.57)]]:
        items.path('Multifiller_Forest',world(forest),surface=True)
    items.path('RND_Multifiller_Field_Green',world([(.07,.08),(.13,.08),(.13,.15),(.07,.15)]),surface=True)
    items.path('RND_Field_Fence',world([(.07,.08),(.13,.08),(.13,.15)]))
    items.path('Filler_Asphalt_Grey',world([(.55,.07),(.61,.07),(.61,.11),(.55,.11)]),surface=True)
    rng=random.Random(17)
    for i in range(65):
        t=i/64;x=.30+.18*t;y=.39-.16*t
        items.point('RND_Tree',(x+rng.uniform(-.002,.002))*WORLD,(y+rng.uniform(-.002,.002))*WORLD,angle=rng.randrange(360))
    for desc,uv in [('Annex_Water_Tower',(.2,.18)),('Farm_Reserve_Water_01',(.12,.12)),
                    ('Airport_Control_Tower_01',(.57,.09)),
                    ('StreetLight_01',(.25,.48)),('Office_01',(.34,.36))]:
        items.point(desc,*(v*WORLD for v in uv))
    report=items.save(folder/'Items.sav')
    (folder/'shoreline-objects.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--reference',type=Path,default=ROOT/'development/build/shoreline-lab/original-items.ndfbin')
    args=parser.parse_args();build(args.reference,args.folder)
