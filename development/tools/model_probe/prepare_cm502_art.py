"""Static low-poly game effect for the GJ-11 card, in arbitrary illustration units."""
from math import pi, cos, sin
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import prepare_showroom as art

art.OUT=art.OUT.parent/'wz8'
KEY='ZCM502'
ATLAS=art.OUT/(KEY+'_paint.png')
STUDY=Path(__file__).resolve().parents[2]/'build/gj11'


def paint():
    pixels=np.ones((256,1024,4),dtype='f')
    colors=['c0cbda','a7b6ca','151a24','4e5a70','201e21','966a53','384962','eff5fc']
    for i,h in enumerate(colors):
        pixels[:,128*i:128*(i+1),:3]=np.array(list(bytes.fromhex(h)))/255
    # Original stencil lettering on the side strip.
    pixels[:96,:,:3]=np.array([192,203,218])/255
    font=[[15,16,16,16,16,16,15],[17,27,21,21,17,17,17],[0,0,0,31,0,0,0],
          [31,16,16,30,1,1,30],[14,17,19,21,25,17,14],[30,1,1,14,16,16,31],
          [17,18,20,24,20,18,17],[15,16,16,23,17,17,15]]
    for k,glyph in enumerate(font):
        for j,bits in enumerate(glyph):
            for col in range(5):
                if bits&(16>>col):
                    x=22+(k*6+col)*10+(6-j)*2
                    y=12+(6-j)*10
                    pixels[y:y+10,x:x+10,:3]=.105
    img=bpy.data.images.new(KEY,1024,256,alpha=False)
    img.pixels.foreach_set(pixels.ravel())
    img.filepath_raw=str(ATLAS)
    img.file_format='PNG'
    img.save()


def prop():
    n=24
    # Draw a striped capsule from the supplied side views.
    rings=[(-1.65,.137,1),(-1.61,.152,0),(-1.18,.152,2),(-1.164,.152,0),
           (-.83,.152,2),(-.814,.152,0),(.52,.152,2),(.536,.152,0),
           (.57,.152,2),(.586,.152,0),(1.32,.152,0),(1.48,.147,1),
           (1.55,.134,2),(1.60,.107,2),(1.635,.064,6),(1.65,.019,2)]
    for j,(x,r,color) in enumerate(rings):
        start=len(art.v)
        art.v.extend((x,r*cos(a*2*pi/n),r*sin(a*2*pi/n)) for a in range(n))
        if not j:
            art.face(reversed(range(n)),1)
            continue
        for a in range(n):
            p,q=start+a,start+(a+1)%n
            art.face((p-n,q-n,q,p),rings[j-1][2])
    art.face(range(start,start+n),2)
    for j in range(4):
        a=pi*(.25+.5*j)
        blade=Vector((0,cos(a),sin(a)))
        thick=Vector((0,-sin(a),cos(a)))*.016
        for profile in [[(-.72,.13),(-.57,.50),(-.37,.50),(-.06,.13)],
                        [(-1.53,.14),(-1.49,.30),(-1.39,.30),(-1.30,.14)]]:
            art.slab([Vector((x,0,0))+r*blade-thick*.5 for x,r in profile],thick,1)
    art.tube((-1.64,0,0),(-1.658,0,0),.101,5,24)
    art.tube((-1.658,0,0),(-1.66,0,0),.074,4,24)
    art.tube((-1.43,0,-.141),(1.24,0,-.141),.03,1,6)
    for i,(ids,ink) in enumerate(zip(art.faces,art.inks)):
        art.inks[i]=tuple(((ink+.5)/8+.003*cos(2*pi*j/len(ids)),.72+.012*sin(2*pi*j/len(ids)))
                          for j in range(len(ids)))
    for sign in (-1,1):
        art.surface([(x,.153*sign,z) for x,z in [(1.21,.04),(.76,.04),(.76,-.04),(1.21,-.04)]],
                    ((.0,.375),(.5,.375),(.5,0),(.0,0)) if sign==1 else
                    ((.5,.375),(.0,.375),(.0,0),(.5,0)))


def preview():
    bpy.ops.wm.open_mainfile(filepath=str(art.OUT/(KEY+'.blend')))
    sc=bpy.context.scene
    sc.world=bpy.data.worlds.new('Backdrop')
    sc.world.color=(.018,.022,.032)
    cam=bpy.data.cameras.new('Study')
    obj=bpy.data.objects.new('Study',cam)
    sc.collection.objects.link(obj)
    sc.camera=obj
    cam.type='ORTHO'
    cam.ortho_scale=3.75
    obj.location=(2.1,6,1.45)
    obj.rotation_euler=(-obj.location).to_track_quat('-Z','Y').to_euler()
    sc.render.engine='BLENDER_WORKBENCH'
    shade=sc.display.shading
    shade.background_type='WORLD'
    shade.color_type='TEXTURE'
    shade.studio_light='paint.sl'
    shade.show_cavity=True
    shade.cavity_type='BOTH'
    sc.render.resolution_x,sc.render.resolution_y=1120,412
    sc.render.resolution_percentage=100
    sc.render.filepath=str(STUDY/'CM502.png')
    bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    paint()
    art.export(KEY,prop,(-1.65,0,-.57,.35),stations=(),texture=ATLAS)
    preview()
