"""Separate decorative low-poly store based on the supplied display photograph."""
import sys
from pathlib import Path
from math import pi,cos,sin

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import prepare_showroom as art

art.OUT=art.OUT.parent/'wz8'
key='ZHJ10'
atlas=art.OUT/(key+'_paint.png')
pixels=np.ones((128,512,4),dtype='f')
for i,h in enumerate(['dcb56a','b08249','242224','f9dd94']):
    pixels[:,128*i:128*(i+1),:3]=np.array(list(bytes.fromhex(h)))/255
img=bpy.data.images.new(key,512,128)
img.pixels.foreach_set(pixels.ravel())
img.filepath_raw=str(atlas)
img.file_format='PNG'
img.save()


def prop():
    for a,b,c in [(-2,-1.63,1),(-1.63,-.28,0),(-.28,.34,2),(.34,1.82,0),(1.82,2,3)]:
        art.tube((a,0,0),(b,0,0),.158,c,14)
    for j in range(4):
        angle=pi*(.25+.5*j)
        axis=Vector((0,cos(angle),sin(angle)))
        normal=Vector((0,-sin(angle),cos(angle)))
        for x,w,r in [(-.14,.32,.398),(1.39,.19,.27)]:
            art.slab([Vector((x+u,0,0))+v*axis for u,v in
                      [(-w,.12),(-w*.8,r),(w*.6,r),(w,.12)]],.018*normal,3)
    for i,(ids,ink) in enumerate(zip(art.faces,art.inks)):
        art.inks[i]=tuple(((ink+.5)/4+.01*cos(2*pi*j/len(ids)),.6+.02*sin(2*pi*j/len(ids))) for j in range(len(ids)))


art.export(key,prop,(-2,0,-1,.4),stations=(),texture=atlas)
